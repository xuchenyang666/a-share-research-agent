# -*- coding: utf-8 -*-
"""
DataAgent（数据检索专家）：DeepSeek 通过 function calling 自主调用工具收集数据。
财务数据 get_financials、行情 get_price_history 通过 MCP 协议调用 skills 配套的
akshare-mcp 工具；搜索/估值/同业使用本地稳健实现。
"""
import json

import pandas as pd

from agent.llm import run_react
from agent import tools, mcp_tools

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "search_stock", "description": "按名称或代码搜索 A 股，返回股票代码和名称",
        "parameters": {"type": "object", "properties": {"keyword": {"type": "string"}}, "required": ["keyword"]}}},
    {"type": "function", "function": {
        "name": "get_financials", "description": "拉取公司近5年财务指标（营收/净利润/毛利率/ROE等），通过 MCP 协议调用 akshare 工具",
        "parameters": {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]}}},
    {"type": "function", "function": {
        "name": "get_valuation", "description": "拉取公司最新估值（总市值/市盈率TTM/市净率）",
        "parameters": {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]}}},
    {"type": "function", "function": {
        "name": "get_price_history", "description": "拉取公司近一年股价历史，通过 MCP 协议调用 akshare 工具",
        "parameters": {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]}}},
    {"type": "function", "function": {
        "name": "get_peers", "description": "获取公司所属行业及同行业公司（用于同业对比）",
        "parameters": {"type": "object", "properties": {"ticker": {"type": "string"}}, "required": ["ticker"]}}},
]


def _parse_financials(raw: str) -> pd.DataFrame:
    """把 MCP get_financials 返回的 JSON 解析成干净的财务 DataFrame。"""
    records = json.loads(raw)
    if isinstance(records, dict) and "error" in records:
        return None
    df = pd.DataFrame(records)
    out = pd.DataFrame()
    for cn, en in tools.FIN_FIELDS.items():
        if cn in df.columns:
            out[en] = df[cn].map(tools._parse_cn_number)
    for en, names in tools._ALT_FIN_NAMES.items():  # 指标名变化兜底
        if en not in out.columns:
            col = next((n for n in names if n in df.columns), None)
            if col:
                out[en] = df[col].map(tools._parse_cn_number)
    if "year" not in out.columns:
        print("[诊断] MCP 财务数据缺少 year，实际列名:", list(df.columns), flush=True)
        return None
    if "revenue" not in out.columns or "net_profit" not in out.columns:
        print("[诊断] MCP 财务指标映射失败，实际列名:", list(df.columns), flush=True)
    out = out.dropna(subset=["year"])
    return out.tail(5).reset_index(drop=True)


class DataAgent:
    """一次数据收集：记录工具调用轨迹 + 结构化结果。"""

    def __init__(self):
        self.trace = []          # 工具调用轨迹（展示用）
        self.financials = None   # 财务 DataFrame
        self.valuation = None    # 估值 dict
        self.history = None      # 行情原始文本
        self.peers = None        # 同业列表
        self.industry = None

    def _executor(self, name, args):
        ticker = args.get("ticker") or args.get("keyword") or ""
        self.trace.append("%s(%s)" % (name, json.dumps(args, ensure_ascii=False)))

        if name == "search_stock":
            r = tools.search_stock(ticker)
            return json.dumps(r, ensure_ascii=False)

        if name == "get_financials":
            # 通过 MCP 协议调用 skills 配套的 akshare 工具
            raw = mcp_tools.call_tool("get_financials", {"ticker": ticker, "period": "annual"})
            self.financials = _parse_financials(raw)
            return raw[:1200]

        if name == "get_valuation":
            self.valuation = tools.get_valuation(ticker)
            return json.dumps(self.valuation, ensure_ascii=False)

        if name == "get_price_history":
            raw = mcp_tools.call_tool("get_historical_data", {"ticker": ticker})
            self.history = raw
            if not raw or raw.strip() in ("", "[]") or "error" in raw.lower():
                return "行情数据暂不可用（数据源连接失败），可跳过此步骤"
            return raw[:600]

        if name == "get_peers":
            self.industry, self.peers = tools.get_peers(ticker)
            return json.dumps({"industry": self.industry, "peers": self.peers}, ensure_ascii=False)

        return "未知工具"

    def gather(self, name, code):
        """DeepSeek 自主调用工具收集数据，返回最终文本。"""
        prompt = (
            "你要为分析 A 股「%s」（代码 %s）收集数据。请依次调用工具：\n"
            "1. search_stock 确认公司；2. get_financials 拉财务；3. get_valuation 拉估值；\n"
            "4. get_price_history 拉行情；5. get_peers 拉同业公司。\n"
            "全部调用完成后，只回复一句：数据收集完成。"
            % (name, code)
        )
        final = run_react(
            [{"role": "system", "content": "你是数据检索专家，只负责调用工具收集数据，不做分析。"},
             {"role": "user", "content": prompt}],
            TOOL_SCHEMAS, self._executor, max_rounds=12,
        )
        return final
