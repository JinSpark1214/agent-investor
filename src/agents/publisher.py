"""Node 4: 发布（飞书 + 企微 Webhook + 本地存档）"""

import logging

from .models import AgentState

logger = logging.getLogger(__name__)


def publish_node(state: AgentState) -> dict:
    """发布消息到飞书/企微，暂用假数据验证编排"""
    logger.info("[publish] 开始发布...")
    logger.info(f"[publish] 文案预览: {state.draft[:50]}...")

    # 阶段 D 才接入真实 Webhook，现在只打 log
    result = {"feishu": "ok (mock)", "wecom": "ok (mock)"}

    logger.info("[publish] 发布完成")
    return {"publish_result": result}
