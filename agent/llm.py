# -*- coding: utf-8 -*-
"""
DeepSeek 大模型调用封装（原生 HTTP，支持工具调用 / function calling）。
"""
import json
import os
import urllib.request

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
if not API_KEY:
    # Streamlit Cloud 上密钥通过 st.secrets 注入（本地仍走环境变量）
    try:
        import streamlit as st
        API_KEY = st.secrets.get("DEEPSEEK_API_KEY", "") or ""
    except Exception:
        pass
BASE_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-chat"  # DeepSeek-V3，支持 function calling


def _post(body: dict) -> dict:
    if not API_KEY:
        raise RuntimeError("未找到环境变量 DEEPSEEK_API_KEY")
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL, data=data,
        headers={"Authorization": "Bearer " + API_KEY, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def chat_raw(messages, tools=None, temperature=0.1, max_tokens=1500):
    """调用 DeepSeek，返回完整的 assistant message（含 content 与 tool_calls）。"""
    body = {"model": MODEL, "messages": messages,
            "temperature": temperature, "max_tokens": max_tokens}
    if tools:
        body["tools"] = tools
    return _post(body)["choices"][0]["message"]


def chat(messages, temperature=0.1, max_tokens=1500):
    """普通对话，返回文本。"""
    return chat_raw(messages, temperature=temperature, max_tokens=max_tokens).get("content") or ""


def chat_stream(messages, temperature=0.3, max_tokens=2200):
    """流式调用 DeepSeek（SSE），逐块 yield 文本。"""
    if not API_KEY:
        raise RuntimeError("未找到环境变量 DEEPSEEK_API_KEY")
    body = json.dumps({
        "model": MODEL, "messages": messages,
        "temperature": temperature, "max_tokens": max_tokens, "stream": True,
    }).encode("utf-8")
    req = urllib.request.Request(BASE_URL, data=body, headers={
        "Authorization": "Bearer " + API_KEY, "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=300) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
                delta = obj["choices"][0].get("delta", {}).get("content", "")
                if delta:
                    yield delta
            except Exception:
                continue


def run_react(messages, tools, tool_executor, max_rounds=12, temperature=0.1):
    """ReAct 工具调用循环：让模型自主决定调用工具，直到给出最终文本答案。

    tool_executor(name, args) -> str，执行工具并返回文本结果。
    """
    msgs = list(messages)
    for _ in range(max_rounds):
        msg = chat_raw(msgs, tools=tools, temperature=temperature, max_tokens=1200)
        content = msg.get("content")
        tool_calls = msg.get("tool_calls")
        if content and not tool_calls:
            return content
        if tool_calls:
            msgs.append(msg)
            for tc in tool_calls:
                fn = tc.get("function", {})
                name = fn.get("name", "")
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                result = tool_executor(name, args)
                msgs.append({"role": "tool", "tool_call_id": tc.get("id", ""), "content": result})
        else:
            return content or ""
    return "（工具调用轮次用尽，未能完成）"
