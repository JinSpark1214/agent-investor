"""Pydantic 数据模型 — 定义 4 个 Node 之间传递的数据容器"""

from typing import Optional

from pydantic import BaseModel


class AgentState(BaseModel):
    """
    LangGraph 全局状态 — 4 个 Node 之间传递的数据容器。

    每个 Node 执行完后往这个对象里塞自己产出的数据，
    下一个 Node 从同一个对象里取上一个 Node 的数据。

    流程图：
    collect → raw_data
    analyze → analysis
    content → draft
    publish → publish_result
    """

    # Node 1 (collect) 写入：akshare 采集的原始行情数据
    # 结构：{"date", "open", "high", "low", "close", "volume", "history": [...]}
    raw_data: Optional[dict] = None

    # Node 2 (analyze) 写入：DeepSeek 返回的分析报告 + 图表路径
    # 结构：{"report": {"summary", "trend", "key_level", "risk", "focus_tomorrow"},
    #        "chart_path": "output/2026-07-24/chart.png"}
    analysis: Optional[dict] = None

    # Node 3 (content) 写入：小红书风格的文案（纯文本字符串）
    draft: Optional[str] = None

    # Node 4 (publish) 写入：发布结果状态
    # 结构：{"feishu": "ok" | "err(...)" | "skipped",
    #        "archive": "output/2026-07-24/"}
    publish_result: Optional[dict] = None
