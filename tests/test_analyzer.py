from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from src.agents.analyzer import (  # noqa: E402
    ANALYSIS_SYSTEM_PROMPT,
    _align_comparison_series,
    _generate_comparison_chart,
    _generate_valuation_chart,
)


def test_comparison_series_use_sorted_dates_and_one_common_base():
    all_series = [
        (
            "上证指数",
            [
                {"date": "2026-07-27", "close": 100.0},
                {"date": "2026-07-29", "close": 102.0},
                {"date": "2026-07-31", "close": 104.0},
            ],
            "#111111",
        ),
        (
            "深证成指",
            [
                {"date": "2026-07-24", "close": 198.0},
                {"date": "2026-07-27", "close": 200.0},
                {"date": "2026-07-30", "close": 204.0},
            ],
            "#222222",
        ),
    ]

    base_date, prepared_series = _align_comparison_series(all_series)

    assert base_date.isoformat() == "2026-07-27"
    assert [item.isoformat() for item in prepared_series[0][1]] == [
        "2026-07-27",
        "2026-07-29",
        "2026-07-31",
    ]
    assert [item.isoformat() for item in prepared_series[1][1]] == [
        "2026-07-27",
        "2026-07-30",
    ]
    assert prepared_series[0][2][0] == 100
    assert prepared_series[1][2][0] == 100


def test_generate_comparison_chart(tmp_path: Path):
    raw_data = {
        "date": "2026-07-23",
        "a_shares": {
            "上证指数": {
                "history": [
                    {"date": "2026-07-17", "close": 3500.0},
                    {"date": "2026-07-18", "close": 3510.0},
                    {"date": "2026-07-21", "close": 3495.0},
                    {"date": "2026-07-22", "close": 3520.0},
                    {"date": "2026-07-23", "close": 3530.0},
                ]
            }
        },
        "us_indices": {
            "标普500": {
                "history": [
                    {"date": "2026-07-17", "close": 6300.0},
                    {"date": "2026-07-18", "close": 6320.0},
                    {"date": "2026-07-21", "close": 6310.0},
                    {"date": "2026-07-22", "close": 6340.0},
                    {"date": "2026-07-23", "close": 6350.0},
                ]
            }
        },
    }

    chart_path = Path(_generate_comparison_chart(raw_data, output_dir=tmp_path))

    assert chart_path.exists()
    assert chart_path.name == "chart_comparison.png"
    assert chart_path.stat().st_size > 0


def test_generate_valuation_chart(tmp_path: Path):
    raw_data = {
        "date": "2026-07-23",
        "valuation": {
            "results": {
                name: {"status": "complete", "record": {"pe_ttm": pe, "pb": pb}}
                for name, pe, pb in [
                    ("上证指数", 12.5, 1.3),
                    ("沪深300", 13.8, 1.4),
                    ("深证成指", 20.1, 2.2),
                    ("创业板指", 31.8, 4.1),
                    ("科创50", 42.6, 4.8),
                ]
            },
            "quality": {
                "conclusion_status": "ready",
                "can_generate_conclusion": True,
                "comparable_targets": [
                    "上证指数",
                    "沪深300",
                    "深证成指",
                    "创业板指",
                    "科创50",
                ],
                "comparison_date": "2026-07-23",
            },
        },
    }

    chart_path = Path(_generate_valuation_chart(raw_data, output_dir=tmp_path))

    assert chart_path.exists()
    assert chart_path.name == "chart_valuation.png"
    assert chart_path.stat().st_size > 0


def test_generate_valuation_chart_uses_limited_same_day_scope(tmp_path: Path):
    comparable = ["上证指数", "沪深300", "深证成指", "创业板指"]
    raw_data = {
        "date": "2026-07-23",
        "valuation": {
            "results": {
                name: {
                    "status": "complete",
                    "record": {"pe_ttm": 10.0 + index, "pb": 1.0 + index},
                }
                for index, name in enumerate(comparable)
            },
            "quality": {
                "conclusion_status": "limited",
                "can_generate_conclusion": True,
                "comparable_targets": comparable,
                "excluded_targets": ["科创50"],
                "comparison_date": "2026-07-23",
            },
        },
    }

    chart_path = Path(_generate_valuation_chart(raw_data, output_dir=tmp_path))

    assert chart_path.exists()
    assert chart_path.stat().st_size > 0


def test_generate_valuation_chart_skips_blocked_conclusion(tmp_path: Path):
    raw_data = {
        "date": "2026-07-23",
        "valuation": {
            "results": {},
            "quality": {
                "can_generate_conclusion": False,
                "issues": ["科创50: 缺少同日 PB"],
            },
        },
    }

    chart_path = _generate_valuation_chart(raw_data, output_dir=tmp_path)

    assert chart_path == ""
    assert not (tmp_path / "chart_valuation.png").exists()


def test_analysis_prompt_is_private_objective_research_layer():
    assert "单一用户" in ANALYSIS_SYSTEM_PROMPT
    assert "客观研究底稿" in ANALYSIS_SYSTEM_PROMPT
    assert "不负责直接生成买卖指令" in ANALYSIS_SYSTEM_PROMPT
    assert "严格JSON" in ANALYSIS_SYSTEM_PROMPT
    assert "你的读者" not in ANALYSIS_SYSTEM_PROMPT
