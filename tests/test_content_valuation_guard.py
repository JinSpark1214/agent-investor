import src.agents.content as content_module
from src.agents.models import AgentState


def _state(*, can_generate_conclusion: bool) -> AgentState:
    return AgentState(
        raw_data={
            "valuation": {
                "quality": {
                    "can_generate_conclusion": can_generate_conclusion,
                }
            }
        },
        analysis={
            "report": {
                "overview": "A股与美股上涨",
                "a_shares": {"上证指数": "上涨1%"},
                "us_note": "纳斯达克上涨0.5%",
                "cross_compare": "两市同涨",
                "valuation_note": "估值数据不完整，本次未生成估值结论",
                "risk": "注意波动",
            }
        },
    )


def test_blocked_valuation_removes_llm_claim_but_keeps_other_market_content(
    monkeypatch,
):
    def fake_chat(prompt, system):
        assert "禁止写PE/PB" in prompt
        assert "只有估值质量允许时" in system
        return "A股主要指数上涨1%。科创50目前明显偏便宜，可以重点关注。纳斯达克上涨0.5%。"

    monkeypatch.setattr(content_module, "chat", fake_chat)

    result = content_module.content_node(_state(can_generate_conclusion=False))

    assert result["draft"] == (
        "A股主要指数上涨1%。纳斯达克上涨0.5%。\n\n估值数据不完整，本次未生成估值结论。"
    )


def test_ready_valuation_keeps_supported_llm_claim(monkeypatch):
    def fake_chat(prompt, system):
        assert "估值数据可用" in prompt
        return "A股主要指数上涨1%。科创50估值合理。"

    monkeypatch.setattr(content_module, "chat", fake_chat)

    result = content_module.content_node(_state(can_generate_conclusion=True))

    assert result["draft"] == "A股主要指数上涨1%。科创50估值合理。"
