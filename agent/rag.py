# -*- coding: utf-8 -*-
"""
RAG 知识库（检索增强生成）：
  把领域知识（财务分析框架 + 企业级 skills 方法论 + 同业公司池）切块建 BM25 索引，
  按任务检索最相关的知识块，注入各专家提示词。
"""
import json
import os
import re

import jieba
from rank_bm25 import BM25Okapi

from agent import skills

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_KB_DIR = os.path.join(_BASE, "knowledge")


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


_chunks = None
_bm25 = None


def _get_index():
    global _chunks, _bm25
    if _bm25 is None:
        _chunks = _load_all_chunks()
        corpus = [_tokenize(c["text"]) for c in _chunks]
        _bm25 = BM25Okapi(corpus)
    return _chunks, _bm25


def retrieve(query: str, top_k: int = 3) -> str:
    """检索与 query 最相关的 top_k 个知识块，返回拼接文本。"""
    chunks, bm25 = _get_index()
    if not chunks:
        return ""
    tokens = _tokenize(query)
    scores = bm25.get_scores(tokens)
    idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
    picked = [chunks[i] for i in idx if scores[i] > 0]
    return "\n\n".join("【%s】%s" % (c["title"], c["text"]) for c in picked)
