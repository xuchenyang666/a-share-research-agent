# -*- coding: utf-8 -*-
"""
语义层（Semantic Layer）—— ChatBI 准确率的核心。

作用：把"业务语言"翻译成大模型能写出正确 SQL 的依据。
包含三部分：
  ① 表结构说明（字段名 + 含义 + 单位）
  ② 指标字典（业务说法 -> 字段名）
  ③ few-shot 示例（问题 -> 正确 SQL）

理论依据：直接让模型"猜" SQL 准确率很低；把字段语义、指标口径、
常见问法显性化之后，准确率才上得去（对应业界"分析方法显性化是
成败分水岭"的结论）。
"""

# ---------------------------------------------------------------
# ① 表结构说明（喂给大模型，让它理解数据库长什么样）
# ---------------------------------------------------------------
SCHEMA_DESCRIPTION = """
数据库是 SQLite，只有一张表 financials（上市公司财务指标）。

表结构（列名 -> 含义 -> 单位）：
- company            公司名称（文本，如"宁德时代"）
- code               股票代码（文本，如"300750"）
- industry           行业（文本，如"动力电池"）
- year               年份（整数，如 2024）
- revenue            营业收入（亿元）
- net_profit         归母净利润（亿元）
- gross_margin       毛利率（%）
- net_margin         销售净利率（%）
- roe                净资产收益率 ROE（%）
- debt_ratio         资产负债率（%）
- operating_cash_flow 经营现金流量净额（亿元）
- revenue_growth     营业收入同比增长率（%）
- profit_growth      归母净利润同比增长率（%）

注意：
- 数据范围为 2021-2025 年，共 4 家公司：宁德时代、比亚迪、亿纬锂能、国轩高科。
- 比率类字段（毛利率/净利率/ROE/资产负债率/增速）已经带 % 号的值，例如 26.27 表示 26.27%。
- 金额类字段（营收/净利润/现金流）单位是亿元。
- 只允许生成 SELECT 查询语句，禁止 INSERT/UPDATE/DELETE/DROP 等。
"""

# ---------------------------------------------------------------
# ② 指标字典（用户口语说法 -> 数据库字段）
# ---------------------------------------------------------------
ALIAS_DICT = {
    "营收": "revenue",
    "营业收入": "revenue",
    "收入": "revenue",
    "净利润": "net_profit",
    "归母净利润": "net_profit",
    "利润": "net_profit",
    "毛利率": "gross_margin",
    "净利率": "net_margin",
    "销售净利率": "net_margin",
    "ROE": "roe",
    "净资产收益率": "roe",
    "资产负债率": "debt_ratio",
    "负债率": "debt_ratio",
    "经营现金流": "operating_cash_flow",
    "现金流": "operating_cash_flow",
    "营收增速": "revenue_growth",
    "营收增长率": "revenue_growth",
    "净利润增速": "profit_growth",
    "净利润增长率": "profit_growth",
}

# ---------------------------------------------------------------
# ③ few-shot 示例（问题 -> 正确 SQL）
# 覆盖：单点查询、趋势、对比、排序、聚合、条件过滤 六类问法
# ---------------------------------------------------------------
FEW_SHOT_EXAMPLES = [
    {
        "q": "宁德时代2024年的营业收入是多少？",
        "sql": "SELECT revenue FROM financials WHERE company='宁德时代' AND year=2024;",
    },
    {
        "q": "比亚迪近三年营业收入变化趋势如何？",
        "sql": "SELECT year, revenue FROM financials WHERE company='比亚迪' AND year>=2022 ORDER BY year;",
    },
    {
        "q": "2024年各公司的毛利率分别是多少？",
        "sql": "SELECT company, gross_margin FROM financials WHERE year=2024 ORDER BY gross_margin DESC;",
    },
    {
        "q": "哪家公司2024年的ROE最高？",
        "sql": "SELECT company, roe FROM financials WHERE year=2024 ORDER BY roe DESC LIMIT 1;",
    },
    {
        "q": "各公司近5年平均毛利率怎么排？",
        "sql": "SELECT company, ROUND(AVG(gross_margin),2) AS avg_margin FROM financials GROUP BY company ORDER BY avg_margin DESC;",
    },
    {
        "q": "2024年营收超过1000亿元的公司有哪些？",
        "sql": "SELECT company, revenue FROM financials WHERE year=2024 AND revenue>1000 ORDER BY revenue DESC;",
    },
    {
        "q": "宁德时代和比亚迪2024年的净利润对比",
        "sql": "SELECT company, net_profit FROM financials WHERE year=2024 AND company IN ('宁德时代','比亚迪');",
    },
    {
        "q": "2024年资产负债率最高的公司是哪家？",
        "sql": "SELECT company, debt_ratio FROM financials WHERE year=2024 ORDER BY debt_ratio DESC LIMIT 1;",
    },
]


def build_sql_prompt(question: str) -> str:
    """组装 Text-to-SQL 的提示词：表结构 + 示例 + 用户问题"""
    examples = ""
    for i, ex in enumerate(FEW_SHOT_EXAMPLES, 1):
        examples += f"示例{i}：\n问：{ex['q']}\nSQL：{ex['sql']}\n\n"

    prompt = f"""你是 SQL 专家。根据下面的数据库表结构，把用户问题翻译成一条 SQLite SQL 查询语句。

{SCHEMA_DESCRIPTION}

下面是一些问答示例，请参照它们的写法：

{examples}用户问题：{question}

要求：
1. 只输出一条 SELECT SQL 语句，不要任何解释、注释或多余文字。
2. 如果问题中提到的指标或条件不明确，按最合理的理解生成。
3. 只允许 SELECT，禁止其它 SQL 类型。
"""
    return prompt
