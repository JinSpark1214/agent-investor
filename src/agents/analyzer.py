"""Node 2: LLM 分析 + matplotlib 图表"""

import logging

from .models import AgentState

logger = logging.getLogger(__name__)


def analyze_node(state: AgentState) -> dict:
    """分析市场数据，暂用假数据验证编排"""
    logger.info("[analyze] 开始分析...")

    mock_report = {
        "summary": "今日市场震荡整理，资金从科技切换至能源",
        "risk_level": "中等",
        "tomorrow_focus": "关注上证3900支撑位",
    }

    logger.info("[analyze] 分析完成")
    return {"analysis": {"report": mock_report, "chart_path": "output/2026-07-22/chart.png"}}
