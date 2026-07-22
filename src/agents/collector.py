"""Node 1: 数据采集（akshare → 行情/板块/指数）"""

import logging

import akshare as ak

from .models import AgentState

logger = logging.getLogger(__name__)


def collect_node(state: AgentState) -> dict:
    """采集市场数据"""
    logger.info("[collect] 开始采集市场数据...")

    try:
        # 上证指数
        df_index = ak.stock_zh_index_daily(symbol="sh000001")
        latest = df_index.tail(1).to_dict("records")[0]

        raw_data = {
            "date": str(latest.get("date", "")),
            "open": latest.get("open"),
            "high": latest.get("high"),
            "low": latest.get("low"),
            "close": latest.get("close"),
            "volume": latest.get("volume"),
        }

        logger.info(f"[collect] 数据采集完成 | 日期={raw_data['date']} 收盘={raw_data['close']}")
        return {"raw_data": raw_data}

    except Exception as e:
        logger.error(f"[collect] 采集失败: {e}")
        return {"raw_data": {"error": str(e)}}
