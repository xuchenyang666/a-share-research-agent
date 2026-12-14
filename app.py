# -*- coding: utf-8 -*-
"""
A股上市公司智能研究助手 —— Streamlit 界面（streamlit-shadcn-ui 高级金融主题）
运行：streamlit run app.py
"""
import os
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit_shadcn_ui as ui
from plotly.subplots import make_subplots

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.graph import run, follow_up, generate_report_stream, save_full
from agent.tools import get_hot_stocks


def make_financial_charts(fin: pd.DataFrame):
    """财务图表（遵循 dataviz 规范：单轴、小倍数、细标记、图例）。"""
    if fin is None or fin.empty:
        return None, None
    years = fin["year"].astype(int).astype(str).tolist()

    # 营收 + 净利润：小倍数（各自单轴，避免双轴）
    fig1 = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14,
                         subplot_titles=("营业收入（亿元）", "归母净利润（亿元）"))
    fig1.add_trace(go.Bar(x=years, y=fin["revenue"], name="营业收入",
                          marker_color="#60A5FA"), row=1, col=1)
    fig1.add_trace(go.Bar(x=years, y=fin["net_profit"], name="归母净利润",
                          marker_color="#34D399"), row=2, col=1)
    fig1.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                       plot_bgcolor="rgba(0,0,0,0)", height=470, showlegend=False)

    # 盈利能力：三指标同轴（都是 %）
    fig2 = go.Figure()
    for col, label, color in [("gross_margin", "毛利率%", "#60A5FA"),
                              ("net_margin", "净利率%", "#34D399"),
                              ("roe", "ROE%", "#A78BFA")]:
        fig2.add_trace(go.Scatter(x=years, y=fin[col], name=label, mode="lines+markers",
                                  line=dict(width=2, color=color)))
    fig2.update_layout(title="盈利能力趋势（%）", template="plotly_dark",
                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=350,
                       legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
    return fig1, fig2


st.set_page_config(page_title="A股上市公司智能研究助手", page_icon="📈", layout="wide",
                   initial_sidebar_state="expanded")

# 深色金融背景（shadcn 组件自带样式，这里只保留底色与布局微调）
st.markdown("""
<style>
.stApp { background: #0F172A; }
header[data-testid="stHeader"] { display: none; }
.block-container { padding-top: 1.5rem; }
[data-testid="stSidebar"] { background: #0F172A; border-right: 1px solid rgba(96,165,250,0.12); }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Hero 头图（shadcn badges）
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
# 侧边栏：热门公司（动态，可刷新）
# ---------------------------------------------------------------------------
trigger = None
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
            trigger = s["name"]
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
            trigger = question.strip()

# ---------------------------------------------------------------------------
# 结果展示
# ---------------------------------------------------------------------------
if trigger:
    with st.spinner("智能体正在搜索并分析……"):
        try:
            result = run(trigger)
        except Exception as e:
            st.error("分析失败：" + str(e))
            result = None

    if result:
        st.markdown("### %s（%s）· %s" % (result.get("name"), result.get("code"),
                                           result.get("industry") or "未知行业"))
        v = result.get("valuation") or {}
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

        # shadcn Tabs（高级分页）
        tab = ui.tabs(options=["📄 研究简报", "📊 财务数据", "🏢 同业对比", "🔬 分析过程"],
                      key="main_tabs")

        if tab == "📄 研究简报":
            if result.get("report") is None:
                result["report"] = st.write_stream(generate_report_stream(result))
                save_full(result)
            else:
                st.markdown(result.get("report", ""))

        elif tab == "📊 财务数据":
            st.dataframe(result.get("financials"), use_container_width=True)
            fig1, fig2 = make_financial_charts(result.get("financials"))
            if fig1:
                st.plotly_chart(fig1, use_container_width=True)
            if fig2:
                st.plotly_chart(fig2, use_container_width=True)
            hist = result.get("history")
            if hist is not None and not hist.empty:
                fig3 = go.Figure(go.Scatter(x=hist["日期"], y=hist["收盘"], mode="lines",
                                            name="收盘价", line=dict(width=2, color="#60A5FA")))
                fig3.update_layout(title="近一年股价走势", template="plotly_dark",
                                   paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=320)
                st.plotly_chart(fig3, use_container_width=True)

        elif tab == "🏢 同业对比":
            comps = result.get("comps")
            if comps is not None and not comps.empty:
                st.dataframe(comps, use_container_width=True)
                figc = go.Figure()
                figc.add_trace(go.Bar(x=comps["公司"], y=comps["毛利率%"], name="毛利率%",
                                      marker_color="#60A5FA"))
                figc.add_trace(go.Bar(x=comps["公司"], y=comps["ROE%"], name="ROE%",
                                      marker_color="#A78BFA"))
                figc.update_layout(barmode="group", title="同业盈利能力对比（%）", template="plotly_dark",
                                   paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=360,
                                   legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
                st.plotly_chart(figc, use_container_width=True)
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
