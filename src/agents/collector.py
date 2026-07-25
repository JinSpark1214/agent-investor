"""Node 1: 数据采集 — 多指数行情 + PE/PB估值 + 美股对比"""

import logging

import akshare as ak

from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 指数配置 ───
# A股4大指数 → akshare symbol（新浪接口）
A_SHARE_INDICES = {
    "上证指数": "sh000001",
    "深证成指": "sz399001",
    "创业板指": "sz399006",
    "科创50": "sh000688",
}

# 美股2大指数 → akshare 新浪接口 symbol
US_INDICES = {
    "纳斯达克": ".IXIC",
    "标普500": ".INX",
}

# PE/PB 估值目标 → legulegu 支持的 symbol 映射
# stock_index_pe_lg / stock_index_pb_lg 只支持特定指数列表
# 上证指数→上证50, 深证成指→深证100, 创业板指→创业板50, 科创50→中证1000（最近似）
VALUATION_MAPPING = {
    "上证指数": "上证50",
    "深证成指": "深证100",
    "创业板指": "创业板50",
    "科创50": "中证1000",
}


# ─── 单个指数抓取 ───

def _fetch_a_index(name: str, code: str) -> dict:
    """拉单个A股指数：最新行情 + 近5日走势"""
    try:
        df = ak.stock_zh_index_daily(symbol=code)
        latest = df.tail(1).to_dict("records")[0]

        # 近5日：日期 + 收盘价（画图用）
        history = [
            {"date": str(row["date"]), "close": float(row["close"])}
            for _, row in df.tail(5).iterrows()
        ]

        # 涨跌幅：当日收盘 vs 前一日收盘
        prev_close = history[-2]["close"] if len(history) >= 2 else latest.get("close", 0)
        close = float(latest.get("close", 0))
        change_pct = round((close / prev_close - 1) * 100, 2) if prev_close and prev_close != 0 else None

        return {
            "code": code,
            "date": str(latest.get("date", "")),
            "open": latest.get("open"),
            "high": latest.get("high"),
            "low": latest.get("low"),
            "close": close,
            "volume": latest.get("volume"),
            "change_pct": change_pct,
            "history": history,
        }

    except Exception as e:
        logger.warning(f"[collect] {name}({code}) 拉取失败: {e}")
        return {"code": code, "error": str(e)}


# ─── PE/PB 估值 ───

def _fetch_pe_pb() -> dict:
    """拉 A股4大指数的 PE / PB 估值（来自乐股乐估数据源）"""
    result: dict = {}

    for label, symbol in VALUATION_MAPPING.items():
        # PE
        try:
            df_pe = ak.stock_index_pe_lg(symbol=symbol)
            latest_pe = df_pe.tail(1).to_dict("records")[0] if len(df_pe) > 0 else {}
            result[f"{label}_PE"] = latest_pe
        except Exception as e:
            logger.warning(f"[collect] {label}(→{symbol}) PE 失败: {e}")
            result[f"{label}_PE"] = {"error": str(e)}

        # PB
        try:
            df_pb = ak.stock_index_pb_lg(symbol=symbol)
            latest_pb = df_pb.tail(1).to_dict("records")[0] if len(df_pb) > 0 else {}
            result[f"{label}_PB"] = latest_pb
        except Exception as e:
            logger.warning(f"[collect] {label}(→{symbol}) PB 失败: {e}")
            result[f"{label}_PB"] = {"error": str(e)}

    return result


# ─── 美股指数 ───

def _fetch_us_index(name: str, code: str) -> dict:
    """
    拉单个美股指数：最新收盘 + 涨跌幅 + 近5日走势。

    优先走新浪接口（index_us_stock_sina），被墙时回退东方财富。
    新浪返回列名：日期、收盘价 等。
    """
    try:
        df = ak.index_us_stock_sina(symbol=code)

        # 提取近5日：日期 + 收盘价
        history = [
            {
                "date": str(row.get("日期", row.get("date", ""))),
                "close": float(row.get("收盘价", row.get("close", 0))),
            }
            for _, row in df.tail(5).iterrows()
        ]

        latest_row = df.tail(1).to_dict("records")[0] if len(df) > 0 else {}
        close = float(latest_row.get("收盘价", latest_row.get("close", 0)))

        # 涨跌幅 = 当日收盘 / 前一日收盘 - 1
        prev_close = history[-2]["close"] if len(history) >= 2 else close
        change_pct = round((close / prev_close - 1) * 100, 2) if prev_close and prev_close != 0 else None

        return {
            "name": name,
            "code": code,
            "date": str(latest_row.get("日期", latest_row.get("date", ""))),
            "close": close,
            "change_pct": change_pct,
            "history": history,
        }

    except Exception as e:
        logger.warning(f"[collect] 美股 {name}({code}) 新浪接口失败: {e}，尝试东方财富...")
        return _fetch_us_index_fallback(name)


def _fetch_us_index_fallback(name: str) -> dict:
    """东方财富回退接口（当新浪不通时用）"""
    try:
        df = ak.index_global_hist_em(symbol=name)

        history = [
            {
                "date": str(row["日期"]),
                "close": float(row["收盘"]),
            }
            for _, row in df.tail(5).iterrows()
        ]

        latest_row = df.tail(1).to_dict("records")[0] if len(df) > 0 else {}
        close = float(latest_row.get("收盘", 0))

        prev_close = history[-2]["close"] if len(history) >= 2 else close
        change_pct = round((close / prev_close - 1) * 100, 2) if prev_close and prev_close != 0 else None

        return {
            "name": name,
            "code": "",
            "date": str(latest_row.get("日期", "")),
            "close": close,
            "change_pct": change_pct,
            "history": history,
        }

    except Exception as e:
        logger.warning(f"[collect] 美股 {name} 东方财富也失败: {e}")
        return {"name": name, "error": str(e)}


# ─── 采集主节点 ───

def collect_node(state: AgentState) -> dict:
    """
    Node 1：多市场全景数据采集。

    采集内容：
      1. A股4大指数 — 行情 + 近5日走势
      2. PE/PB 估值 — 各指数市盈率/市净率
      3. 美股2大指数 — 收盘 + 涨跌幅 + 近5日走势

    返回:
        {"raw_data": {
            "date": "2026-07-25",
            "a_shares": {"上证指数": {...}, "深证成指": {...}, ...},
            "us_indices": {"纳斯达克": {...}, "标普500": {...}},
            "valuation": {"上证指数_PE": {...}, "上证指数_PB": {...}, ...}
        }}
    """
    logger.info("[collect] ===== 多市场数据采集开始 =====")

    # 1. A股4大指数
    a_shares: dict = {}
    for name, code in A_SHARE_INDICES.items():
        logger.info(f"[collect] 拉取 {name} ({code}) ...")
        a_shares[name] = _fetch_a_index(name, code)

    # 2. PE/PB 估值
    logger.info("[collect] 拉取 PE/PB 估值 ...")
    valuation = _fetch_pe_pb()

    # 3. 美股2大指数
    us_indices: dict = {}
    for name, code in US_INDICES.items():
        logger.info(f"[collect] 拉取美股 {name} ({code}) ...")
        us_indices[name] = _fetch_us_index(name, code)

    # 取第一个成功的A股日期作为整体日期
    date = ""
    for name, data in a_shares.items():
        if "error" not in data:
            date = data.get("date", "")
            break

    raw_data = {
        "date": date,
        "a_shares": a_shares,
        "us_indices": us_indices,
        "valuation": valuation,
    }

    a_ok = sum(1 for d in a_shares.values() if "error" not in d)
    us_ok = sum(1 for d in us_indices.values() if "error" not in d)
    pe_ok = sum(1 for k, v in valuation.items() if "PE" in k and "error" not in v)
    pb_ok = sum(1 for k, v in valuation.items() if "PB" in k and "error" not in v)

    logger.info(
        f"[collect] 完成 | A股 {a_ok}/4 | 美股 {us_ok}/2 | PE {pe_ok}/4 | PB {pb_ok}/4"
    )

    return {"raw_data": raw_data}
