# -*- coding: utf-8 -*-
"""
A股上市公司智能研究助手 —— Streamlit 界面（深色金融主题）
运行：streamlit run app.py
"""
import os
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.graph import run, follow_up, generate_report_stream, save_full
from agent.tools import get_hot_stocks


def make_financial_charts(fin: pd.DataFrame):
    """财务数据两张图：营收利润 + 盈利能力趋势（暗色主题）。"""
    if fin is None or fin.empty:
        return None, None
    years = fin["year"].astype(int).astype(str).tolist()

    fig1 = make_subplots(specs=[[{"secondary_y": True}]])
    fig1.add_trace(go.Bar(x=years, y=fin["revenue"], name="营业收入(亿元)"), secondary_y=False)
    fig1.add_trace(go.Scatter(x=years, y=fin["net_profit"], name="归母净利润(亿元)",
                              mode="lines+markers"), secondary_y=True)
    fig1.update_layout(title="营收与净利润（近5年）", template="plotly_dark",
                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=360)

    fig2 = go.Figure()
    for col, label in [("gross_margin", "毛利率%"), ("net_margin", "净利率%"), ("roe", "ROE%")]:
        fig2.add_trace(go.Scatter(x=years, y=fin[col], name=label, mode="lines+markers"))
    fig2.update_layout(title="盈利能力趋势", template="plotly_dark",
                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=360)
    return fig1, fig2


st.set_page_config(page_title="A股上市公司智能研究助手", page_icon="📈", layout="wide",
                   initial_sidebar_state="expanded")

# ---------------------------------------------------------------------------
# 自定义 CSS（高级金融主题）
# ---------------------------------------------------------------------------
st.markdown("""
<style>
/* 全局背景 */
.stApp { background: radial-gradient(1200px 600px at 80% -10%, rgba(96,165,250,0.10), transparent), #0F172A; }
/* 隐藏 Streamlit 默认顶栏，避免遮挡内容 */
header[data-testid="stHeader"] { display: none; }
.block-container { padding-top: 2rem; }

/* Hero 头图 */
.hero { background: linear-gradient(135deg, rgba(96,165,250,0.12), rgba(96,165,250,0.03) 60%, transparent);
        border: 1px solid rgba(96,165,250,0.18); border-radius: 16px; padding: 22px 26px; margin-bottom: 8px; }
.hero-title { font-size: 1.9rem; font-weight: 700; color: #F1F5FB; letter-spacing: .5px; }
.hero-sub { color: #94A3B8; margin: 6px 0 14px; font-size: .95rem; }
.hero-badges { display: flex; flex-wrap: wrap; gap: 8px; }
.badge { background: rgba(96,165,250,0.14); color: #93C5FD; border: 1px solid rgba(96,165,250,0.25);
         padding: 4px 12px; border-radius: 999px; font-size: .78rem; }

/* 指标卡片 */
[data-testid="stMetric"] { background: rgba(96,165,250,0.05); border: 1px solid rgba(96,165,250,0.18);
                           border-radius: 12px; padding: 14px 16px; }
[data-testid="stMetricValue"] { color: #60A5FA; font-weight: 700; }

/* 标题 */
h1, h2, h3 { color: #E5EAF2; }
h3 { border-left: 3px solid #60A5FA; padding-left: 10px; }

/* 侧边栏 */
[data-testid="stSidebar"] { background: #0F172A; border-right: 1px solid rgba(96,165,250,0.12); }
[data-testid="stSidebar"] button { border: 1px solid rgba(96,165,250,0.2); border-radius: 8px; }

/* 输入框 */
[data-testid="stTextInput"] input { background: rgba(30,41,59,0.8); border: 1px solid rgba(96,165,250,0.3); }
[data-testid="stTextInput"] input:focus { border-color: #60A5FA; box-shadow: 0 0 0 1px #60A5FA; }

/* 按钮 */
.stButton > button { background: #2563EB; color: white; border: none; border-radius: 8px; font-weight: 600; }
.stButton > button:hover { background: #3B82F6; }

/* 展开器 */
[data-testid="stExpander"] { border: 1px solid rgba(96,165,250,0.15); border-radius: 10px; }

/* 报告正文 */
[data-testid="stMarkdownContainer"] h2 { color: #60A5FA; font-size: 1.15rem; margin-top: 1.1rem; }

/* 警告 */
[data-testid="stAlert"] { border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Hero 头图
# ---------------------------------------------------------------------------
st.markdown("""
<div class="hero">
  <div class="hero-title">📈 A股上市公司智能研究助手</div>
  <div class="hero-sub">输入一家公司，现场检索公开数据，多智能体协同生成券商级研究简报</div>
  <div class="hero-badges">
    <span class="badge">🧠 多智能体协同</span>
    <span class="badge">📚 RAG 知识库</span>
    <span class="badge">🔌 MCP 工具调用</span>
    <span class="badge">✅ 勾稽校验</span>
    <span class="badge">⚡ 流式报告</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 侧边栏：热门公司（动态，可刷新）
# ---------------------------------------------------------------------------
trigger = None
with st.sidebar:
    st.markdown("### 🔥 热门公司")
    st.caption("按当日成交额，点击直接查询")
    if st.button("🔄 刷新", use_container_width=True):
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
        if st.button(label, use_container_width=True, key="hot_" + s["code"]):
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
    st.write("")
    if st.button("生成研报", type="primary", use_container_width=True):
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
        # 公司信息 + 估值摘要
        st.markdown("### %s（%s）· %s" % (result.get("name"), result.get("code"),
                                           result.get("industry") or "未知行业"))
        v = result.get("valuation") or {}
        m1, m2, m3 = st.columns(3)
        m1.metric("总市值（亿元）", v.get("market_cap") or "—")
        m2.metric("PE (TTM)", v.get("pe_ttm") or "—")
        m3.metric("PB", v.get("pb") or "—")

        anomalies = result.get("anomalies")
        if anomalies:
            st.warning("⚠️ 数据异常检测：\n\n" + "\n\n".join("- " + a for a in anomalies))

        crossval = result.get("crossval")
        if crossval:
            cv_text = " ｜ ".join(
                ("✅" if c["status"] in ("通过", "基本一致") else "⚠️") + " " + c["check"]
                for c in crossval)
            st.caption("🔍 数据质量校验（勾稽）：" + cv_text)

        # Tab 分页布局
        tab1, tab2, tab3, tab4 = st.tabs(["📄 研究简报", "📊 财务数据", "🏢 同业对比", "🔬 分析过程"])

        with tab1:
            if result.get("report") is None:
                result["report"] = st.write_stream(generate_report_stream(result))
                save_full(result)
            else:
                st.markdown(result.get("report", ""))

        with tab2:
            st.dataframe(result.get("financials"), use_container_width=True)
            fig1, fig2 = make_financial_charts(result.get("financials"))
            if fig1:
                st.plotly_chart(fig1, use_container_width=True)
            if fig2:
                st.plotly_chart(fig2, use_container_width=True)
            hist = result.get("history")
            if hist is not None and not hist.empty:
                fig3 = go.Figure(go.Scatter(x=hist["日期"], y=hist["收盘"], mode="lines", name="收盘价",
                                            line=dict(color="#60A5FA")))
                fig3.update_layout(title="近一年股价走势", template="plotly_dark",
                                   paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=320)
                st.plotly_chart(fig3, use_container_width=True)

        with tab3:
            comps = result.get("comps")
            if comps is not None and not comps.empty:
                st.dataframe(comps, use_container_width=True)
                figc = go.Figure()
                figc.add_trace(go.Bar(x=comps["公司"], y=comps["毛利率%"], name="毛利率%"))
                figc.add_trace(go.Bar(x=comps["公司"], y=comps["ROE%"], name="ROE%"))
                figc.update_layout(barmode="group", title="同业盈利能力对比", template="plotly_dark",
                                   paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=360)
                st.plotly_chart(figc, use_container_width=True)
            else:
                st.info("该公司暂未纳入同业公司池，暂无同业对比数据")

        with tab4:
            st.markdown("**① DataAgent（数据检索）** —— 自主调用工具收集数据（财务/行情经 MCP 协议调 akshare 工具）：")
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
    if st.button("追问", key="followup_btn"):
        if fq.strip():
            with st.spinner("思考中……"):
                ans = follow_up(st.session_state["last_result"], fq.strip())
            st.markdown("**❓ 问：** " + fq.strip())
            st.markdown("**💡 答：** " + ans)
