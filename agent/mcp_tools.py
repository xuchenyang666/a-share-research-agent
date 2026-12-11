# -*- coding: utf-8 -*-
"""
MCP 工具层：通过 MCP 协议调用 claude-for-financial-services-cn 配套的
akshare-mcp 数据工具（search_stock / get_financials / get_quote 等）。

后台线程维护一个 asyncio 事件循环 + 常驻 MCP 会话，主程序用同步方式调用工具。
"""
import asyncio
import json
import os
import sys
import threading

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

_SERVER_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "mcp_server", "akshare_mcp.py")


def _extract_text(result):
    """从 MCP call_tool 结果里提取文本。"""
    if result is None:
        return ""
    content = getattr(result, "content", None)
    if not content:
        return ""
    parts = []
    for block in content:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


class _MCPManager:
    def __init__(self):
        self._loop = None
        self._thread = None
        self._session = None
        self._ready = False
        self._lock = threading.Lock()

    def _run_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def _ensure_started(self):
        if self._ready:
            return
        with self._lock:
            if self._ready:
                return
            self._loop = asyncio.new_event_loop()
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()
            fut = asyncio.run_coroutine_threadsafe(self._connect(), self._loop)
            fut.result(timeout=90)
            self._ready = True

    async def _connect(self):
        params = StdioServerParameters(command=sys.executable, args=[_SERVER_PATH])
        self._cm = stdio_client(params)
        read, write = await self._cm.__aenter__()
        self._session = ClientSession(read, write)
        await self._session.__aenter__()
        await self._session.initialize()

    def list_tools(self):
        self._ensure_started()
        fut = asyncio.run_coroutine_threadsafe(self._session.list_tools(), self._loop)
        return fut.result(timeout=60).tools

    def call_tool(self, name: str, args: dict):
        self._ensure_started()
        fut = asyncio.run_coroutine_threadsafe(self._session.call_tool(name, args), self._loop)
        return _extract_text(fut.result(timeout=90))


_manager = _MCPManager()


def list_tools():
    """返回 MCP 工具的元数据列表（name/description/inputSchema）。"""
    return _manager.list_tools()


def get_tool_schemas():
    """把 MCP 工具转成 DeepSeek function-calling 的 schema。"""
    schemas = []
    for t in list_tools():
        schema = {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description or "",
                "parameters": t.inputSchema if t.inputSchema else {"type": "object", "properties": {}},
            },
        }
        schemas.append(schema)
    return schemas


def call_tool(name: str, args: dict):
    """同步调用一个 MCP 工具，返回文本结果。"""
    return _manager.call_tool(name, args)
