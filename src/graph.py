"""LangGraph 图定义 — 4 个 Node 顺序连接"""

from langgraph.graph import END, START, StateGraph

from src.agents.analyzer import analyze_node
from src.agents.collector import collect_node
from src.agents.content import content_node
from src.agents.models import AgentState
from src.agents.publisher import publish_node


def build_graph() -> StateGraph:
    """构建 4 节点顺序执行图：collect → analyze → content → publish"""
    builder = StateGraph(AgentState)

    builder.add_node("collect", collect_node)
    builder.add_node("analyze", analyze_node)
    builder.add_node("content", content_node)
    builder.add_node("publish", publish_node)

    builder.add_edge(START, "collect")
    builder.add_edge("collect", "analyze")
    builder.add_edge("analyze", "content")
    builder.add_edge("content", "publish")
    builder.add_edge("publish", END)

    return builder.compile()
