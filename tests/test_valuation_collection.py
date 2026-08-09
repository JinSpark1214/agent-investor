from src.valuation import (
    TARGET_INDICES,
    ValuationDataError,
    ValuationIncompleteError,
)
from src.valuation_collection import collect_official_valuations


def _record(name, source):
    return {
        "date": "2026-07-29",
        "name": name,
        "code": TARGET_INDICES[name]["code"],
        "pe_ttm": 20.0,
        "pb": 2.0,
        "source": source,
    }


def test_combines_two_mock_sources_into_five_statuses():
    calls = {"cnindex": 0, "csindex": []}

    def fake_cnindex():
        calls["cnindex"] += 1
        return {
            "深证成指": _record("深证成指", "国证指数"),
            "创业板指": _record("创业板指", "国证指数"),
        }

    def fake_csindex(name):
        calls["csindex"].append(name)
        if name == "科创50":
            raise ValuationIncompleteError("缺少同日 PB")
        return _record(name, "中证指数")

    report = collect_official_valuations(
        cnindex_fetcher=fake_cnindex,
        csindex_fetcher=fake_csindex,
    )

    assert calls == {
        "cnindex": 1,
        "csindex": ["上证指数", "沪深300", "科创50"],
    }
    assert {name: result["status"] for name, result in report["results"].items()} == {
        "深证成指": "complete",
        "创业板指": "complete",
        "上证指数": "complete",
        "沪深300": "complete",
        "科创50": "incomplete",
    }
    assert report["quality"] == {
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
    }


def test_one_cnindex_failure_marks_both_cnindex_targets_as_error():
    calls = {"cnindex": 0}

    def fake_cnindex():
        calls["cnindex"] += 1
        raise ValuationDataError("国证网站访问超时")

    def fake_csindex(name):
        return _record(name, "中证指数")

    report = collect_official_valuations(
        cnindex_fetcher=fake_cnindex,
        csindex_fetcher=fake_csindex,
    )

    assert calls["cnindex"] == 1
    assert report["results"]["深证成指"]["status"] == "error"
    assert report["results"]["创业板指"]["status"] == "error"
    assert report["quality"]["complete_count"] == 3
    assert report["quality"]["error_count"] == 2
    assert report["quality"]["conclusion_status"] == "limited"
    assert report["quality"]["can_generate_conclusion"] is True


def test_missing_one_record_does_not_discard_other_complete_records():
    def fake_cnindex():
        return {"深证成指": _record("深证成指", "国证指数")}

    def fake_csindex(name):
        return _record(name, "中证指数")

    report = collect_official_valuations(
        cnindex_fetcher=fake_cnindex,
        csindex_fetcher=fake_csindex,
    )

    assert report["results"]["深证成指"]["status"] == "complete"
    assert report["results"]["创业板指"]["status"] == "incomplete"
    assert report["quality"]["complete_count"] == 4
    assert report["quality"]["incomplete_count"] == 1
