# -*- coding: utf-8 -*-
"""
数据工具层 —— 现场搜索 + 拉取财务/估值/行情。
接口设计参考 claude-for-financial-services-cn 的 akshare-mcp，
数据源：同花顺(财务) / 百度(估值) / 新浪(行情) / 全A股列表(搜索)。
"""
import json
import os
import pickle
import time

import akshare as ak
import pandas as pd

_PEERS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "knowledge", "industry_peers.json")

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE_DIR = os.path.join(_BASE_DIR, "data", "cache")


def _normalize_name(s):
    """归一化股票名：去所有空格 + 全角转半角。
    新浪数据里部分名字带空格/全角（如'五 粮 液''万 科Ａ'），归一化后才能被'五粮液''万科A'搜到。"""
    if s is None:
        return ""
    out = []
    for ch in str(s):
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:      # 全角字母/数字/符号 → 半角
            out.append(chr(code - 0xFEE0))
        elif ch in " \t\n\r　":        # 半角/全角空格 → 去掉
            continue
        else:
            out.append(ch)
    return "".join(out)


def _cache_get(key: str, ttl_seconds: int):
    """读缓存；命中且未过期返回数据，否则 None。"""
    path = os.path.join(_CACHE_DIR, key + ".pkl")
    if os.path.exists(path):
        if time.time() - os.path.getmtime(path) < ttl_seconds:
            try:
                with open(path, "rb") as f:
                    return pickle.load(f)
            except Exception:
                pass
    return None


def _cache_set(key: str, value):
    """写缓存。"""
    try:
        os.makedirs(_CACHE_DIR, exist_ok=True)
        with open(os.path.join(_CACHE_DIR, key + ".pkl"), "wb") as f:
            pickle.dump(value, f)
    except Exception:
        pass


def _retry(fn, *args, times=3, sleep_s=2, **kwargs):
    """网络请求重试：失败自动重试，最终仍失败则抛出。"""
    last = None
    for i in range(times):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            last = e
            if i < times - 1:
                time.sleep(sleep_s)
    raise last

# 财务字段映射：同花顺列名 -> 规范字段名
FIN_FIELDS = {
    "报告期": "year",
    "营业总收入": "revenue",           # 亿元
    "净利润": "net_profit",           # 亿元
    "扣非净利润": "net_profit_deducted",  # 亿元
    "销售毛利率": "gross_margin",      # %
    "销售净利率": "net_margin",        # %
    "净资产收益率": "roe",             # %
    "资产负债率": "debt_ratio",        # %
    "营业总收入同比增长率": "revenue_growth",  # %
    "净利润同比增长率": "profit_growth",       # %
    "基本每股收益": "eps",
    "每股经营现金流": "ocf_per_share",
    "流动比率": "current_ratio",
    "速动比率": "quick_ratio",
    "存货周转率": "inventory_turnover",
}


def _parse_cn_number(s):
    """解析带中文单位的数字：'8.67亿' / '5442.58万' / '25.73%' / '1609.94%'。"""
    if s is None or s is False or pd.isna(s):
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    if s in ("", "False", "None", "--", "nan"):
        return None
    try:
        if s.endswith("%"):
            return float(s[:-1])
        if s.endswith("亿"):
            return float(s[:-1])
        if s.endswith("万"):
            return float(s[:-1]) / 10000.0  # 万 -> 亿
        return float(s)
    except ValueError:
        return None


def _get_spot_df():
    """全 A 股实时行情（兼容新旧 akshare：新版 stock_zh_a_spot_sina / 旧版 stock_zh_a_spot）。"""
    fn = getattr(ak, "stock_zh_a_spot_sina", None) or getattr(ak, "stock_zh_a_spot", None)
    if fn is None:
        raise AttributeError("akshare 缺少 A 股行情接口")
    return fn()


_STOCK_LIST_PATH = os.path.join(_BASE_DIR, "data", "stock_list.pkl")
_STOCK_LIST_JSON = os.path.join(_BASE_DIR, "data", "stock_list.json")


def _get_stock_list():
    """全 A 股名称-代码列表：本地缓存 -> 现场拉取（新浪/原接口，带诊断）-> 内置快照兜底 -> 行业池。"""
    # 1. 本地缓存
    if os.path.exists(_STOCK_LIST_PATH):
        try:
            with open(_STOCK_LIST_PATH, "rb") as f:
                df = pickle.load(f)
            if df is not None and not df.empty:
                return df
        except Exception:
            pass

    # 2. 现场拉取（实时搜索），失败打印诊断到日志
    sources = [
        ("新浪", lambda: _get_spot_df()[["代码", "名称"]]),
        ("原接口", lambda: ak.stock_info_a_code_name()),
    ]
    for _src_name, fn in sources:
        try:
            raw = fn()
            if raw is None or raw.empty:
                print("[诊断] 股票列表源 %s 返回空" % _src_name, flush=True)
                continue
            col_map = {}
            for c in raw.columns:
                if c in ("代码", "code"):
                    col_map[c] = "code"
                elif c in ("名称", "name"):
                    col_map[c] = "name"
            df = raw.rename(columns=col_map)[["code", "name"]]
            df["code"] = df["code"].astype(str).str.replace(r'^(sh|sz|bj)', '', regex=True)
            df["name"] = df["name"].astype(str).map(_normalize_name)
            try:
                with open(_STOCK_LIST_PATH, "wb") as f:
                    pickle.dump(df, f)
            except Exception:
                pass
            return df
        except Exception as e:
            print("[诊断] 股票列表源 %s 失败: %s" % (_src_name, e), flush=True)
            continue

    # 3. 内置快照兜底（提交的 JSON，保证云端现场拉取失败时仍有完整列表）
    if os.path.exists(_STOCK_LIST_JSON):
        try:
            df = pd.DataFrame(json.load(open(_STOCK_LIST_JSON, encoding="utf-8")))
            if not df.empty:
                return df
        except Exception as e:
            print("[诊断] 读取股票列表快照失败: %s" % e, flush=True)

    # 4. 行业池兜底
    rows = []
    for companies in load_industry_peers().values():
        for c in companies:
            rows.append({"code": c["code"], "name": c["name"]})
    return pd.DataFrame(rows)


def search_stock(keyword: str):
    """按代码或名称搜索 A 股，返回 [{code, name}]。"""
    df = _get_stock_list()
    kw = _normalize_name(str(keyword))
    mask = (df["code"].astype(str).str.contains(kw, case=False, na=False)
            | df["name"].str.contains(kw, case=False, na=False))
    return df[mask].head(10).to_dict("records")


# 新版接口英文指标名 -> 中文列名（对齐 FIN_FIELDS）
_NEW_METRIC_TO_CN = {
    "operating_income_total": "营业总收入",
    "parent_holder_net_profit": "净利润",
    "index_deduct_holder_net_profit": "扣非净利润",
    "sale_gross_margin": "销售毛利率",
    "sale_net_interest_ratio": "销售净利率",
    "index_weighted_avg_roe": "净资产收益率",
    "assets_debt_ratio": "资产负债率",
    "calculate_operating_income_total_yoy_growth_ratio": "营业总收入同比增长率",
    "calculate_parent_holder_net_profit_yoy_growth_ratio": "净利润同比增长率",
    "basic_eps": "基本每股收益",
    "index_per_operating_cash_flow_net": "每股经营现金流",
    "current_ratio": "流动比率",
    "quick_ratio": "速动比率",
    "inventory_turnover_ratio": "存货周转率",
}
# 新版接口中单位为「元」、需除以 1e8 转「亿」的列
_YI_COLS = {"营业总收入", "净利润", "扣非净利润"}


def _fetch_ths_financials(code: str):
    """拉同花顺财务指标，兼容新旧 akshare 接口，统一返回宽表（中文列名 + 报告期整数年份）。
    akshare>=1.20.41 用长表接口 stock_financial_key_indicator_ths（英文指标名 + 元单位），
    需 pivot 转宽表、英文名转中文、元转亿。"""
    new_fn = getattr(ak, "stock_financial_key_indicator_ths", None)
    if new_fn is not None:
        try:
            df = new_fn(symbol=code, indicator="按年度")
            if df is not None and not df.empty and {"report_date", "metric_name", "value"}.issubset(df.columns):
                wide = df.pivot_table(index="report_date", columns="metric_name",
                                      values="value", aggfunc="first").reset_index()
                wide = wide.rename(columns=_NEW_METRIC_TO_CN)
                for cn in _YI_COLS:  # 元 -> 亿
                    if cn in wide.columns:
                        wide[cn] = pd.to_numeric(wide[cn], errors="coerce") / 1e8
                wide["报告期"] = pd.to_datetime(wide["report_date"], errors="coerce").dt.year
                return wide.drop(columns=["report_date"])
        except Exception:
            pass
    # 旧接口 akshare<1.20.41
    return ak.stock_financial_abstract_ths(symbol=code, indicator="按年度")


# 新接口可能改名的指标 → 关键词兜底匹配
_ALT_FIN_NAMES = {
    "revenue": ["营业总收入", "营业收入"],
    "net_profit": ["净利润"],
    "gross_margin": ["销售毛利率", "毛利率"],
    "net_margin": ["销售净利率", "净利率"],
    "roe": ["净资产收益率"],
    "debt_ratio": ["资产负债率"],
    "revenue_growth": ["营业总收入同比增长率", "营业收入同比增长率"],
    "profit_growth": ["净利润同比增长率"],
}


def get_financials(code: str):
    """拉取近 5 年年度财务指标（同花顺），带缓存（6 小时）。"""
    key = "fin_" + str(code)
    cached = _cache_get(key, ttl_seconds=6 * 3600)
    if cached is not None:
        return cached
    df = _retry(_fetch_ths_financials, code)
    out = pd.DataFrame()
    for cn, en in FIN_FIELDS.items():
        if cn in df.columns:
            out[en] = df[cn].map(_parse_cn_number)
    for en, names in _ALT_FIN_NAMES.items():  # 指标名变化时兜底
        if en not in out.columns:
            col = next((n for n in names if n in df.columns), None)
            if col:
                out[en] = df[col].map(_parse_cn_number)
    out = out.dropna(subset=["year"])
    out = out.sort_values("year").tail(5)  # 近 5 年
    out = out.reset_index(drop=True)
    if "revenue" not in out.columns or "net_profit" not in out.columns:
        print("[诊断] 财务指标映射失败，实际原始列名:", list(df.columns), flush=True)
    _cache_set(key, out)
    return out


def _baidu_val(code: str, indicator: str):
    """百度估值源，返回最新值。带重试，最终失败返回 None。"""
    for _ in range(3):
        try:
            df = ak.stock_zh_valuation_baidu(symbol=code, indicator=indicator)
            if df is not None and not df.empty:
                return float(df.iloc[-1]["value"])
            return None
        except Exception:
            time.sleep(2)
    return None


def get_valuation(code: str):
    """最新估值：总市值(亿元)、市盈率TTM、市净率。带缓存（1 小时）。"""
    key = "val_" + str(code)
    cached = _cache_get(key, ttl_seconds=3600)
    if cached is not None:
        return cached
    mc = _baidu_val(code, "总市值")            # 百度返回值已是亿元
    pe = _baidu_val(code, "市盈率(TTM)")
    pb = _baidu_val(code, "市净率")
    result = {
        "market_cap": round(mc, 2) if mc else None,
        "pe_ttm": round(pe, 2) if pe else None,
        "pb": round(pb, 2) if pb else None,
    }
    _cache_set(key, result)
    return result


def get_price_history(code: str, days: int = 250):
    """近一年日线行情（前复权）。行情为可选功能，失败快速返回 None，不阻塞主流程。带缓存（1小时）。"""
    key = "hist_" + str(code)
    cached = _cache_get(key, ttl_seconds=3600)
    if cached is not None:
        return cached
    end = pd.Timestamp.today().strftime("%Y%m%d")
    start = (pd.Timestamp.today() - pd.Timedelta(days=int(days * 1.6))).strftime("%Y%m%d")
    for _ in range(2):
        try:
            df = ak.stock_zh_a_hist(symbol=code, period="daily", start_date=start, end_date=end, adjust="qfq")
            _cache_set(key, df)
            return df
        except Exception:
            time.sleep(2)
    return None


def get_company_name(code: str):
    """代码 -> 公司名。"""
    df = _get_stock_list()
    m = df[df["code"].astype(str) == str(code)]
    return m.iloc[0]["name"] if not m.empty else None


def get_hot_stocks(n: int = 8):
    """热门公司：按当日成交额排序的前 n 家（新浪），返回 [{code, name, pct}]。"""
    try:
        df = _get_spot_df()
        df = df.copy()
        df["代码"] = df["代码"].astype(str).str.replace(r'^(sh|sz|bj)', '', regex=True)
        df["成交额"] = pd.to_numeric(df["成交额"], errors="coerce")
        df["涨跌幅"] = pd.to_numeric(df["涨跌幅"], errors="coerce")
        top = df.nlargest(n, "成交额")
        return [{"code": r["代码"], "name": _normalize_name(r["名称"]), "pct": r["涨跌幅"]}
                for _, r in top.iterrows()]
    except Exception:
        return []


def check_cross_validation(code: str):
    """勾稽校验：资产负债表平衡 + 现金流量表勾稽。返回 [{check, status, detail}]。"""
    results = []
    sina = ("sh" if str(code).startswith("6") else "sz") + str(code)
    try:
        bs = ak.stock_financial_report_sina(stock=sina, symbol="资产负债表")
        cf = ak.stock_financial_report_sina(stock=sina, symbol="现金流量表")
        if bs is None or bs.empty or cf is None or cf.empty:
            return results
        latest_bs = bs.iloc[0]
        latest_cf = cf.iloc[0]

        ta = latest_bs.get("资产总计")
        tl = latest_bs.get("负债合计")
        eq = latest_bs.get("所有者权益(或股东权益)合计")
        if ta and tl and eq:
            diff = abs(ta - (tl + eq)) / abs(ta)
            results.append({
                "check": "资产负债表平衡",
                "status": "通过" if diff < 0.01 else "异常",
                "detail": "资产总计 %.1f 亿 = 负债 %.1f 亿 + 权益 %.1f 亿（差异 %.3f%%）"
                          % (ta / 1e8, tl / 1e8, eq / 1e8, diff * 100),
            })

        cash_cf = latest_cf.get("期末现金及现金等价物余额")
        cash_bs = latest_bs.get("货币资金")
        if cash_cf and cash_bs:
            diff = abs(cash_cf - cash_bs) / abs(cash_bs)
            results.append({
                "check": "现金流量表-资产负债表勾稽",
                "status": "基本一致" if diff < 0.15 else "需关注",
                "detail": "期末现金 %.1f 亿 vs 货币资金 %.1f 亿（差异 %.2f%%，货币资金口径含受限资金，存在差异属正常）"
                          % (cash_cf / 1e8, cash_bs / 1e8, diff * 100),
            })
    except Exception as e:
        results.append({"check": "勾稽校验", "status": "跳过", "detail": str(e)[:120]})
    return results


def detect_anomalies(fin: pd.DataFrame):
    """检测财务数据异常，返回异常描述列表（供分析专家重点解读）。"""
    anomalies = []
    if fin is None or len(fin) < 2:
        return anomalies
    last, prev = fin.iloc[-1], fin.iloc[-2]

    def v(row, col):
        if col not in row.index:   # 银行等金融股可能没有毛利率等字段
            return None
        x = row[col]
        return None if pd.isna(x) else float(x)

    rg = v(last, "revenue_growth")
    pg = v(last, "profit_growth")
    roe_l, roe_p = v(last, "roe"), v(prev, "roe")
    gm_l, gm_p = v(last, "gross_margin"), v(prev, "gross_margin")
    dr_l, dr_p = v(last, "debt_ratio"), v(prev, "debt_ratio")

    if rg is not None and rg < 0:
        anomalies.append("营收增速转负：%d 年营收同比 %.2f%%" % (int(last["year"]), rg))
    if pg is not None and pg < 0:
        anomalies.append("净利润增速转负：%d 年净利同比 %.2f%%" % (int(last["year"]), pg))
    if roe_l is not None and roe_p is not None and (roe_p - roe_l) > 5:
        anomalies.append("ROE 大幅下降：%.2f%% -> %.2f%%" % (roe_p, roe_l))
    if gm_l is not None and gm_p is not None and (gm_p - gm_l) > 3:
        anomalies.append("毛利率下降超 3 个百分点：%.2f%% -> %.2f%%" % (gm_p, gm_l))
    if dr_l is not None and dr_p is not None and (dr_l - dr_p) > 5:
        anomalies.append("资产负债率上升超 5 个百分点：%.2f%% -> %.2f%%" % (dr_p, dr_l))
    if "inventory_turnover" in fin.columns:
        it_l, it_p = v(last, "inventory_turnover"), v(prev, "inventory_turnover")
        if it_l is not None and it_p is not None and it_l < it_p:
            anomalies.append("存货周转率下降：%.2f -> %.2f" % (it_p, it_l))
    return anomalies


def load_industry_peers():
    """加载同业公司池（行业 -> 代表公司）。"""
    with open(_PEERS_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_peers(code: str):
    """返回 (行业名, 同行业其他公司列表[{code,name}])；不在池中返回 (None, [])。"""
    peers = load_industry_peers()
    for industry, companies in peers.items():
        if any(c["code"] == str(code) for c in companies):
            others = [c for c in companies if c["code"] != str(code)]
            return industry, others
    return None, []
