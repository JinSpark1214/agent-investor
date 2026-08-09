import json

import src.agents.analyzer as analyzer_module
import src.agents.collector as collector_module
import src.agents.content as content_module
import src.agents.publisher as publisher_module
import src.graph as graph_module
from src.agents.models import AgentState
from src.run_summary import summarize_run
from src.valuation import TARGET_INDICES
from src.valuation_quality import summarize_valuation_quality


def _market_record(name, code):
    return {
        "name": name,
        "code": code,
        "date": "2026-07-31",
        "close": 100.0,
        "change_pct": 1.0,
        "volume": 1000,
        "history": [
            {"date": "2026-07-30", "close": 99.0},
            {"date": "2026-07-31", "close": 100.0},
        ],
    }


def _limited_valuation_report():
    results = {}
    for name, definition in TARGET_INDICES.items():
        results[name] = {
            "name": name,
            "status": "complete",
            "can_use_for_conclusion": True,
            "record": {
                "date": "2026-07-31",
                "name": name,
                "code": definition["code"],
                "pe_ttm": 20.0,
                "pb": 2.0,
                "source": "固定测试样本",
            },
            "message": "估值数据完整",
        }
    results["科创50"] = {
        "name": "科创50",
        "status": "incomplete",
        "can_use_for_conclusion": False,
        "record": None,
        "message": "缺少同日 PB",
    }
    return {
        "results": results,
        "quality": summarize_valuation_quality(results),
    }


def test_real_nodes_keep_working_with_limited_valuation_scope(monkeypatch):
    monkeypatch.setattr(
        collector_module,
        "_fetch_a_index",
        lambda name, code: _market_record(name, code),
    )
    monkeypatch.setattr(
        collector_module,
        "_fetch_us_index",
        lambda name, code: _market_record(name, code),
    )
    monkeypatch.setattr(
        collector_module,
        "_fetch_valuation",
        _limited_valuation_report,
    )
    monkeypatch.setattr(
        analyzer_module,
        "_generate_comparison_chart",
        lambda raw_data: "output/chart_comparison.png",
    )
    monkeypatch.setattr(
        analyzer_module,
        "_generate_valuation_chart",
        lambda raw_data: "output/chart_valuation.png",
    )
    monkeypatch.setattr(
        analyzer_module,
        "chat",
        lambda prompt, system, json_mode: json.dumps(
            {
                "overview": "A股与美股均上涨",
                "a_shares": {"上证指数": "上涨1%"},
                "us_note": "纳斯达克上涨1%",
                "cross_compare": "两市同涨",
                "valuation_note": "科创50估值便宜",
                "risk": "注意波动",
            },
            ensure_ascii=False,
        ),
    )
    monkeypatch.setattr(
        content_module,
        "chat",
        lambda prompt, system: "A股主要指数上涨1%。科创50目前明显偏便宜。纳斯达克上涨1%。",
    )
    monkeypatch.setattr(
        publisher_module,
        "_archive",
        lambda state: "output/fixed-integration-run",
    )
    monkeypatch.delenv("FEISHU_CHAT_ID", raising=False)

    result = graph_module.build_graph().invoke(AgentState())
    summary = summarize_run(result)

    assert "科创50估值便宜" not in result["analysis"]["report"]["valuation_note"]
    assert "科创50因同日 PE/PB 数据不完整" in (result["analysis"]["report"]["valuation_note"])
    assert "便宜" not in result["draft"]
    assert "A股主要指数上涨1%" in result["draft"]
    assert result["publish_result"]["archive"] == "output/fixed-integration-run"
    assert summary["status"] == "partial"
    assert summary["issues"] == ["估值比较范围受限"]
