from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from src.agents.analyzer import _generate_valuation_chart  # noqa: E402


def test_valuation_chart_reads_unified_pe_ttm_field(tmp_path: Path):
    """估值图应读取适配层统一后的 pe_ttm 和 pb 字段。"""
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
