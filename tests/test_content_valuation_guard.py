import src.agents.content as content_module
from src.agents.models import AgentState


def _state(
    *,
    can_generate_conclusion: bool,
    conclusion_status: str | None = None,
) -> AgentState:
    quality = {"can_generate_conclusion": can_generate_conclusion}
    if conclusion_status is not None:
        quality["conclusion_status"] = conclusion_status
    if conclusion_status == "limited":
        quality["comparable_targets"] = [
            "上证指数",
            "沪深300",
            "深证成指",
            "创业板指",
        ]
        quality["excluded_targets"] = ["科创50"]

    return AgentState(
        raw_data={
            "valuation": {
                "quality": quality,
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


def test_limited_valuation_removes_only_excluded_target_claim(monkeypatch):
    def fake_chat(prompt, system):
        assert "估值只能比较上证指数、沪深300、深证成指、创业板指" in prompt
        assert "禁止评价科创50" in prompt
        return "沪深300估值合理。科创50估值偏贵。科创50行情上涨1%。"

    monkeypatch.setattr(content_module, "chat", fake_chat)

    result = content_module.content_node(
        _state(can_generate_conclusion=True, conclusion_status="limited")
    )

    assert "沪深300估值合理" in result["draft"]
    assert "科创50估值偏贵" not in result["draft"]
    assert "科创50行情上涨1%" in result["draft"]
    assert "科创50因同日 PE/PB 数据不完整" in result["draft"]
