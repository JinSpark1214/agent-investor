"""测试 LangGraph 图结构"""

from src.graph import build_graph


def test_graph_builds():
    """图能正常编译"""
    graph = build_graph()
    assert graph is not None


def test_graph_runs():
    """全链路用假数据跑通"""
    from src.agents.models import AgentState

    graph = build_graph()
    result = graph.invoke(AgentState())

    assert result["raw_data"] is not None
    assert result["analysis"] is not None
    assert result["draft"] is not None
    assert result["publish_result"] is not None
