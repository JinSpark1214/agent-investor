from src.agents import collector
from src.agents.models import AgentState
from src.valuation import TARGET_INDICES


def _fixed_valuation_report():
    results = {}
    for name, target in TARGET_INDICES.items():
        if name == "科创50":
            results[name] = {
                "name": name,
                "status": "incomplete",
                "can_use_for_conclusion": False,
                "record": None,
                "message": "缺少同日 PB",
            }
            continue

        results[name] = {
            "name": name,
            "status": "complete",
            "can_use_for_conclusion": True,
            "record": {
                "date": "2026-07-29",
                "name": name,
                "code": target["code"],
                "pe_ttm": 20.0,
                "pb": 2.0,
                "source": "固定测试样本",
            },
            "message": "估值数据完整",
        }

    return {
        "results": results,
        "quality": {
            "conclusion_status": "limited",
            "can_generate_conclusion": True,
            "comparable_targets": ["上证指数", "沪深300", "深证成指", "创业板指"],
            "excluded_targets": ["科创50"],
            "comparison_date": "2026-07-29",
            "target_count": 5,
            "complete_count": 4,
            "incomplete_count": 1,
            "error_count": 0,
            "issues": ["科创50: 缺少同日 PB"],
        },
    }


def test_fetch_valuation_uses_official_collection(monkeypatch):
    fixed_report = _fixed_valuation_report()
    calls = []

    def fake_collect_official_valuations():
        calls.append("official")
        return fixed_report

    monkeypatch.setattr(
        collector,
        "collect_official_valuations",
        fake_collect_official_valuations,
    )

    result = collector._fetch_valuation()

    assert calls == ["official"]
    assert result == fixed_report


def test_collect_node_keeps_all_markets_when_valuation_scope_is_limited(monkeypatch):
    fixed_report = _fixed_valuation_report()

    monkeypatch.setattr(
        collector,
        "_fetch_a_index",
        lambda name, code: {
            "name": name,
            "code": code,
            "date": "2026-07-29",
            "close": 100.0,
        },
    )
    monkeypatch.setattr(
        collector,
        "_fetch_us_index",
        lambda name, code: {
            "name": name,
            "code": code,
            "date": "2026-07-29",
            "close": 100.0,
        },
    )
    monkeypatch.setattr(collector, "_fetch_valuation", lambda: fixed_report)

    result = collector.collect_node(AgentState())
    raw_data = result["raw_data"]

    assert len(raw_data["a_shares"]) == 5
    assert len(raw_data["us_indices"]) == 2
    assert raw_data["valuation"] == fixed_report
    assert raw_data["valuation"]["quality"]["conclusion_status"] == "limited"
