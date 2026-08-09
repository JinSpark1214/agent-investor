import src.graph as graph_module
from src.agents.models import AgentState


def test_graph_builds():
    """图能正常编译。"""
    graph = graph_module.build_graph()
    assert graph is not None


def test_graph_runs_with_fake_nodes(monkeypatch):
    """用假节点验证执行顺序和状态传递，不访问外部接口。"""

    def fake_collect(state: AgentState) -> dict:
        assert state.raw_data is None
        return {"raw_data": {"source": "fake_market_data"}}

    def fake_analyze(state: AgentState) -> dict:
        assert state.raw_data == {"source": "fake_market_data"}
        return {"analysis": {"report": {"overview": "fake_analysis"}}}

    def fake_content(state: AgentState) -> dict:
        assert state.analysis == {"report": {"overview": "fake_analysis"}}
        return {"draft": "fake_draft"}

    def fake_publish(state: AgentState) -> dict:
        assert state.draft == "fake_draft"
        return {"publish_result": {"status": "fake_success"}}

    monkeypatch.setattr(graph_module, "collect_node", fake_collect)
    monkeypatch.setattr(graph_module, "analyze_node", fake_analyze)
    monkeypatch.setattr(graph_module, "content_node", fake_content)
    monkeypatch.setattr(graph_module, "publish_node", fake_publish)

    graph = graph_module.build_graph()
    result = graph.invoke(AgentState())

    assert result["raw_data"] == {"source": "fake_market_data"}
    assert result["analysis"] == {"report": {"overview": "fake_analysis"}}
    assert result["draft"] == "fake_draft"
    assert result["publish_result"] == {"status": "fake_success"}
