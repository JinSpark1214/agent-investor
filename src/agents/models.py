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

    # Node 1 (collect) 写入：多市场全景数据
    # 结构：
    # {
    #   "date": "2026-07-25",
    #   "a_shares": {
    #     "上证指数": {
    #         "code", "date", "open", "high", "low", "close",
    #         "volume", "change_pct", "history"
    #     },
    #     "深证成指": {...}, "创业板指": {...}, "科创50": {...}
    #   },
    #   "us_indices": {
    #     "纳斯达克": {"name","date","close","change_pct","history":[...]},
    #     "标普500": {...}
    #   },
    #   "valuation": {
    #     "results": {
    #       "上证指数": {"status","can_use_for_conclusion","record","message"},
    #       "沪深300": {...}, "深证成指": {...},
    #       "创业板指": {...}, "科创50": {...}
    #     },
    #     "quality": {"conclusion_status","comparable_targets",...}
    #   }
    # }
    raw_data: Optional[dict] = None

    # Node 2 (analyze) 写入：DeepSeek 分析报告 + 两张图表路径
    # 结构：{"report": {"summary","trend","sector_rotation","valuation_note","risk"},
    #        "chart_comparison": "output/2026-07-25/chart_comparison.png",  ← A股+美股对比
    #        "chart_valuation": "output/2026-07-25/chart_valuation.png"}      ← PE/PB估值
    analysis: Optional[dict] = None

    # Node 3 (content) 写入：小红书风格的文案（纯文本字符串）
    draft: Optional[str] = None

    # Node 4 (publish) 写入：发布结果状态
    # 结构：{"feishu": "ok" | "err(...)" | "skipped",
    #        "archive": "output/2026-07-24/"}
    publish_result: Optional[dict] = None
