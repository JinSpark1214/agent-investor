"""Node 1: 数据采集 — akshare 实时拉取上证指数行情 + 近5日历史数据"""

import logging

import akshare as ak

from .models import AgentState

logger = logging.getLogger(__name__)


def collect_node(state: AgentState) -> dict:
    """
    Node 1：采集市场数据。

    工作流程：
    1. 通过 akshare 拉取上证指数（sh000001）的日线数据
    2. 取最后一行 = 最新交易日行情（开/高/低/收/量）
    3. 取最后 5 行 = 近 5 日历史（给图表用）
    4. 打包成 raw_data 字典，写入 AgentState

    返回：
        {"raw_data": {"date", "open", "high", "low", "close", "volume", "history": [...]}}
    """
    logger.info("[collect] 开始采集市场数据...")

    try:
        # akshare 内置接口：上证指数日线数据
        df_index = ak.stock_zh_index_daily(symbol="sh000001")

        # df.tail(1) → 最后一行（最新交易日）
        # .to_dict("records") → 把 DataFrame 行转成 dict 列表
        # [0] → 取第一项（只有一行）
        latest = df_index.tail(1).to_dict("records")[0]

        # 近 5 日历史数据：只保留 date 和 close（图表只需要这两列）
        history = [
            {
                "date": str(row["date"]),  # 日期转字符串
                "close": float(row["close"]),  # 收盘价转浮点数
            }
            for _, row in df_index.tail(5).iterrows()  # 遍历最后 5 行
        ]

        # 打包成统一格式，传给下一个 Node (analyze)
        raw_data = {
            "date": str(latest.get("date", "")),  # 交易日日期
            "open": latest.get("open"),  # 开盘价
            "high": latest.get("high"),  # 最高价
            "low": latest.get("low"),  # 最低价
            "close": latest.get("close"),  # 收盘价
            "volume": latest.get("volume"),  # 成交量
            "history": history,  # 近5日 [{"date": ..., "close": ...}, ...]
        }

        logger.info(
            f"[collect] 数据采集完成 | 日期={raw_data['date']} 收盘={raw_data['close']}"
        )
        return {"raw_data": raw_data}

    except Exception as e:
        logger.error(f"[collect] 采集失败: {e}")
        # 失败时不崩，返回含 error 字段的 dict，下游 Node 会跳过处理
        return {"raw_data": {"error": str(e)}}
