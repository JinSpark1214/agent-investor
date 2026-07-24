from pathlib import Path

from src.agents.analyzer import _generate_chart


def test_generate_chart(tmp_path: Path):
    raw_data = {
        "date": "2026-07-23",
        "history": [
            {"date": "2026-07-17", "close": 3500.0},
            {"date": "2026-07-18", "close": 3510.0},
            {"date": "2026-07-21", "close": 3495.0},
            {"date": "2026-07-22", "close": 3520.0},
            {"date": "2026-07-23", "close": 3530.0},
        ],
    }

    chart_path = Path(_generate_chart(raw_data, output_dir=tmp_path))

    assert chart_path.exists()
    assert chart_path.suffix == ".png"
    assert chart_path.stat().st_size > 0