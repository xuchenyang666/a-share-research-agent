// 生成 PPT —— 完整遵循 Anthropic 官方 pptx skill 的 structured deck 规范：
// theme + defineSlideMaster 布局 + 占位符填充 + 分节 + writeFile 后 applyTheme
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("C:/Users/XCY/.claude/skills/pptx/scripts/apply_theme.js");

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";

// 主题（skill：pres.theme 只接受两个字体；颜色走 applyTheme）
const FONT = "微软雅黑";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

const THEME = {
  name: "Midnight Executive",
  headFontFace: FONT, bodyFontFace: FONT,
  colors: {
    dk1: "1E2761", lt1: "FFFFFF", dk2: "232A38", lt2: "CADCFC",
    accent1: "1E2761", accent2: "CADCFC", accent3: "5A6472",
    accent4: "34D399", accent5: "F87171", accent6: "FBBF24",
    hlink: "1E2761", folHlink: "5A6472",
  },
};

const NAVY = "1E2761", ICE = "CADCFC", TINT = "EEF2FA", WHITE = "FFFFFF",
      DARK = "232A38", GRAY = "5A6472";

// ---------- 布局（skill：一个布局对应一种页面骨架） ----------
pres.defineSlideMaster({
  title: "TITLE",
  background: { color: NAVY },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.9, y: 2.5, w: 11.5, h: 1.1, fontSize: 44, bold: true, color: WHITE, align: "left", valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 0.9, y: 3.75, w: 11.5, h: 2.0, fontSize: 16, color: ICE, align: "left" }, text: "" } },
  ],
});

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 1.35, y: 0.72, w: 11.3, h: 0.65, fontSize: 30, bold: true, color: NAVY, align: "left", valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 1.37, y: 1.48, w: 11.2, h: 0.32, fontSize: 12, color: "6B7B99", align: "left" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 2.1, w: 11.7, h: 4.7, fontSize: 15, color: DARK, align: "left", valign: "top" }, text: "" } },
  ],
});

// ---------- 通用组件（skill：卡片/大数字/流程在布局之上逐页组合） ----------
function pageNum(s, num, dark) {
  s.addText(String(num), { x: 12.5, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: dark ? ICE : GRAY, align: "right", fontFace: FONT });
}
function circle(s, x, y, w, h, char, bgColor, charColor, size) {
  s.addShape("ellipse", { x, y, w, h, fill: { color: bgColor } });
  s.addText(char, { x, y, w, h, fontSize: size || 22, bold: true, color: charColor || WHITE, align: "center", valign: "middle", fontFace: FONT });
}
function card(s, x, y, w, h, title, body, titleColor) {
  s.addShape("roundRect", { x, y, w, h, rectRadius: 0.06, fill: { color: TINT }, line: { color: "DCE4F2", width: 0.75 } });
  if (title) s.addText(title, { x: x + 0.25, y: y + 0.12, w: w - 0.5, h: 0.45, fontSize: 16, bold: true, color: titleColor || NAVY, valign: "middle", fontFace: FONT });
  s.addText(body, { x: x + 0.25, y: y + (title ? 0.62 : 0.15), w: w - 0.5, h: h - (title ? 0.75 : 0.3), fontSize: 12.5, color: DARK, valign: "top", fontFace: FONT, breakLine: true });
}
function flowRow(s, y, steps, boxW, boxH, fs) {
  const n = steps.length, gap = 0.28, total = n * boxW + (n - 1) * gap, sx = (13.333 - total) / 2;
  steps.forEach((st, i) => {
    const x = sx + i * (boxW + gap);
    s.addShape("roundRect", { x, y, w: boxW, h: boxH, rectRadius: 0.1, fill: { color: NAVY } });
    s.addText(st, { x, y, w: boxW, h: boxH, fontSize: fs || 12, color: WHITE, align: "center", valign: "middle", fontFace: FONT });
    if (i < n - 1) s.addText("→", { x: x + boxW, y, w: gap, h: boxH, fontSize: 16, bold: true, color: NAVY, align: "center", valign: "middle", fontFace: FONT });
  });
}
function stat(s, x, y, w, number, label) {
  s.addText(number, { x, y, w, h: 0.85, fontSize: 44, bold: true, color: NAVY, align: "center", valign: "middle", fontFace: FONT });
  s.addText(label, { x, y: y + 0.88, w, h: 0.45, fontSize: 13, color: GRAY, align: "center", fontFace: FONT });
}

// ================= 分节 + 19 页 =================
// 第1页 封面
{
  pres.addSection({ title: "封面" });
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "封面" });
  s.addShape("ellipse", { x: 10.2, y: -1.5, w: 5.5, h: 5.5, fill: { color: "2A3A80", transparency: 40 } });
  s.addShape("ellipse", { x: 11.2, y: -0.8, w: 4.0, h: 4.0, fill: { color: "33479B", transparency: 40 } });
  s.addText("A股上市公司智能研究助手", { placeholder: "title" });
  s.addText("AI-Powered A-Share Research Agent\n多智能体协同 × RAG 知识库 × MCP 工具调用\n\n浙江工业大学 · 队长/组员（姓名·学号）", { placeholder: "subtitle" });
  pageNum(s, 1, true);
}

// 第2页 背景
{
  pres.addSection({ title: "作品背景" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "作品背景" });
  s.addText("作品背景：为什么需要这个智能体？", { placeholder: "title" });
  s.addText("1. Background: Why This Agent?", { placeholder: "subtitle" });
  card(s, 0.7, 2.0, 5.6, 4.4, "❌ 痛点", "券商研报/企业研究依赖人工收集财报、估值、同业数据\n\n数据分散在多个渠道，口径不一\n\n分析框架依赖个人经验，难标准化\n\n一份首次覆盖报告耗时数天", "B0483F");
  card(s, 7.0, 2.0, 5.6, 4.4, "✅ 我们的方案", "输入公司名 → 现场搜索公开数据 → 多智能体协同分析 → 七段式研报\n\n约 1 分钟出结果\n\n数据真实可核验、流程可追溯\n\n参考 Anthropic 官方金融智能体框架（63个Skills）", "1E7A3C");
  pageNum(s, 2);
}

// 第3页 数据来源
{
  pres.addSection({ title: "数据收集与处理" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "数据收集与处理" });
  s.addText("数据来源：公开权威数据", { placeholder: "title" });
  s.addText("2. Data Sources: Public & Verifiable", { placeholder: "subtitle" });
  const rows = [
    ["财", "财务指标", "同花顺 stock_financial_abstract_ths（上市公司定期报告）"],
    ["估", "估值 PE/PB/市值", "百度股市通 stock_zh_valuation_baidu（实时）"],
    ["行", "行情/三大报表", "新浪财经 stock_zh_a_hist / stock_financial_report_sina"],
    ["搜", "公司搜索", "新浪全量 5582 家 A 股，多数据源自动切换"],
  ];
  rows.forEach((r, i) => {
    const y = 2.0 + i * 1.15;
    circle(s, 0.8, y, 0.7, 0.7, r[0], NAVY, WHITE, 24);
    s.addText(r[1], { x: 1.7, y: y - 0.05, w: 3.2, h: 0.5, fontSize: 16, bold: true, color: NAVY, fontFace: FONT });
    s.addText(r[2], { x: 1.7, y: y + 0.42, w: 9.5, h: 0.4, fontSize: 13, color: GRAY, fontFace: FONT });
  });
  pageNum(s, 3);
}

// 第4页 MCP
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "数据收集与处理" });
  s.addText("数据来源：MCP 工具层", { placeholder: "title" });
  s.addText("2. Data Sources: MCP Tool Layer", { placeholder: "subtitle" });
  card(s, 0.7, 2.0, 11.9, 1.15, "数据源 → akshare → MCP（三层关系）",
    "同花顺/百度/新浪是数据来源；akshare 是抓取这些数据的工具库；MCP 协议封装成 9 个工具供大模型调用");
  const tools = ["search_stock", "get_financials", "get_quote", "get_historical_data", "get_industry_stocks",
    "get_stock_info", "get_index_data", "get_market_overview", "get_fund_data"];
  tools.forEach((t, i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.7 + col * 4.05, y = 3.4 + row * 0.68;
    s.addShape("roundRect", { x, y, w: 3.85, h: 0.56, rectRadius: 0.12, fill: { color: TINT }, line: { color: "B9C7E8", width: 0.75 } });
    s.addText(t, { x, y, w: 3.85, h: 0.56, fontSize: 11.5, color: DARK, align: "center", valign: "middle", fontFace: FONT });
  });
  card(s, 0.7, 5.55, 11.9, 1.35, "大模型自主规划工具调用（ReAct）",
    "DeepSeek 通过 function calling 自主决定调用哪个工具、按什么顺序、何时停止 —— 这是「智能体」区别于「脚本」的关键");
  pageNum(s, 4);
}

// 第5页 知识库
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "数据收集与处理" });
  s.addText("知识库内容（RAG）", { placeholder: "title" });
  s.addText("2. Knowledge Base (RAG)", { placeholder: "subtitle" });
  card(s, 0.7, 2.0, 5.8, 2.15, "📐 财务分析框架", "毛利率/净利率/ROE/负债率等指标的解读口径、行业差异（白酒>70%、电池15-25%）");
  card(s, 6.8, 2.0, 5.8, 2.15, "🧠 企业级 Skills 方法论", "部署 claude-for-financial-services-cn（63个skill，取11个核心）");
  card(s, 0.7, 4.35, 5.8, 2.15, "🏢 同业公司池", "9 大行业 40+ 代表公司（动力电池/新能源车/白酒/家电/半导体/银行/保险/医药/机器人）");
  card(s, 6.8, 4.35, 5.8, 2.15, "🔍 检索方式", "jieba 分词 + BM25 索引，按任务检索最相关的知识块，注入各专家提示词");
  pageNum(s, 5);
}

// 第6页 数据流程
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "数据收集与处理" });
  s.addText("预处理与利用（数据流程图）", { placeholder: "title" });
  s.addText("2. Data Pipeline", { placeholder: "subtitle" });
  flowRow(s, 2.2, ["公开数据源\n同花顺/百度/新浪", "拉取\n重试容错", "清洗解析\n单位统一", "本地缓存", "知识库切块\njieba", "BM25检索\nRAG"], 1.75, 1.35, 10.5);
  s.addText("→ 按任务检索最相关知识块 → 注入各专家提示词", { x: 1.5, y: 3.85, w: 10.3, h: 0.5, fontSize: 15, bold: true, color: NAVY, align: "center", fontFace: FONT });
  card(s, 1.5, 4.55, 10.3, 1.8, "🔒 数据质量保障", "勾稽校验：资产负债表平衡、现金流量表勾稽\n\n异常自动检测：营收转负、ROE骤降、存货周转恶化等");
  pageNum(s, 6);
}

// 第7页 方法
{
  pres.addSection({ title: "分析与智能体设计" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "分析与智能体设计" });
  s.addText("分析方法选择", { placeholder: "title" });
  s.addText("3. Method Selection: Why These Tech?", { placeholder: "subtitle" });
  card(s, 0.7, 2.0, 5.8, 2.15, "🧠 多智能体协同", "单一模型难同时做好取数/财务/同业/报告，分工专业、可并行、可追溯");
  card(s, 6.8, 2.0, 5.8, 2.15, "🔌 工具调用(MCP)", "数据不能靠模型'背'，必须实时查询，保证真实可核验、非幻觉");
  card(s, 0.7, 4.35, 5.8, 2.15, "📚 RAG 检索增强", "63个skill方法论太多，按需检索最相关知识，省token且精准");
  card(s, 6.8, 4.35, 5.8, 2.15, "⚡ 流式输出", "长报告逐字生成，感知快，不干等");
  pageNum(s, 7);
}

// 第8页 架构图
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "分析与智能体设计" });
  s.addText("智能体架构：Supervisor 调度 4 专家", { placeholder: "title" });
  s.addText("3. Agent Architecture", { placeholder: "subtitle" });
  s.addShape("roundRect", { x: 5.2, y: 1.85, w: 2.9, h: 0.6, rectRadius: 0.15, fill: { color: GRAY } });
  s.addText("用户输入公司名/代码", { x: 5.2, y: 1.85, w: 2.9, h: 0.6, fontSize: 12, color: WHITE, align: "center", valign: "middle", fontFace: FONT });
  s.addText("↓", { x: 6.3, y: 2.45, w: 0.6, h: 0.4, fontSize: 18, bold: true, color: NAVY, align: "center" });
  s.addShape("roundRect", { x: 3.9, y: 2.9, w: 5.5, h: 0.85, rectRadius: 0.1, fill: { color: NAVY } });
  s.addText("Supervisor 调度主管\nDeepSeek 动态决策：财务→同业→完成", { x: 3.9, y: 2.9, w: 5.5, h: 0.85, fontSize: 12, color: WHITE, align: "center", valign: "middle", fontFace: FONT, breakLine: true });
  s.addText("↓", { x: 6.3, y: 3.75, w: 0.6, h: 0.4, fontSize: 18, bold: true, color: NAVY, align: "center" });
  const agents = [
    ["DataAgent", "数据检索\nReAct+MCP"], ["FinancialAnalyst", "财务分析\nRAG知识"],
    ["CompsAnalyst", "同业对比\nRAG知识"], ["ReportWriter", "报告撰写\n流式输出"],
  ];
  agents.forEach((a, i) => {
    const x = 0.6 + i * 3.1;
    s.addShape("roundRect", { x, y: 4.2, w: 2.8, h: 1.15, rectRadius: 0.08, fill: { color: i === 3 ? "2A3A80" : TINT }, line: { color: "B9C7E8", width: 1 } });
    s.addText(a[0], { x, y: 4.35, w: 2.8, h: 0.4, fontSize: 13, bold: true, color: i === 3 ? WHITE : NAVY, align: "center", fontFace: FONT });
    s.addText(a[1], { x, y: 4.75, w: 2.8, h: 0.5, fontSize: 10.5, color: i === 3 ? ICE : GRAY, align: "center", fontFace: FONT, breakLine: true });
    if (i < 3) s.addText("→", { x: x + 2.8, y: 4.4, w: 0.3, h: 0.5, fontSize: 14, bold: true, color: NAVY, align: "center" });
  });
  s.addText("↓", { x: 6.3, y: 5.35, w: 0.6, h: 0.4, fontSize: 18, bold: true, color: NAVY, align: "center" });
  s.addShape("roundRect", { x: 3.9, y: 5.75, w: 5.5, h: 0.6, rectRadius: 0.1, fill: { color: ICE } });
  s.addText("七段式研究简报", { x: 3.9, y: 5.75, w: 5.5, h: 0.6, fontSize: 13, bold: true, color: NAVY, align: "center", valign: "middle", fontFace: FONT });
  pageNum(s, 8);
}

// 第9页 工作流
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "分析与智能体设计" });
  s.addText("工作流程（七步）", { placeholder: "title" });
  s.addText("3. Workflow: 7 Steps", { placeholder: "subtitle" });
  flowRow(s, 2.6, ["①解析\n公司", "②ReAct\n工具取数", "③异常检测\n勾稽校验", "④财务\n分析", "⑤同业\n对比", "⑥报告\n撰写", "⑦输出"], 1.68, 1.35, 10);
  card(s, 1.5, 4.5, 10.3, 1.9, "输出内容", "估值卡片 + 七段式研报 + 财务图表 + 同业对比图 + 多轮追问\n\n（研报为流式生成，逐字显示）");
  pageNum(s, 9);
}

// 第10页 技术栈
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "分析与智能体设计" });
  s.addText("技术栈 + 多智能体分工", { placeholder: "title" });
  s.addText("3. Tech Stack & Agent Roles", { placeholder: "subtitle" });
  card(s, 0.7, 2.0, 11.9, 1.15, "技术栈", "DeepSeek · LangGraph · akshare · MCP · Streamlit · plotly · BM25(jieba)");
  card(s, 0.7, 3.4, 5.8, 1.5, "DataAgent 数据检索", "搜索公司、拉财务/估值/行情、同业池（工具调用）");
  card(s, 6.8, 3.4, 5.8, 1.5, "FinancialAnalyst 财务分析", "营收利润趋势、盈利质量、偿债现金流（china-earnings-analysis）");
  card(s, 0.7, 5.1, 5.8, 1.5, "CompsAnalyst 同业对比", "行业地位、相对估值（china-comps-analysis）");
  card(s, 6.8, 5.1, 5.8, 1.5, "ReportWriter 报告撰写", "七段式研报（china-initiating-coverage）");
  pageNum(s, 10);
}

// 第11页 创新
{
  pres.addSection({ title: "创新性" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "创新性" });
  s.addText("创新性与独特视角", { placeholder: "title" });
  s.addText("4. Innovation & Unique Angle", { placeholder: "subtitle" });
  card(s, 0.6, 2.0, 3.9, 3.9, "① MCP 真调用", "通过 MCP 协议调用企业级 Skills 的数据工具，而非简单参考\n\n部署 63 个专业 Skills，分析时真实加载其方法论");
  card(s, 4.7, 2.0, 3.9, 3.9, "② RAG 知识库", "把 63 个专业方法论做成可检索知识库，按任务精准注入\n\nBM25 + jieba 分词，各专家各取所需");
  card(s, 8.8, 2.0, 3.9, 3.9, "③ 企业级数据质量", "勾稽校验（资产负债表平衡、现金流勾稽）\n\n异常自动检测（营收转负、ROE骤降）");
  pageNum(s, 11);
}

// 第12页 结果（大数字）
{
  pres.addSection({ title: "结果与改进" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "结果与改进" });
  s.addText("结果解读（案例：宁德时代）", { placeholder: "title" });
  s.addText("5. Results: Case CATL", { placeholder: "subtitle" });
  stat(s, 0.8, 2.2, 3.0, "3.25×", "营收五年增长");
  stat(s, 3.9, 2.2, 3.0, "6.7×", "营收是第二名倍数");
  stat(s, 7.0, 2.2, 3.0, "10×", "净利是其余总和");
  stat(s, 10.1, 2.2, 3.0, "24.91%", "ROE 五年高点");
  card(s, 0.8, 3.6, 11.7, 2.8, "关键结论",
    "财务：营收五年 3.25 倍，毛利率 V 型修复至 26.27%，ROE 24.91%\n\n同业：营收/净利润断层领先（第二名 6.7 倍、其余四家总和 10 倍）\n\n估值：PE(TTM) 10.86、PB 2.46、PEG<1 · 数据质量：资产负债表平衡（差异 0.000%）");
  pageNum(s, 12);
}

// 第13-14页 问题与建议
function issueSlide(num, cn, problems, improvements) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "结果与改进" });
  s.addText(cn, { placeholder: "title" });
  s.addText("5. Issues & Improvements", { placeholder: "subtitle" });
  card(s, 0.7, 2.0, 5.6, 4.4, "⚠️ 现存问题", problems, "B0483F");
  card(s, 7.0, 2.0, 5.6, 4.4, "✅ 改进方向", improvements, "1E7A3C");
  pageNum(s, num);
}
issueSlide(13, "问题与改进建议（1）", "同业池为手工 curated（9行业40家）\n\n估值维度少（仅 PE/PB）\n\n无一致预期对比",
  "接入动态行业分类，自动识别同业\n\n增加 PS/EV/EBITDA、52周高低、历史分位\n\n接入机构一致预期（需券商数据源）");
issueSlide(14, "问题与改进建议（2）", "财务数据为年度快照\n\nReAct 取数依赖模型稳定性\n\n无端到端评测体系",
  "增加数据时间戳 + 季度数据\n\n确定性取数兜底（已做）+ 错误自动重试\n\n建立测试案例集 + 输出质量评分");

// 第15页 风险
{
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "结果与改进" });
  s.addText("风险识别与应对", { placeholder: "title" });
  s.addText("5. Risk & Mitigation", { placeholder: "subtitle" });
  const risks = [
    ["幻", "模型幻觉 —— 数据全部实时查询 + 只读SQL校验 + 勾稽校验", "F87171"],
    ["时", "数据时效 —— 报告标注数据来源与口径说明（年度 vs 三季报）", "FBBF24"],
    ["安", "数据安全 —— 仅用公开数据、不含个人隐私、免责声明", "34D399"],
  ];
  risks.forEach((r, i) => {
    const y = 2.1 + i * 1.6;
    circle(s, 0.8, y, 0.75, 0.75, r[0], r[2], WHITE, 24);
    s.addText(r[1], { x: 1.8, y: y + 0.1, w: 10.5, h: 0.55, fontSize: 15, color: DARK, fontFace: FONT });
  });
  pageNum(s, 15);
}

// 第16页 界面
{
  pres.addSection({ title: "应用呈现" });
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "应用呈现" });
  s.addText("应用界面", { placeholder: "title" });
  s.addText("6. Application Interface", { placeholder: "subtitle" });
  s.addShape("roundRect", { x: 1.0, y: 2.0, w: 11.3, h: 4.5, rectRadius: 0.05, fill: { color: TINT }, line: { color: "B9C7E8", width: 1 } });
  s.addText("【此处贴 Streamlit 界面截图】", { x: 1.0, y: 3.9, w: 11.3, h: 0.7, fontSize: 20, color: GRAY, align: "center", fontFace: FONT });
  s.addText("估值卡片 + 异常警告 + 数据质量校验 + 七段式研报（流式）+ Tab分页", { x: 1.0, y: 2.15, w: 11.3, h: 0.5, fontSize: 13, color: NAVY, align: "center", fontFace: FONT });
  pageNum(s, 16);
}

// 第17-18页 测试
function testSlide(num, cn, cases) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "应用呈现" });
  s.addText(cn, { placeholder: "title" });
  s.addText("6. Test Cases & Output", { placeholder: "subtitle" });
  cases.forEach((c, i) => {
    const y = 2.0 + i * 1.7;
    card(s, 0.7, y, 11.9, 1.5, c[0], c[1]);
  });
  pageNum(s, num);
}
testSlide(17, "提示词示例与结果（1）", [
  ["测试1：'宁德时代'", "七段式研报，营收 CAGR、V 型毛利率、同业断层领先均准确"],
  ["测试2：'贵州茅台'", "正确识别白酒龙头，抓出 2025 年营收/净利首次负增长"],
  ["测试3：'孚能科技'", "异常检测标出营收 -21.95%、净利 -124.71%，提示亏损风险"],
]);
testSlide(18, "提示词示例与结果（2）", [
  ["DataAgent 工具调用轨迹", "search_stock → get_financials(MCP) → get_valuation → get_price_history(MCP) → get_peers"],
  ["Supervisor 调度轨迹", "financial_analyst → comps_analyst → finish"],
  ["多轮追问示例", "问'为什么2022年毛利率降到20.25%？' → 碳酸锂涨价挤压中游电池环节成本"],
]);

// 第19页 总结
{
  pres.addSection({ title: "总结" });
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "总结" });
  s.addText("总结", { placeholder: "title" });
  s.addText("从实际问题出发，用多智能体 + RAG + 工具调用，把企业级研究方法做成可用产品\n\nDemo 链接 / 二维码【此处贴】\n\n免责声明：本作品仅供学习研究参考，不构成投资建议\n组员分工标注 + 致谢", { placeholder: "subtitle" });
  pageNum(s, 19, true);
}

// ================= 写入 + 应用主题（skill：先 writeFile 再 applyTheme） =================
(async () => {
  await pres.writeFile({ fileName: "金融-浙江工业大学-队长姓名-A股上市公司智能研究助手.pptx" });
  await applyTheme("金融-浙江工业大学-队长姓名-A股上市公司智能研究助手.pptx", THEME);
  console.log("DONE: structured deck written + theme applied");
})().catch((e) => { console.error("ERR", e.message); process.exit(1); });
