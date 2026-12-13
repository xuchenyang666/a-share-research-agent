# -*- coding: utf-8 -*-
"""
RAG 知识库（检索增强生成）：混合检索（BM25 + 向量）
  把领域知识（财务分析框架 + 企业级 skills 方法论 + 同业公司池）切块：
  - BM25 索引（jieba 分词，精确术语匹配强）
  - 向量索引（SiliconFlow embedding，语义匹配强）
  检索时两路分数做 RRF（Reciprocal Rank Fusion）融合，取最相关知识块注入专家提示词。
  未配置 embedding 时自动降级为纯 BM25，功能不受影响。
"""
import json
import math
import os
import pickle
import re
import urllib.request

import jieba
from rank_bm25 import BM25Okapi

from agent import skills

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_KB_DIR = os.path.join(_BASE, "knowledge")

# ---- embedding 配置（SiliconFlow，OpenAI 兼容接口）----
EMBED_API_KEY = os.environ.get("SILICONFLOW_API_KEY", "")
if not EMBED_API_KEY:
    try:
        import streamlit as st
        EMBED_API_KEY = st.secrets.get("SILICONFLOW_API_KEY", "") or ""
    except Exception:
        pass
EMBED_BASE_URL = os.environ.get("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
EMBED_MODEL = os.environ.get("SILICONFLOW_EMBED_MODEL", "BAAI/bge-m3")
_EMBED_CACHE_PATH = os.path.join(_BASE, "data", "cache", "embeddings.pkl")
_VECTOR_AVAILABLE = bool(EMBED_API_KEY)
_EMBED_FAILED = False  # 一旦失败就在本进程内降级，避免反复重试


def _tokenize(text: str):
    return [w for w in jieba.cut(text) if w.strip()]


def _chunk(text: str, title: str, max_len: int = 400):
    """按段落切块，返回 [{title, text}]。"""
    chunks = []
    sections = re.split(r'(?m)^#{1,4}\s+', text)
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if len(sec) <= max_len:
            chunks.append({"title": title, "text": sec})
        else:
            buf = ""
            for para in re.split(r'\n\s*\n', sec):
                if buf and len(buf) + len(para) > max_len:
                    chunks.append({"title": title, "text": buf.strip()})
                    buf = para
                else:
                    buf += "\n" + para
            if buf.strip():
                chunks.append({"title": title, "text": buf.strip()})
    return chunks


def _load_all_chunks():
    chunks = []
    # 1. 财务分析框架
    fw = os.path.join(_KB_DIR, "analysis_framework.md")
    if os.path.exists(fw):
        chunks += _chunk(open(fw, encoding="utf-8").read(), "财务分析框架")
    # 2. 同业公司池（行业知识）
    peers = os.path.join(_KB_DIR, "industry_peers.json")
    if os.path.exists(peers):
        data = json.load(open(peers, encoding="utf-8"))
        for industry, companies in data.items():
            names = "、".join(c["name"] for c in companies)
            chunks.append({"title": "同业公司池", "text": "%s 行业代表公司：%s" % (industry, names)})
    # 3. 企业级 skills 方法论（11 个，按任务检索）
    for name, title in [
        ("china-earnings-analysis", "业绩点评方法"),
        ("china-comps-analysis", "可比公司分析方法"),
        ("china-initiating-coverage", "首次覆盖报告规范"),
        ("china-dcf", "DCF估值方法"),
        ("china-dcf-model", "DCF模型构建"),
        ("china-3-statement-model", "三表模型方法"),
        ("china-comps", "可比公司估值"),
        ("china-sector-overview", "行业综述方法"),
        ("china-earnings-preview", "业绩前瞻方法"),
        ("china-idea-generation", "选股方法"),
        ("china-catalyst-calendar", "事件日历方法"),
    ]:
        content = skills.load_skill(name)
        if content:
            chunks += _chunk(content, title)
    return chunks


# ---------------- BM25 索引 ----------------
_chunks = None
_bm25 = None


def _get_index():
    global _chunks, _bm25
    if _bm25 is None:
        _chunks = _load_all_chunks()
        corpus = [_tokenize(c["text"]) for c in _chunks]
        _bm25 = BM25Okapi(corpus)
    return _chunks, _bm25


def _retrieve_bm25(query: str):
    """返回所有 chunk 的 (idx, bm25_score) 列表（融合需要完整排名）。"""
    _, bm25 = _get_index()
    tokens = _tokenize(query)
    scores = bm25.get_scores(tokens)
    return [(i, float(s)) for i, s in enumerate(scores)]


# ---------------- 向量检索 ----------------
def _embed(texts):
    """调用 SiliconFlow embedding，返回按输入顺序的 list[list[float]]。"""
    data = json.dumps({
        "model": EMBED_MODEL, "input": list(texts), "encoding_format": "float",
    }).encode("utf-8")
    req = urllib.request.Request(
        EMBED_BASE_URL.rstrip("/") + "/embeddings",
        data=data,
        headers={"Authorization": "Bearer " + EMBED_API_KEY,
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        obj = json.loads(resp.read().decode("utf-8"))
    return [d["embedding"] for d in sorted(obj["data"], key=lambda x: x["index"])]


def _cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


_embeddings = None


def _get_embeddings():
    """所有 chunk 的向量：优先读本地缓存，否则调 API 计算并缓存。失败返回 None。"""
    global _embeddings, _EMBED_FAILED
    if not _VECTOR_AVAILABLE or _EMBED_FAILED:
        return None
    if _embeddings is not None:
        return _embeddings
    chunks, _ = _get_index()
    if not chunks:
        return None
    texts = [c["text"] for c in chunks]
    # 读缓存（校验 chunk 文本一致，避免知识库更新后用旧向量）
    try:
        with open(_EMBED_CACHE_PATH, "rb") as f:
            cache = pickle.load(f)
        if cache.get("texts") == texts:
            _embeddings = cache["embeddings"]
            return _embeddings
    except Exception:
        pass
    # 调 API 分批计算并落盘
    try:
        embs = []
        batch = 32
        for i in range(0, len(texts), batch):
            embs += _embed(texts[i:i + batch])
        _embeddings = embs
        os.makedirs(os.path.dirname(_EMBED_CACHE_PATH), exist_ok=True)
        with open(_EMBED_CACHE_PATH, "wb") as f:
            pickle.dump({"texts": texts, "embeddings": embs}, f)
        return embs
    except Exception:
        _EMBED_FAILED = True
        return None


def _retrieve_vector(query: str):
    """返回所有 chunk 的 (idx, cosine) 列表。向量不可用时返回 []。"""
    global _EMBED_FAILED
    embs = _get_embeddings()
    if not embs:
        return []
    try:
        qemb = _embed([query])[0]
    except Exception:
        _EMBED_FAILED = True
        return []
    return [(i, _cosine(qemb, e)) for i, e in enumerate(embs)]


# ---------------- 融合 ----------------
def _rrf_fuse(bm25_scores, vec_scores, k=60):
    """Reciprocal Rank Fusion：两路排名融合，返回按融合分降序的 [(idx, score)]。"""
    bm25_rank = {i: r for r, (i, _) in enumerate(sorted(bm25_scores, key=lambda x: -x[1]), 1)}
    vec_rank = {i: r for r, (i, _) in enumerate(sorted(vec_scores, key=lambda x: -x[1]), 1)}
    fused = {}
    for i, _ in bm25_scores:
        fused[i] = 1.0 / (k + bm25_rank[i])
    for i, _ in vec_scores:
        fused[i] = fused.get(i, 0.0) + 1.0 / (k + vec_rank[i])
    return sorted(fused.items(), key=lambda x: -x[1])


def retrieve_facts(facts, query, top_k=45):
    """事实 RAG：对动态事实列表建 BM25 索引并检索（报告生成阶段数字接地）。"""
    if not facts:
        return []
    corpus = [_tokenize(f) for f in facts]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(_tokenize(query))
    order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return [facts[i] for i in order[:top_k] if scores[i] > 0]


def warmup():
    """预热：单线程构建 BM25 与向量索引（供并行分析前调用，避免多线程同时首次初始化）。"""
    _get_index()
    _get_embeddings()


def retrieve(query: str, top_k: int = 3) -> str:
    """混合检索：BM25 + 向量 RRF 融合，返回 top_k 个知识块拼接文本。无向量时降级 BM25。"""
    chunks, _ = _get_index()
    if not chunks:
        return ""
    bm25_scores = _retrieve_bm25(query)
    vec_scores = _retrieve_vector(query) if _VECTOR_AVAILABLE else []

    if vec_scores:
        ranked = _rrf_fuse(bm25_scores, vec_scores)
        idx = [i for i, _ in ranked[:top_k]]
    else:
        ordered = sorted(bm25_scores, key=lambda x: -x[1])
        idx = [i for i, s in ordered if s > 0][:top_k]

    picked = [chunks[i] for i in idx]
    return "\n\n".join("【%s】%s" % (c["title"], c["text"]) for c in picked)
