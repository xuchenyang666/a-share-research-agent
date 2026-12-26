# -*- coding: utf-8 -*-
"""
多智能体研究系统（LangGraph 编排 + 流式报告）：
  DataAgent(ReAct 工具调用取数) → FinancialAnalyst ∥ CompsAnalyst(并行) → 报告(流式生成)

架构参考 Anthropic claude-for-financial-services 的多 agent 分工。
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.llm import chat, chat_stream
from agent import tools
from agent import skills
from agent import rag
from agent.data_agent import DataAgent

# 领域知识库（指标解读口径）
_KB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "knowledge", "analysis_framework.md")
KNOWLEDGE = open(_KB_PATH, encoding="utf-8").read()


class State(TypedDict):
    query: str
    name: str
    code: str
    industry: str
    fin_context: str
    comps_context: str
    val_text: str
    anomalies: str
    financial_analysis: str
    comps_analysis: str
    next: str               # Supervisor 决定的下一步
    supervisor_done: list   # Supervisor 调度轨迹
    has_comps: bool         # 是否有同业数据


def resolve(query: str):
    """DataAgent：解析公司，输入代码或名称，返回 (code, name)。"""
    query = str(query).strip()
    if query.isdigit():
        name = tools.get_company_name(query)
        if name:
            return query, name
        raise ValueError("未找到股票代码：" + query)
    results = tools.search_stock(query)
    if not results:
        raise ValueError("未找到公司：" + query)
    exact = [r for r in results if r["name"] == query]
    r = exact[0] if exact else results[0]
    return r["code"], r["name"]


def build_comps(code: str, name: str, target_fin: pd.DataFrame):
    """构建同业对比表。返回 (行业名, DataFrame)。"""
    industry, peers = tools.get_peers(code)
    if not peers:
        return None, None
    rows = []
    if target_fin is not None and not target_fin.empty:
        t = target_fin.iloc[-1]
        rows.append({"公司": name, "营收(亿)": t.get("revenue"), "净利润(亿)": t.get("net_profit"),
                     "毛利率%": t.get("gross_margin"), "ROE%": t.get("roe")})
    def _fetch_peer(p):
        try:
            pf = tools.get_financials(p["code"])
            return p["name"], pf.iloc[-1]
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(_fetch_peer, peers[:4]))
    for r in results:
        if r:
            pname, last = r
            rows.append({"公司": pname, "营收(亿)": last.get("revenue"),
                         "净利润(亿)": last.get("net_profit"), "毛利率%": last.get("gross_margin"),
                         "ROE%": last.get("roe")})
    if not rows:
        return industry, None
    return industry, pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 专家 Agent（财务分析 ∥ 同业对比，并行）
# ---------------------------------------------------------------------------

def _financial_analysis(state: State) -> str:
    """FinancialAnalyst：财务分析专家，返回分析文本。"""
    prompt = (
        "你是财务分析专家（Financial Analyst），负责对一家 A 股公司做深度财务分析。"
        "只输出你的分析结果，不要写完整报告、不要客套话。\n\n"
        "【领域知识（RAG 检索）】\n%s\n\n"
        "【指标解读口径】\n%s\n\n"
        "【公司】%s（%s）\n%s\n\n"
        "【系统检测到的数据异常（请重点关注并解读）】\n%s\n\n"
        "请输出 Markdown 分析（只三段）：\n"
        "1. 营收与利润趋势（结合增速）\n"
        "2. 盈利能力（毛利率/净利率/ROE 变化与解读）\n"
        "3. 偿债与现金流\n"
        % (rag.retrieve("财务分析 营收 利润趋势 盈利能力 毛利率 净利率 ROE 偿债 现金流 三表 建模") or "(无)",
           KNOWLEDGE, state["name"], state["code"], state["fin_context"], state["anomalies"])
    )
    return chat([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=900)


def _comps_analysis(state: State) -> str:
    """CompsAnalyst：同业对比专家，返回分析文本。"""
    prompt = (
        "你是同业对比分析专家（Comps Analyst），负责分析公司在行业中的相对位置。"
        "只输出你的对比分析，不要写完整报告、不要客套话。\n\n"
        "【领域知识（RAG 检索）】\n%s\n\n"
        "【公司】%s（%s），行业：%s\n"
        "【同业数据】\n%s\n\n"
        "请输出 Markdown 分析（只两段）：\n"
        "1. 公司在行业中的规模与盈利地位\n"
        "2. 相对估值水平与合理性\n"
        % (rag.retrieve("同业对比 可比公司 估值 PE PB PS EV EBITDA 行业地位") or "(无)",
           state["name"], state["code"], state["industry"], state["comps_context"])
    )
    return chat([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=700)


def node_analysts(state: State):
    """并行执行财务分析 ∥ 同业对比（两者独立，同时调用大模型，分析时间减半）。"""
    if state.get("has_comps", False):
        with ThreadPoolExecutor(max_workers=2) as ex:
            fut_fin = ex.submit(_financial_analysis, state)
            fut_comps = ex.submit(_comps_analysis, state)
            fin = fut_fin.result()
            comps = fut_comps.result()
    else:
        fin = _financial_analysis(state)
        comps = ""
    return {"financial_analysis": fin, "comps_analysis": comps}


def node_supervisor(state: State):
    """Supervisor：动态决定下一步（并行分析 / 结束）。已分析过则确定性结束（防死循环）。"""
    done = state.get("supervisor_done") or []
    if state.get("financial_analysis"):  # 已分析过 → 直接结束
        return {"next": "finish", "supervisor_done": done + ["完成"]}
    prompt = (
        "你是多智能体系统的调度主管（Supervisor）。任务：为「%s」生成研究简报。\n"
        "已完成的步骤：%s\n"
        "可选步骤：analysts（并行执行财务分析与同业对比）、finish（分析完成）。\n"
        "规则：① 尚未分析则先调度 analysts；② 分析完成后回复 finish。\n"
        "请只回复一个词：analysts / finish"
        % (state["name"], done or "无")
    )
    decision = chat([{"role": "user", "content": prompt}],
                    temperature=0.0, max_tokens=20).strip().lower()
    nxt = "analysts" if "analyst" in decision else "finish"
    label = "财务分析 ∥ 同业对比（并行）" if nxt == "analysts" else "完成"
    return {"next": nxt, "supervisor_done": done + [label]}


def build_graph():
    """Supervisor 动态调度：supervisor -> analysts(财务∥同业并行) -> 回 supervisor -> finish。"""
    g = StateGraph(State)
    g.add_node("supervisor", node_supervisor)
    g.add_node("analysts", node_analysts)
    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", lambda s: s["next"], {
        "analysts": "analysts",
        "finish": END,
    })
    g.add_edge("analysts", "supervisor")
    return g.compile()


# ---------------------------------------------------------------------------
# 报告生成（流式）
# ---------------------------------------------------------------------------

def _format_facts(result: dict):
    """把原始结构化数据转成原子事实字符串（供事实 RAG 检索接地）。"""
    facts = []
    val = result.get("valuation") or {}
    if val.get("market_cap") is not None:
        facts.append("总市值 %s 亿元" % val.get("market_cap"))
    if val.get("pe_ttm") is not None:
        facts.append("PE(TTM) %s" % val.get("pe_ttm"))
    if val.get("pb") is not None:
        facts.append("PB %s" % val.get("pb"))
    fin = result.get("financials")
    if fin is not None and not fin.empty:
        for _, row in fin.iterrows():
            year = row.get("year")
            try:
                year = int(year)
            except (TypeError, ValueError):
                pass
            for en, label in [("revenue", "营收"), ("net_profit", "净利润"),
                              ("gross_margin", "毛利率"), ("roe", "ROE"),
                              ("revenue_growth", "营收同比增速"), ("profit_growth", "净利同比增速"),
                              ("net_margin", "净利率"), ("debt_ratio", "资产负债率")]:
                v = row.get(en)
                if v is not None and not pd.isna(v):
                    facts.append("%s年%s %s" % (year, label, v))
    comps = result.get("comps")
    if comps is not None and not comps.empty:
        for _, row in comps.iterrows():
            parts = ["同业" + str(row.get("公司"))]
            for cn in ["营收(亿)", "净利润(亿)", "毛利率%", "ROE%"]:
                v = row.get(cn)
                if v is not None and not pd.isna(v):
                    parts.append("%s %s" % (cn, v))
            facts.append(" ".join(parts))
    return facts


def build_report_prompt(result: dict) -> str:
    """组装研报生成提示词（事实依据经 RAG 检索注入，数字强制接地）。"""
    facts = _format_facts(result)
    fact_text = "\n".join(rag.retrieve_facts(
        facts, "营收 净利润 毛利率 净利率 ROE 市值 PE PB 增速 同业 资产负债率")) or "(无)"
    return (
        "你是报告撰写专家（Report Writer），负责把财务分析和同业对比汇总成一份完整的研究简报。\n\n"
        "【报告规范（RAG 检索）】\n%s\n\n"
        "【事实依据（RAG 检索，报告中的每个数字必须与此完全一致，禁止改写/舍入/推测）】\n%s\n\n"
        "【公司】%s（%s）\n【最新估值】%s\n\n"
        "【财务分析】\n%s\n\n"
        "【同业对比】\n%s\n\n"
        "请严格按以下 Markdown 结构输出最终研报（不要多余前言）：\n"
        "## 一、公司概况\n（一句话，含所属赛道与最新市值）\n"
        "## 二、财务分析\n（基于财务分析结果，精炼整理）\n"
        "## 三、同业对比\n（基于同业对比结果，精炼整理）\n"
        "## 四、估值分析\n（当前 PE/PB 水平判断，结合增速与行业）\n"
        "## 五、风险提示\n（至少2条，须含数据口径/时效一条）\n"
        "## 六、综合结论\n（2-3句）\n\n"
        "要求：数字必须照抄【事实依据】，禁止改写、舍入、推测；专业、简洁。"
        "只需输出以上六个部分，第七部分'数据来源与免责声明'由系统自动附加，不要自行输出。"
        % (rag.retrieve("研究报告 结构 风险提示 估值分析 DCF 目标价 行业综述 数据来源 免责声明") or "(无)",
           fact_text, result.get("name"), result.get("code"), result.get("val_text", ""),
           result.get("financial_analysis", ""), result.get("comps_analysis", ""))
    )


# 第七部分：数据来源与免责声明（固定内容，由系统自动附加，不依赖模型生成）
_REPORT_SECTION_7 = (
    "\n\n## 七、数据来源与免责声明\n\n"
    "数据来源：财务-同花顺、估值-百度、行情-新浪，均为公开接口。"
    "本简报由多智能体系统自动生成，仅供学习研究参考，不构成投资建议。"
)


def generate_report_stream(result: dict):
    """流式生成研报，逐块 yield 文本；末尾自动附加第七部分。"""
    prompt = build_report_prompt(result)
    for chunk in chat_stream([{"role": "user", "content": prompt}],
                             temperature=0.3, max_tokens=2200):
        yield chunk
    yield _REPORT_SECTION_7


def generate_report(result: dict) -> str:
    """非流式生成研报（用于缓存/回退）。"""
    return "".join(generate_report_stream(result))


def _check_and_correct(report: str, result: dict) -> str:
    """生成后事实核验：检查报告数字与事实依据是否一致，纠正不一致的数字。"""
    facts = _format_facts(result)
    if not facts:
        return report
    fact_text = "\n".join(facts)
    prompt = (
        "你是严格的事实核验员。请检查下面的研究报告，找出所有与【事实依据】不一致的数字"
        "（包括舍入错误、写错的数值、凭空编造的数字），并输出纠正后的完整报告。\n"
        "要求：只修改数字，不改动结构、不改动分析性文字；所有数字必须与事实依据完全一致。\n\n"
        "【事实依据】\n%s\n\n【报告】\n%s\n\n"
        "请直接输出纠正后的完整 Markdown 报告（不要任何额外说明）。"
        % (fact_text, report)
    )
    corrected = chat([{"role": "user", "content": prompt}], temperature=0.0, max_tokens=2200)
    return corrected if corrected.strip() else report


def generate_report_checked(result: dict) -> str:
    """生成研报 + 生成后事实核验（非流式，用于评测/缓存）。"""
    report = generate_report(result)
    return _check_and_correct(report, result)


def save_full(result: dict):
    """缓存完整结果（含报告），30 分钟内重复查询秒出。"""
    tools._cache_set("full_" + result.get("code"), result)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def run(query: str):
    """入口：DataAgent 取数 -> 多智能体分析 -> 返回结果（报告由调用方流式生成）。"""
    code, name = resolve(query)
    full = tools._cache_get("full_" + code, ttl_seconds=1800)
    if full is not None:
        return full

    da = DataAgent()
    da.gather(name, code)
    fin = da.financials if da.financials is not None else tools.get_financials(code)
    val = da.valuation if da.valuation is not None else tools.get_valuation(code)
    hist = tools.get_price_history(code)
    industry, comps_df = build_comps(code, name, fin)

    anomalies = tools.detect_anomalies(fin)
    anomalies_text = "\n".join("- " + a for a in anomalies) if anomalies else "（无显著异常）"
    crossval = tools.check_cross_validation(code)

    val_text = "总市值 %s 亿元；PE(TTM) %s；PB %s" % (
        val.get("market_cap"), val.get("pe_ttm"), val.get("pb"))
    fin_context = "【估值】%s\n【近5年财务数据】\n%s" % (
        val_text, fin.to_string(index=False) if fin is not None and not fin.empty else "(无)")
    if comps_df is not None and not comps_df.empty:
        comps_context = "行业：%s\n%s" % (industry, comps_df.to_string(index=False))
    else:
        comps_context = "(该公司暂未纳入同业公司池，无可比数据)"

    rag.warmup()  # 预热 RAG 索引，避免并行分析时多线程同时首次初始化
    graph = build_graph()
    gresult = graph.invoke({
        "query": query, "name": name, "code": code, "industry": industry or "未知",
        "fin_context": fin_context, "comps_context": comps_context, "val_text": val_text,
        "anomalies": anomalies_text,
        "financial_analysis": "", "comps_analysis": "",
        "next": "", "supervisor_done": [],
        "has_comps": comps_df is not None and not comps_df.empty,
    })

    return {
        "code": code, "name": name, "industry": industry,
        "financials": fin, "valuation": val, "history": hist, "comps": comps_df,
        "anomalies": anomalies, "crossval": crossval, "tool_trace": da.trace,
        "supervisor_trace": gresult["supervisor_done"],
        "fin_context": fin_context, "comps_context": comps_context, "val_text": val_text,
        "financial_analysis": gresult["financial_analysis"],
        "comps_analysis": gresult["comps_analysis"],
        "report": None,  # 报告由调用方流式生成
    }


def follow_up(result: dict, question: str):
    """多轮对话：基于已有研究结果回答追问。"""
    fin = result.get("financials")
    fin_text = fin.to_string(index=False) if fin is not None and not fin.empty else "(无)"
    val = result.get("valuation") or {}
    val_text = "总市值 %s 亿元；PE(TTM) %s；PB %s" % (
        val.get("market_cap"), val.get("pe_ttm"), val.get("pb"))
    prompt = (
        "你是证券分析师。此前已对「%s」（%s）做过研究，以下是上下文。\n\n"
        "【估值】%s\n【近5年财务数据】\n%s\n\n"
        "【此前研报结论】\n%s\n\n"
        "用户追问：%s\n\n"
        "请基于上下文简洁专业地回答（2-5句），可引用数据，不要编造。"
        % (result.get("name"), result.get("code"), val_text, fin_text,
           result.get("report", ""), question)
    )
    return chat([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=600)
