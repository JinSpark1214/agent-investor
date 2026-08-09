import json

import matplotlib

matplotlib.use("Agg")

import src.agents.analyzer as analyzer_module  # noqa: E402
from src.agents.models import AgentState  # noqa: E402


def test_blocked_valuation_cannot_be_restored_by_llm(monkeypatch):
    captured = {}

    def fake_chat(prompt, *, system, json_mode):
        captured["prompt"] = prompt
        captured["system"] = system
        captured["json_mode"] = json_mode
        return json.dumps(
            {
                "overview": "其他行情仍可分析",
                "valuation_note": "模型错误地产生了估值结论",
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr(analyzer_module, "chat", fake_chat)
    monkeypatch.setattr(
        analyzer_module,
        "_generate_comparison_chart",
        lambda raw: "comparison.png",
    )

    state = AgentState(
        raw_data={
            "date": "2026-07-29",
            "a_shares": {},
            "us_indices": {},
            "valuation": {
                "results": {},
                "quality": {
                    "conclusion_status": "blocked",
                    "can_generate_conclusion": False,
                    "issues": ["科创50: 缺少同日 PB"],
                },
            },
        }
    )

    result = analyzer_module.analyze_node(state)["analysis"]

    assert result["chart_comparison"] == "comparison.png"
    assert result["chart_valuation"] == ""
    assert result["report"]["overview"] == "其他行情仍可分析"
    assert result["report"]["valuation_note"] == analyzer_module.BLOCKED_VALUATION_NOTE
    assert "禁止生成估值结论" in captured["prompt"]
    assert captured["json_mode"] is True
