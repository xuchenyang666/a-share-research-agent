# -*- coding: utf-8 -*-
"""
A股上市公司智能研究助手 —— Streamlit 界面（streamlit-shadcn-ui 高级金融主题）
运行：streamlit run app.py
"""
import os
import sys

import pandas as pd
import streamlit as st
import streamlit_shadcn_ui as ui

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.graph import run, follow_up, generate_report_stream, save_full
from agent.tools import get_hot_stocks


def _prepare_fin_chart_df(fin: pd.DataFrame) -> pd.DataFrame:
    """把财务数据整理成 shadcn 图表用的宽表（中文列名 + 年份字符串）。"""
    cols = {}
    for en, cn in [("year", "年份"), ("revenue", "营收(亿元)"), ("net_profit", "净利润(亿元)"),
                   ("gross_margin", "毛利率(%)"), ("net_margin", "净利率(%)"), ("roe", "ROE(%)")]:
        if en in fin.columns:
            cols[en] = cn
    df = fin[list(cols)].rename(columns=cols).copy()
    if "年份" in df.columns:
        df["年份"] = df["年份"].astype(int).astype(str)
    return df


st.set_page_config(page_title="A股上市公司智能研究助手", page_icon="📈", layout="wide",
                   initial_sidebar_state="expanded")

# 深色背景 + 隐藏顶栏（其余样式交给 shadcn）
st.markdown("""
<style>
.stApp { background: #0F172A; }
header[data-testid="stHeader"] { display: none; }
.block-container { padding-top: 1.2rem; max-width: 1200px; }
[data-testid="stSidebar"] { background: #0F172A; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------
st.markdown("### 📈 A股上市公司智能研究助手")
st.caption("输入一家公司，现场检索公开数据，多智能体协同生成券商级研究简报")
ui.badges([
    ("🕸️ 多智能体协同", "secondary"),
    ("📚 RAG 知识库", "secondary"),
    ("🔌 MCP 工具调用", "secondary"),
    ("✅ 勾稽校验", "secondary"),
    ("⚡ 流式报告", "secondary"),
])

# ---------------------------------------------------------------------------
# 侧边栏
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🔥 热门公司")
    st.caption("按当日成交额，点击直接查询")
    if ui.button("🔄 刷新", key="refresh_hot", width="stretch"):
        st.session_state.pop("hot_stocks", None)
    hot = st.session_state.get("hot_stocks")
    if hot is None:
        with st.spinner("加载热门公司……"):
            hot = get_hot_stocks(8)
        st.session_state["hot_stocks"] = hot
    if not hot:
        st.caption("⚠️ 热门数据源暂时不可用（不影响搜索分析）")
    for s in hot:
        pct = s["pct"] if pd.notna(s["pct"]) else 0.0
        label = "%s  %+.2f%%" % (s["name"], pct)
        if st.button(label, key="hot_" + s["code"]):
            st.session_state["_query"] = s["name"]
    st.divider()
    st.caption("**数据源**：同花顺 / 百度 / 新浪（公开接口）\n\n"
               "**模型**：DeepSeek\n\n"
               "**参考**：Anthropic 金融智能体框架 A股适配版")

# ---------------------------------------------------------------------------
# 输入区
# ---------------------------------------------------------------------------
c1, c2 = st.columns([5, 1])
with c1:
    question = st.text_input("🔍 输入公司名或股票代码", key="qbox",
                             placeholder="例如：宁德时代 / 300750 / 宇树科技")
with c2:
    st.write("")
    if ui.button("生成研报", key="gen_btn", variant="default", width="stretch"):
        if question.strip():
            st.session_state["_query"] = question.strip()

# ---------------------------------------------------------------------------
# 结果展示
# ---------------------------------------------------------------------------
query = st.session_state.pop("_query", None)
if query:
    with st.spinner("智能体正在搜索并分析……"):
        try:
            st.session_state["last_result"] = run(query)
        except Exception as e:
            st.error("分析失败：" + str(e))
            st.session_state["last_result"] = None

result = st.session_state.get("last_result")
if result:
        name = result.get("name")
        code = result.get("code")
        industry = result.get("industry") or "未知行业"
        v = result.get("valuation") or {}

        # 公司卡片
        ui.card(title="%s（%s）" % (name, code),
                description="行业：%s" % industry,
                content="最新估值：总市值 %s 亿元 · PE(TTM) %s · PB %s"
                        % (v.get("market_cap") or "—", v.get("pe_ttm") or "—", v.get("pb") or "—"))

        # 估值指标卡
        m1, m2, m3 = st.columns(3)
        with m1:
            ui.metric_card(label="总市值（亿元）", value=v.get("market_cap") or "—")
        with m2:
            ui.metric_card(label="PE (TTM)", value=v.get("pe_ttm") or "—")
        with m3:
            ui.metric_card(label="PB", value=v.get("pb") or "—")

        anomalies = result.get("anomalies")
        if anomalies:
            st.warning("⚠️ 数据异常检测：\n\n" + "\n\n".join("- " + a for a in anomalies))

        crossval = result.get("crossval")
        if crossval:
            cv_text = " ｜ ".join(
                ("✅" if c["status"] in ("通过", "基本一致") else "⚠️") + " " + c["check"]
                for c in crossval)
            st.caption("🔍 数据质量校验（勾稽）：" + cv_text)

        # shadcn 分页
        tab = ui.tabs(options=["📄 研究简报", "📊 财务数据", "🏢 同业对比", "🔬 分析过程"],
                      key="main_tabs")

        if tab == "📄 研究简报":
            if result.get("report") is None:
                result["report"] = st.write_stream(generate_report_stream(result))
                save_full(result)
            else:
                st.markdown(result.get("report", ""))

        elif tab == "📊 财务数据":
            fin = result.get("financials")
            if fin is not None and not fin.empty:
                cdf = _prepare_fin_chart_df(fin)
                ui.bar_chart(cdf, x="年份", y=["营收(亿元)"], title="营业收入（亿元）",
                             show_legend=False)
                ui.bar_chart(cdf, x="年份", y=["净利润(亿元)"], title="归母净利润（亿元）",
                             show_legend=False)
                ui.line_chart(cdf, x="年份", y=["毛利率(%)", "净利率(%)", "ROE(%)"],
                              title="盈利能力趋势")
                st.dataframe(fin, use_container_width=True)
            hist = result.get("history")
            if hist is not None and not hist.empty:
                hdf = hist[["日期", "收盘"]].copy()
                ui.line_chart(hdf, x="日期", y=["收盘"], title="近一年股价走势", show_legend=False)

        elif tab == "🏢 同业对比":
            comps = result.get("comps")
            if comps is not None and not comps.empty:
                ui.bar_chart(comps, x="公司", y=["毛利率%", "ROE%"], title="同业盈利能力对比（%）")
                st.dataframe(comps, use_container_width=True)
            else:
                st.info("该公司暂未纳入同业公司池，暂无同业对比数据")

        elif tab == "🔬 分析过程":
            st.markdown("**① DataAgent（数据检索）** —— 自主调用工具收集数据：")
            trace = result.get("tool_trace")
            if trace:
                for t in trace:
                    st.markdown("- `" + t + "`")
            st.markdown("**② Supervisor（调度主管）** —— 动态调度轨迹：")
            sup = result.get("supervisor_trace")
            if sup:
                st.markdown("- `" + " → ".join(sup) + "`")
            st.markdown("**③ FinancialAnalyst（财务分析专家）** 输出：")
            st.markdown(result.get("financial_analysis", ""))
            st.markdown("**④ CompsAnalyst（同业对比专家）** 输出：")
            st.markdown(result.get("comps_analysis", ""))
            st.markdown("**⑤ ReportWriter（报告撰写专家）** 汇总为最终研报（见「研究简报」页签）")

        st.session_state["last_result"] = result

# ---------------------------------------------------------------------------
# 多轮追问
# ---------------------------------------------------------------------------
if "last_result" in st.session_state:
    st.markdown("---")
    st.markdown("### 💬 继续追问")
    st.caption("基于上面的研究结果继续提问，例如：毛利率为什么下降？同业里谁最便宜？")
    fq = st.text_input("你的追问", key="followup_q")
    if ui.button("追问", key="followup_btn"):
        if fq.strip():
            with st.spinner("思考中……"):
                ans = follow_up(st.session_state["last_result"], fq.strip())
            st.markdown("**❓ 问：** " + fq.strip())
            st.markdown("**💡 答：** " + ans)
