# -*- coding: utf-8 -*-
"""
数据层：akshare 拉取新能源公司财务指标 -> SQLite
用法：python data/build_db.py
输出：data/finance.db（表 financials）
"""
import os
import sqlite3
import akshare as ak
import pandas as pd

# 演示公司（股票代码, 名称, 行业）
COMPANIES = [
    # 动力电池
    ("300750", "宁德时代", "动力电池"),
    ("300014", "亿纬锂能", "动力电池"),
    ("002074", "国轩高科", "动力电池"),
    ("300207", "欣旺达",   "动力电池"),
    # 新能源汽车
    ("002594", "比亚迪",   "新能源汽车"),
    ("601127", "赛力斯",   "新能源汽车"),
    # 白酒
    ("600519", "贵州茅台", "白酒"),
    ("000858", "五粮液",   "白酒"),
    ("600809", "山西汾酒", "白酒"),
    ("000568", "泸州老窖", "白酒"),
    ("002304", "洋河股份", "白酒"),
    # 家电
    ("000333", "美的集团", "家电"),
    ("000651", "格力电器", "家电"),
    ("600690", "海尔智家", "家电"),
]

# 需要的指标：中文名(akshare) -> 库字段名
INDICATORS = {
    "营业总收入":              "revenue",              # 营业收入（亿元）
    "归母净利润":              "net_profit",           # 归母净利润（亿元）
    "毛利率":                  "gross_margin",         # 毛利率（%）
    "销售净利率":              "net_margin",           # 销售净利率（%）
    "净资产收益率(ROE)":       "roe",                  # ROE（%）
    "资产负债率":              "debt_ratio",           # 资产负债率（%）
    "经营现金流量净额":        "operating_cash_flow",  # 经营现金流（亿元）
    "营业总收入增长率":        "revenue_growth",       # 营收同比增长（%）
    "归属母公司净利润增长率":  "profit_growth",        # 净利润同比增长（%）
}

# 报告期：(年份, 报告期后缀)。2026 年尚未披露年报，取前三季度(0930)累计数据
PERIODS = [(2021, "1231"), (2022, "1231"), (2023, "1231"),
           (2024, "1231"), (2025, "1231"), (2026, "0930")]
MONEY_FIELDS = {"revenue", "net_profit", "operating_cash_flow"}  # 需换算成亿元


def fetch_company(code, name, industry):
    """拉取一家公司的年度财务指标，返回 list[dict]"""
    df = ak.stock_financial_abstract(symbol=code)
    indicator_col = df.columns[1]  # '指标' 列

    # 去重指标名（同名词保留第一次出现），并转置成「指标为行、报告期为列」
    df = df.drop_duplicates(subset=[indicator_col]).set_index(indicator_col)

    # 只保留需要的报告期列（2026 年为前三季度 0930，其余为年度 1231）
    period_map = {f"{y}{s}": y for y, s in PERIODS}

    rows = []
    for col in df.columns:
        col_str = str(col)
        if col_str not in period_map:
            continue
        year = period_map[col_str]
        row = {"company": name, "code": code, "industry": industry, "year": year}
        for cn, en in INDICATORS.items():
            if cn in df.index:
                val = df.loc[cn, col]
            else:
                val = None
            row[en] = val
        rows.append(row)
    return rows


def to_yi(v):
    """把元换算成亿元，保留 2 位小数；空值返回 None"""
    if v is None or pd.isna(v):
        return None
    return round(float(v) / 1e8, 2)


def build():
    base = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(base, "finance.db")

    all_rows = []
    for code, name, industry in COMPANIES:
        print(f"[拉取] {name} ({code}) ...")
        rows = fetch_company(code, name, industry)
        all_rows.extend(rows)
        print(f"        得到 {len(rows)} 年数据")

    df = pd.DataFrame(all_rows)
    # 金额字段换算成亿元
    for f in MONEY_FIELDS:
        df[f] = df[f].apply(to_yi)
    # 比率字段保留两位小数
    for f in INDICATORS.values():
        if f not in MONEY_FIELDS:
            df[f] = df[f].apply(lambda v: None if pd.isna(v) else round(float(v), 2))

    conn = sqlite3.connect(db_path)
    df.to_sql("financials", conn, if_exists="replace", index=False)
    conn.close()

    print(f"\n[完成] 写入 {len(df)} 行到 {db_path}")
    print(df.to_string(index=False))
    return df


if __name__ == "__main__":
    build()
