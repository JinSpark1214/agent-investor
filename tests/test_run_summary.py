from copy import deepcopy

from src.run_summary import summarize_run


def _successful_result():
    return {
        "raw_data": {
            "a_shares": {f"A{i}": {"close": 3000 + i} for i in range(5)},
            "us_indices": {f"US{i}": {"close": 10000 + i} for i in range(2)},
            "valuation": {"quality": {"conclusion_status": "ready"}},
        },
        "analysis": {
            "report": {"overview": "市场复盘完成"},
            "chart_comparison": "output/chart_comparison.png",
            "chart_valuation": "output/chart_valuation.png",
        },
        "draft": "已生成复盘文案",
        "publish_result": {
            "archive": "output/2026-07-31",
            "feishu": "skipped",
        },
    }


def test_complete_outputs_are_success():
    summary = summarize_run(_successful_result())

    assert summary["status"] == "success"
    assert summary["issues"] == []


def test_useful_output_with_blocked_valuation_is_partial():
    result = deepcopy(_successful_result())
    result["raw_data"]["valuation"]["quality"]["conclusion_status"] = "blocked"
    result["analysis"]["chart_valuation"] = ""

    summary = summarize_run(result)

    assert summary["status"] == "partial"
    assert summary["draft_created"] is True
    assert summary["archive_created"] is True
    assert summary["issues"] == ["估值结论已阻止"]


def test_limited_valuation_with_chart_is_partial_but_not_blocked():
    result = deepcopy(_successful_result())
    result["raw_data"]["valuation"]["quality"]["conclusion_status"] = "limited"

    summary = summarize_run(result)

    assert summary["status"] == "partial"
    assert summary["a_share_target_count"] == 5
    assert summary["issues"] == ["估值比较范围受限"]


def test_missing_report_draft_and_archive_is_failed():
    result = deepcopy(_successful_result())
    result["analysis"]["report"] = {"error": "LLM timeout"}
    result["draft"] = ""
    result["publish_result"]["archive"] = "skipped"

    summary = summarize_run(result)

    assert summary["status"] == "failed"
    assert "分析报告生成失败" in summary["issues"]
    assert "最终文案未生成" in summary["issues"]
    assert "本地存档未生成" in summary["issues"]
