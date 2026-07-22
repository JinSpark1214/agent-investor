"""Pydantic 数据模型"""

from typing import Optional

from pydantic import BaseModel


class AgentState(BaseModel):
    """LangGraph 全局状态，4 个 Node 之间传递的数据容器"""

    raw_data: Optional[dict] = None
    analysis: Optional[dict] = None
    draft: Optional[str] = None
    publish_result: Optional[dict] = None
