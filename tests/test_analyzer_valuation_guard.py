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


def test_limited_valuation_excludes_star_50_claim_but_keeps_supported_claim(
    monkeypatch,
):
    captured = {}
    comparable = ["上证指数", "沪深300", "深证成指", "创业板指"]

    def fake_chat(prompt, *, system, json_mode):
        captured["prompt"] = prompt
        return json.dumps(
            {
                "overview": "行情分析完成",
                "valuation_note": "沪深300估值合理。科创50估值偏贵。",
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr(analyzer_module, "chat", fake_chat)
    monkeypatch.setattr(
        analyzer_module,
        "_generate_comparison_chart",
        lambda raw: "comparison.png",
    )
    monkeypatch.setattr(
        analyzer_module,
        "_generate_valuation_chart",
        lambda raw: "valuation.png",
    )

    results = {
        name: {
            "status": "complete",
            "record": {
                "date": "2026-07-29",
                "pe_ttm": 20.0,
                "pb": 2.0,
                "source": "固定测试样本",
            },
        }
        for name in comparable
    }
    state = AgentState(
        raw_data={
            "date": "2026-07-29",
            "a_shares": {},
            "us_indices": {},
            "valuation": {
                "results": results,
                "quality": {
                    "conclusion_status": "limited",
                    "can_generate_conclusion": True,
                    "comparable_targets": comparable,
                    "excluded_targets": ["科创50"],
                    "comparison_date": "2026-07-29",
                    "issues": ["科创50: 缺少同日 PB"],
                },
            },
        }
    )

    report = analyzer_module.analyze_node(state)["analysis"]["report"]

    assert "沪深300估值合理" in report["valuation_note"]
    assert "科创50估值偏贵" not in report["valuation_note"]
    assert "科创50因同日 PE/PB 数据不完整" in report["valuation_note"]
    assert "允许比较：上证指数、沪深300、深证成指、创业板指" in captured["prompt"]
    assert "禁止评价：科创50" in captured["prompt"]
