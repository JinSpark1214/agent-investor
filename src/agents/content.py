"""Node 3: 内容生成（分析报告 → 小红书文案）"""

import logging

from .models import AgentState

logger = logging.getLogger(__name__)


def content_node(state: AgentState) -> dict:
    """生成内容文案，暂用假数据验证编排"""
    logger.info("[content] 开始生成文案...")

    draft = (
        "📊 今日复盘：资金悄悄换了方向\n\n"
        "电力涨了，煤炭跟上，机器人继续挨打。\n"
        "今天的钱往哪流，明天就往哪蹲。\n\n"
        "你们的仓位今天红了吗？"
    )

    logger.info("[content] 文案生成完成")
    return {"draft": draft}
