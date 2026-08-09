from src.valuation import (
    ValuationDataError,
    ValuationIncompleteError,
    collect_valuation_with_status,
)

FIXED_RECORD = {
    "date": "2026-07-29",
    "name": "上证指数",
    "code": "000001",
    "pe_ttm": 15.04,
    "pb": 1.37,
    "source": "中证指数",
}


def test_complete_data_can_be_used_for_conclusion():
    result = collect_valuation_with_status("上证指数", lambda: FIXED_RECORD)

    assert result == {
        "name": "上证指数",
        "status": "complete",
        "can_use_for_conclusion": True,
        "record": FIXED_RECORD,
        "message": "估值数据完整",
    }


def test_incomplete_data_must_stop():
    def fetch_incomplete():
        raise ValuationIncompleteError("科创50缺少同日 PB")

    result = collect_valuation_with_status("科创50", fetch_incomplete)

    assert result == {
        "name": "科创50",
        "status": "incomplete",
        "can_use_for_conclusion": False,
        "record": None,
        "message": "科创50缺少同日 PB",
    }


def test_source_error_must_stop():
    def fetch_error():
        raise ValuationDataError("中证指数网络请求失败")

    result = collect_valuation_with_status("上证指数", fetch_error)

    assert result == {
        "name": "上证指数",
        "status": "error",
        "can_use_for_conclusion": False,
        "record": None,
        "message": "中证指数网络请求失败",
    }
