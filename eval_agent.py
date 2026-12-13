# -*- coding: utf-8 -*-
"""
量化评测（参考业界标准框架 RAGAS）：多智能体 Agent vs 单次 Prompt 基线

采用 RAGAS（Retrieval Augmented Generation Assessment，当前最广泛采用的 RAG 评测框架）的
标准指标与 LLM-as-Judge 方法，DeepSeek 作为评判模型（judge）。

指标：
1. Faithfulness（忠实度）—— 标准幻觉指标。把答案拆成原子陈述，逐条判断是否被上下文
   支持，忠实度 = 被支持的陈述数 / 总陈述数。参考阈值：≥0.8 良好，受监管领域 ≥0.9。
2. Answer Relevance（答案相关性）—— 从答案反推 3 个问题，与原问题求向量相似度的均值。
3. 结构完整性（辅助观察项，非 RAGAS 指标）—— 研报 7 段结构是否齐全。

方法如实公开：均为真实 LLM 运行结果，不做任何后处理美化。
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent import graph, rag
from agent.llm import chat

# 直接 python 运行时从 secrets.toml 读向量 key（Streamlit 里本会自动注入）
_secrets_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".streamlit", "secrets.toml")
if os.path.exists(_secrets_path) and not os.environ.get("SILICONFLOW_API_KEY"):
    try:
        _txt = open(_secrets_path, encoding="utf-8").read()
        _m = re.search(r'SILICONFLOW_API_KEY\s*=\s*"([^"]+)"', _txt)
        if _m and _m.group(1):
            os.environ["SILICONFLOW_API_KEY"] = _m.group(1)
    except Exception:
        pass

TEST_SET = [
    ("宁德时代", "300750"),
    ("贵州茅台", "600519"),
    ("比亚迪", "002594"),
    ("招商银行", "600036"),
    ("恒瑞医药", "600276"),
    ("科大讯飞", "002230"),
]

SECTIONS = ["公司概况", "财务分析", "同业对比", "估值分析", "风险提示", "综合结论", "数据来源"]


def _extract_json(text):
    """从 LLM 输出中稳健提取 JSON（处理代码块围栏/前后杂文/单引号）。"""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.IGNORECASE).strip()
    # 找第一个 [ 或 {
    for i, ch in enumerate(t):
        if ch in "[{":
            t = t[i:]
            break
    try:
        return json.loads(t)
    except Exception:
        pass
    # 容错：单引号转双引号
    try:
        return json.loads(t.replace("'", '"'))
    except Exception:
        return None


def _extract_statements(answer):
    """RAGAS 阶段1：把答案拆成原子陈述。"""
    prompt = (
        "请将下面的答案拆分成若干条独立的原子陈述（statements），每条只包含一个事实主张。\n"
        "答案：\n%s\n\n"
        "请只输出 JSON 列表，格式：[\"陈述1\", \"陈述2\", ...]"
        % answer
    )
    out = chat([{"role": "user", "content": prompt}], temperature=0.0, max_tokens=1500)
    parsed = _extract_json(out)
    if isinstance(parsed, list):
        return [str(s) for s in parsed if str(s).strip()]
    return []


def _verify_statements(statements, context):
    """RAGAS 阶段2：逐条判断陈述是否被上下文支持。返回 [(statement, verdict)]。"""
    if not statements:
        return []
    prompt = (
        "请判断下面每条陈述是否被给定上下文中的信息所支持。"
        "先对每条给出简短理由，再给出判断（是/否）。\n\n"
        "上下文：\n%s\n\n"
        "陈述：\n%s\n\n"
        "请只输出 JSON，格式："
        "{\"statements\": [{\"statement\": \"...\", \"reason\": \"...\", \"verdict\": \"是\"}]}"
        % (context, json.dumps(statements, ensure_ascii=False))
    )
    out = chat([{"role": "user", "content": prompt}], temperature=0.0, max_tokens=2000)
    parsed = _extract_json(out)
    results = []
    if isinstance(parsed, dict) and isinstance(parsed.get("statements"), list):
        for item in parsed["statements"]:
            if isinstance(item, dict):
                verdict = str(item.get("verdict", "")).strip().lower()
                results.append((item.get("statement", ""), verdict))
    return results


def _split_sections(report):
    """按 ## 标题拆分研报为若干节（长文分节评估，避免单次输出超长被截断）。"""
    parts = re.split(r'(?m)^#{1,4}\s+', report)
    return [p.strip() for p in parts[1:] if p.strip()]


def faithfulness(answer, context):
    """RAGAS Faithfulness：分节拆陈述 + 逐条判定，聚合（被支持数 / 总数）。"""
    sections = _split_sections(answer) or [answer]
    total, yes = 0, 0
    for sec in sections:
        statements = _extract_statements(sec)
        if not statements:
            continue
        verdicts = _verify_statements(statements, context)
        if not verdicts:
            continue
        total += len(verdicts)
        yes += sum(1 for _s, v in verdicts if v in ("是", "yes", "true", "1", "supported"))
    if total == 0:
        return None
    return yes / total, total


def _gen_questions(answer):
    """RAGAS Answer Relevance 阶段1：从答案反推问题。"""
    prompt = (
        "请基于下面的答案，生成 3 个它最可能能回答的问题。\n"
        "答案：\n%s\n\n"
        "请只输出 JSON 列表，格式：[\"问题1\", \"问题2\", \"问题3\"]"
        % answer
    )
    out = chat([{"role": "user", "content": prompt}], temperature=0.0, max_tokens=400)
    parsed = _extract_json(out)
    if isinstance(parsed, list):
        return [str(q) for q in parsed if str(q).strip()]
    return []


def answer_relevance(question, answer):
    """RAGAS Answer Relevance：反推问题与原问题的向量相似度均值。"""
    qs = _gen_questions(answer)
    if not qs:
        return None
    emb_key = os.environ.get("SILICONFLOW_API_KEY", "")
    if not emb_key:
        # 无向量时降级为字面重叠
        def sim(a, b):
            ta, tb = set(a), set(b)
            return len(ta & tb) / max(len(ta | tb), 1)
        return sum(sim(question, q) for q in qs) / len(qs)
    # 用向量相似度
    try:
        import urllib.request
        base = os.environ.get("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
        model = os.environ.get("SILICONFLOW_EMBED_MODEL", "BAAI/bge-m3")
        def embed(texts):
            data = json.dumps({"model": model, "input": list(texts),
                               "encoding_format": "float"}).encode("utf-8")
            req = urllib.request.Request(base.rstrip("/") + "/embeddings", data=data,
                                         headers={"Authorization": "Bearer " + emb_key,
                                                  "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                obj = json.loads(resp.read().decode("utf-8"))
            return [d["embedding"] for d in sorted(obj["data"], key=lambda x: x["index"])]
        all_texts = [question] + qs
        vecs = embed(all_texts)
        def cos(a, b):
            dot = sum(x * y for x, y in zip(a, b))
            na = sum(x * x for x in a) ** 0.5
            nb = sum(x * x for x in b) ** 0.5
            return dot / (na * nb) if na and nb else 0.0
        return sum(cos(vecs[0], v) for v in vecs[1:]) / len(vecs[1:])
    except Exception:
        return None


def _completeness(report):
    return sum(1 for s in SECTIONS if s in report)


def _baseline(name, code, fin_context, comps_context, val_text):
    prompt = (
        "你是证券分析师。请基于以下数据写一份 A 股公司研究简报，"
        "包含：公司概况、财务分析、同业对比、估值分析、风险提示、综合结论、数据来源七个部分。"
        "只引用给出的数据，不编造任何数字。\n\n"
        "【公司】%s（%s）\n【估值】%s\n【财务数据】\n%s\n【同业数据】\n%s"
        % (name, code, val_text, fin_context, comps_context)
    )
    return chat([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=2200)


def main():
    # 预热向量索引（Answer Relevance 用）
    try:
        rag.warmup()
    except Exception:
        pass
    results = []
    for name, code in TEST_SET:
        row = {"name": name, "code": code}
        t0 = time.time()
        try:
            r = graph.run(name)
            report = graph.generate_report(r)
            source = "\n".join([r.get("val_text", ""), r.get("fin_context", ""),
                                r.get("comps_context", "")])
            question = "请为%s（%s）生成一份 A 股研究简报" % (name, code)

            af, af_n = faithfulness(report, source) or (None, 0)
            ar = answer_relevance(question, report)
            comp = _completeness(report)

            base = _baseline(name, code, r.get("fin_context", ""),
                             r.get("comps_context", ""), r.get("val_text", ""))
            bf, bf_n = faithfulness(base, source) or (None, 0)
            br = answer_relevance(question, base)
            bcomp = _completeness(base)

            row.update({
                "agent_faithfulness": round(af, 3) if af is not None else None,
                "agent_faithfulness_n": af_n,
                "agent_relevance": round(ar, 3) if ar is not None else None,
                "agent_completeness": comp,
                "baseline_faithfulness": round(bf, 3) if bf is not None else None,
                "baseline_faithfulness_n": bf_n,
                "baseline_relevance": round(br, 3) if br is not None else None,
                "baseline_completeness": bcomp,
                "seconds": round(time.time() - t0, 1),
            })
            results.append(row)
            print("DONE %s | 忠实度 agent=%.2f 基线=%.2f | 相关性 agent=%.2f 基线=%.2f | 完整 %d/%d vs %d/%d | %.1fs"
                  % (name, af or 0, bf or 0, ar or 0, br or 0, comp, 7, bcomp, 7, row["seconds"]),
                  flush=True)
        except Exception as e:
            row["error"] = str(e)[:300]
            results.append(row)
            print("ERROR %s | %s" % (name, row["error"]), flush=True)
        with open("eval_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

    ok = [r for r in results if "agent_faithfulness" in r and r["agent_faithfulness"] is not None]
    if ok:
        def avg(k):
            vals = [r[k] for r in ok if r.get(k) is not None]
            return round(sum(vals) / len(vals), 3) if vals else None
        summary = {
            "framework": "RAGAS (LLM-as-Judge, DeepSeek)",
            "n": len(ok),
            "agent_faithfulness_avg": avg("agent_faithfulness"),
            "baseline_faithfulness_avg": avg("baseline_faithfulness"),
            "agent_relevance_avg": avg("agent_relevance"),
            "baseline_relevance_avg": avg("baseline_relevance"),
            "agent_completeness_avg": round(sum(r["agent_completeness"] for r in ok) / len(ok), 2),
            "baseline_completeness_avg": round(sum(r["baseline_completeness"] for r in ok) / len(ok), 2),
        }
        with open("eval_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print("\n===== RAGAS 汇总 =====", flush=True)
        print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
