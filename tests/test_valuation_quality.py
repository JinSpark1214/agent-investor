from src.valuation import TARGET_INDICES
from src.valuation_quality import summarize_valuation_quality


def _complete_result(name):
    return {
        "name": name,
        "status": "complete",
        "can_use_for_conclusion": True,
        "record": {
            "date": "2026-07-29",
            "name": name,
            "code": TARGET_INDICES[name]["code"],
            "pe_ttm": 20.0,
            "pb": 2.0,
            "source": "固定测试样本",
        },
        "message": "估值数据完整",
    }


def test_all_five_targets_allow_conclusion():
    results = {name: _complete_result(name) for name in TARGET_INDICES}

    summary = summarize_valuation_quality(results)

    assert summary == {
        "conclusion_status": "ready",
        "can_generate_conclusion": True,
        "comparable_targets": list(TARGET_INDICES),
        "excluded_targets": [],
        "comparison_date": "2026-07-29",
        "target_count": 5,
        "complete_count": 5,
        "incomplete_count": 0,
        "error_count": 0,
        "issues": [],
    }


def test_different_trade_dates_block_cross_index_conclusion():
    results = {name: _complete_result(name) for name in TARGET_INDICES}
    results["科创50"]["record"]["date"] = "2026-07-28"

    summary = summarize_valuation_quality(results)

    assert summary["conclusion_status"] == "blocked"
    assert summary["can_generate_conclusion"] is False
    assert summary["complete_count"] == 5
    assert summary["incomplete_count"] == 0
    assert summary["error_count"] == 0
    assert summary["issues"] == [
        "估值日期不一致: "
        "上证指数=2026-07-29, "
        "沪深300=2026-07-29, "
        "深证成指=2026-07-29, "
        "创业板指=2026-07-29, "
        "科创50=2026-07-28"
    ]


def test_star_50_incomplete_allows_limited_same_day_comparison():
    results = {name: _complete_result(name) for name in TARGET_INDICES}
    results["科创50"] = {
        "name": "科创50",
        "status": "incomplete",
        "can_use_for_conclusion": False,
        "record": None,
        "message": "缺少同日 PB",
    }

    summary = summarize_valuation_quality(results)

    assert summary == {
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


def test_one_source_error_is_excluded_from_limited_comparison():
    results = {name: _complete_result(name) for name in TARGET_INDICES}
    results["上证指数"] = {
        "name": "上证指数",
        "status": "error",
        "can_use_for_conclusion": False,
        "record": None,
        "message": "网站访问超时",
    }

    summary = summarize_valuation_quality(results)

    assert summary["conclusion_status"] == "limited"
    assert summary["can_generate_conclusion"] is True
    assert summary["complete_count"] == 4
    assert summary["error_count"] == 1
    assert summary["comparable_targets"] == [
        "沪深300",
        "深证成指",
        "创业板指",
        "科创50",
    ]
    assert summary["excluded_targets"] == ["上证指数"]
    assert summary["issues"] == ["上证指数: 网站访问超时"]


def test_fewer_than_two_complete_targets_blocks_comparison():
    results = {name: _complete_result(name) for name in TARGET_INDICES}
    for name in list(TARGET_INDICES)[1:]:
        results[name] = {
            "name": name,
            "status": "error",
            "can_use_for_conclusion": False,
            "record": None,
            "message": "固定失败样本",
        }

    summary = summarize_valuation_quality(results)

    assert summary["conclusion_status"] == "blocked"
    assert summary["can_generate_conclusion"] is False
    assert summary["comparable_targets"] == []
    assert summary["excluded_targets"] == list(TARGET_INDICES)
    assert summary["comparison_date"] is None
