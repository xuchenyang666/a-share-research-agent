# -*- coding: utf-8 -*-
"""生成 PPT（16:9，19页）。设计遵循 Anthropic 官方 pptx skill 规范：
   Midnight Executive 配色(藏青 #1E2761 主色)、无装饰色条、深色首尾+浅色中间、微软雅黑。"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

NAVY = RGBColor(0x1E, 0x27, 0x61)       # 主色 藏青
ICE = RGBColor(0xCA, 0xDC, 0xFC)        # 辅色 冰蓝
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x23, 0x2A, 0x38)       # 正文深灰
GRAY = RGBColor(0x5A, 0x64, 0x72)       # 次要灰
FONT = "微软雅黑"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def _bg(slide, color):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid(); bg.fill.fore_color.rgb = color; bg.line.fill.background()
    bg.shadow.inherit = False
    slide.shapes._spTree.remove(bg._element)
    slide.shapes._spTree.insert(2, bg._element)


def _page(slide, num, dark=False):
    tb = slide.shapes.add_textbox(Inches(12.2), Inches(7.05), Inches(0.85), Inches(0.35))
    tf = tb.text_frame
    tf.text = str(num)
    tf.paragraphs[0].font.size = Pt(10)
    tf.paragraphs[0].font.color.rgb = ICE if dark else GRAY
    tf.paragraphs[0].alignment = PP_ALIGN.RIGHT
    tf.paragraphs[0].font.name = FONT


def title_slide(title, subtitle, num=1):
    s = prs.slides.add_slide(BLANK)
    _bg(s, NAVY)
    tb = s.shapes.add_textbox(Inches(0.9), Inches(2.5), Inches(11.5), Inches(2.6))
    tf = tb.text_frame
    tf.text = title
    tf.paragraphs[0].font.size = Pt(44); tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = WHITE; tf.paragraphs[0].font.name = FONT
    for line in subtitle.split("\n"):
        p = tf.add_paragraph()
        p.text = line
        p.font.size = Pt(18); p.font.color.rgb = ICE; p.font.name = FONT
        p.space_after = Pt(6)
    _page(s, num, dark=True)
    return s


def content_slide(cn, en, bullets, num):
    s = prs.slides.add_slide(BLANK)
    _bg(s, WHITE)
    # 标题（靠留白区分，不用色条）
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.5), Inches(12.1), Inches(1.15))
    tf = tb.text_frame
    tf.text = cn
    tf.paragraphs[0].font.size = Pt(34); tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = NAVY; tf.paragraphs[0].font.name = FONT
    pe = tf.add_paragraph()
    pe.text = en
    pe.font.size = Pt(14); pe.font.color.rgb = RGBColor(0x6B, 0x7B, 0x99); pe.font.name = FONT
    # 正文
    body = s.shapes.add_textbox(Inches(0.75), Inches(1.75), Inches(11.9), Inches(5.1))
    bf = body.text_frame; bf.word_wrap = True
    for i, (text, lvl) in enumerate(bullets):
        p = bf.paragraphs[0] if i == 0 else bf.add_paragraph()
        p.text = ("▪ " if lvl == 0 else "      – ") + text
        p.font.size = Pt(16) if lvl == 0 else Pt(14)
        p.font.color.rgb = DARK if lvl == 0 else GRAY
        p.font.name = FONT
        p.space_after = Pt(10)
    _page(s, num)
    return s


def end_slide(title, bullets, num):
    s = prs.slides.add_slide(BLANK)
    _bg(s, NAVY)
    tb = s.shapes.add_textbox(Inches(0.9), Inches(1.5), Inches(11.5), Inches(1.2))
    tf = tb.text_frame
    tf.text = title
    tf.paragraphs[0].font.size = Pt(40); tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].font.color.rgb = WHITE; tf.paragraphs[0].font.name = FONT
    body = s.shapes.add_textbox(Inches(0.9), Inches(3.0), Inches(11.5), Inches(3.5))
    bf = body.text_frame; bf.word_wrap = True
    for i, text in enumerate(bullets):
        p = bf.paragraphs[0] if i == 0 else bf.add_paragraph()
        p.text = "▪ " + text
        p.font.size = Pt(16); p.font.color.rgb = ICE; p.font.name = FONT
        p.space_after = Pt(10)
    _page(s, num, dark=True)
    return s


# ============ 19 页 ============
title_slide("A股上市公司智能研究助手",
            "AI-Powered A-Share Research Agent\n多智能体协同 × RAG 知识库 × MCP 工具调用\n浙江工业大学 · 队长/组员（姓名·学号）", 1)

content_slide("一、作品背景", "1. Background: Why This Agent?", [
    ("券商研报/企业研究依赖人工收集财报、估值、同业数据，一份首次覆盖报告耗时数天", 0),
    ("痛点：数据分散多渠道、分析框架靠经验、非结构化信息难快速消化", 0),
    ("方案：输入公司名 → 现场搜索公开数据 → 多智能体协同 → 七段式研报（约1分钟）", 0),
    ("参考：Anthropic 官方金融智能体框架 claude-for-financial-services 的 A 股适配版（63个Skills）", 0),
], 2)

content_slide("二、数据来源（1）：公开权威数据", "2. Data Sources (1): Public & Verifiable", [
    ("财务指标：同花顺 stock_financial_abstract_ths（上市公司定期报告）", 0),
    ("估值(PE/PB/市值)：百度股市通 stock_zh_valuation_baidu（实时）", 0),
    ("行情/三大报表：新浪财经 stock_zh_a_hist / stock_financial_report_sina", 0),
    ("搜索：新浪全量5582家A股，多数据源自动切换", 0),
    ("数据源：同花顺 / 百度 / 新浪", 1),
], 3)

content_slide("二、数据来源（2）：MCP 工具层", "2. Data Sources (2): MCP Tool Layer", [
    ("通过 MCP 协议调用企业级 skills 配套的 akshare 数据服务器（9 个工具）", 0),
    ("search_stock / get_financials / get_quote / get_historical_data / get_industry_stocks / get_stock_info / get_index_data / get_market_overview / get_fund_data", 1),
    ("大模型通过 function calling 自主决定调用哪个工具、按什么顺序（ReAct）", 0),
], 4)

content_slide("二、知识库内容（RAG）", "2. Knowledge Base (RAG)", [
    ("财务分析框架：毛利率/净利率/ROE/负债率等指标解读口径、行业差异", 0),
    ("企业级 Skills 方法论：部署 claude-for-financial-services-cn（63个skill，取11个核心）", 0),
    ("业绩点评 · 可比估值 · 首次覆盖 · DCF · 三表模型 · 行业综述 · 财报前瞻 · 选股 · 事件日历", 1),
    ("同业公司池：9大行业40+代表公司", 0),
    ("检索：jieba 分词 + BM25，按任务检索最相关知识块", 0),
], 5)

content_slide("二、预处理与利用（数据流程图）", "2. Data Pipeline", [
    ("公开数据源(同花顺/百度/新浪) → 拉取+重试容错 → 清洗解析(单位统一) → 本地缓存", 0),
    ("→ 知识库切块(jieba) → BM25索引 → 按任务检索 → 注入各专家提示词", 0),
    ("数据质量：勾稽校验（资产负债表平衡、现金流勾稽）+ 异常自动检测", 0),
], 6)

content_slide("三、分析方法选择", "3. Method Selection", [
    ("多智能体协同 —— 单一模型难同时做好取数/财务/同业/报告，分工专业、可追溯", 0),
    ("工具调用(MCP) —— 数据不能靠模型'背'，必须实时查询，保证真实可核验", 0),
    ("RAG —— 63个skill方法论太多，按需检索最相关知识，省token且精准", 0),
    ("流式输出 —— 长报告逐字生成，感知快", 0),
], 7)

content_slide("三、智能体架构", "3. Agent Architecture (Supervisor + 4 Agents)", [
    ("Supervisor（DeepSeek动态决策：财务→同业→完成，无数据自动跳过）", 0),
    ("DataAgent 数据检索(ReAct工具调用/MCP)", 1),
    ("FinancialAnalyst 财务分析 → CompsAnalyst 同业对比 → ReportWriter 报告撰写", 1),
    ("各专家加载对应 skill 方法论（RAG 检索），报告流式生成", 1),
], 8)

content_slide("三、工作流程（七步）", "3. Workflow (7 Steps)", [
    ("输入 → ①解析公司 → ②ReAct工具调用取数 → ③异常检测+勾稽校验 → ④财务分析 → ⑤同业对比 → ⑥报告撰写 → ⑦输出", 0),
    ("输出：估值卡片 + 七段式研报 + 财务图表 + 同业对比 + 多轮追问", 0),
], 9)

content_slide("三、技术栈 + 多智能体分工", "3. Tech Stack & Agent Roles", [
    ("技术栈：DeepSeek · LangGraph · akshare · MCP · Streamlit · plotly · BM25(jieba)", 0),
    ("DataAgent——搜索/取数/同业池（工具调用）", 1),
    ("FinancialAnalyst——营收利润趋势、盈利质量、偿债现金流（china-earnings-analysis）", 1),
    ("CompsAnalyst——行业地位、相对估值（china-comps-analysis）", 1),
    ("ReportWriter——七段式研报（china-initiating-coverage）", 1),
], 10)

content_slide("四、创新性与独特视角", "4. Innovation & Unique Angle", [
    ("创新1：MCP 真调用企业级 Skills 的数据工具（非简单参考）", 0),
    ("创新2：RAG 知识库——把63个专业方法论做成可检索知识库，按任务注入", 0),
    ("创新3：企业级数据质量——勾稽校验 + 异常自动检测", 0),
    ("独特视角：不是'问答式工具'，而是'研究员式协作'——多专家各司其职、主管调度", 0),
], 11)

content_slide("五、结果解读（案例：宁德时代）", "5. Results (Case: CATL)", [
    ("输入'宁德时代' → 七段式研报", 0),
    ("财务：营收五年3.25倍、毛利率V型修复至26.27%、ROE 24.91%", 1),
    ("同业：营收是第二名6.7倍、净利润是其余四家总和的10倍（断层领先）", 1),
    ("估值：PE(TTM)10.86、PB2.46、PEG<1", 1),
    ("数据质量：资产负债表平衡（差异0.000%）、现金流勾稽（口径差异9.85%）", 1),
], 12)

content_slide("五、问题与改进建议（1）", "5. Issues & Improvements (1)", [
    ("同业池为手工curated（9行业40家）→ 接入动态行业分类", 0),
    ("估值维度少（仅PE/PB）→ 增加PS/EV/EBITDA、52周高低、历史分位", 0),
    ("无一致预期对比 → 接入机构一致预期（需券商数据源）", 0),
], 13)

content_slide("五、问题与改进建议（2）", "5. Issues & Improvements (2)", [
    ("财务数据为年度快照 → 增加数据时间戳 + 季度数据", 0),
    ("ReAct取数依赖模型稳定性 → 确定性取数兜底（已做）+ 错误自动重试", 0),
    ("无端到端评测体系 → 建立测试案例集 + 输出质量评分", 0),
], 14)

content_slide("五、风险识别与应对", "5. Risk & Mitigation", [
    ("模型幻觉（编造数据）→ 数据全部实时查询 + 只读SQL校验 + 勾稽校验", 0),
    ("数据时效/口径 → 报告标注数据来源与口径说明（年度 vs 三季报）", 0),
    ("数据安全 → 仅用公开数据、不含个人隐私、免责声明", 0),
], 15)

content_slide("六、应用界面", "6. Application Interface", [
    ("【此处贴 Streamlit 界面截图】", 0),
    ("估值卡片 + 异常警告 + 数据质量校验 + 七段式研报（流式）+ Tab分页", 0),
    ("展开'分析过程'可见：工具调用轨迹 + Supervisor调度 + 各专家产出", 0),
], 16)

content_slide("六、提示词示例与结果（1）", "6. Test Cases & Output (1)", [
    ("测试1：'宁德时代' → 七段式研报，营收CAGR、V型毛利率、同业断层领先均准确", 0),
    ("测试2：'贵州茅台' → 正确识别白酒龙头，抓出2025年营收/净利首次负增长", 0),
    ("测试3：'孚能科技' → 异常检测标出营收-21.95%、净利-124.71%，提示亏损风险", 0),
], 17)

content_slide("六、提示词示例与结果（2）", "6. Test Cases & Output (2)", [
    ("DataAgent 工具调用轨迹：search_stock → get_financials(MCP) → get_valuation → get_price_history(MCP) → get_peers", 0),
    ("Supervisor 调度：financial_analyst → comps_analyst → finish", 0),
    ("追问：'为什么2022年毛利率降到20.25%？' → 碳酸锂涨价挤压中游", 0),
], 18)

end_slide("总结", [
    "从实际问题出发，用多智能体 + RAG + 工具调用，把企业级研究方法做成可用产品",
    "Demo 链接 / 二维码【此处贴】",
    "免责声明：本作品仅供学习研究参考，不构成投资建议",
    "组员分工标注 + 致谢",
], 19)

out = "D:/cxdownload/chatbi/docs/金融-浙江工业大学-队长姓名-A股上市公司智能研究助手.pptx"
prs.save(out)
print("已生成:", out)
