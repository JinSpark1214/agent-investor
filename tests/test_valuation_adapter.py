import pytest

from src.valuation import ValuationDataError, adapt_valuation_record


def test_adapts_csindex_record_to_unified_fields():
    raw = {
        "tradeDate": "20260729",
        "indexCode": "000001",
        "indexName": "上证指数",
        "peg": "15.04",
        "pb": "1.37",
    }

    result = adapt_valuation_record(raw, target_name="上证指数", source="csindex")

    assert result == {
        "date": "2026-07-29",
        "name": "上证指数",
        "code": "000001",
        "pe_ttm": 15.04,
        "pb": 1.37,
        "source": "中证指数",
    }


def test_adapts_cnindex_record_to_unified_fields():
    raw = {
        "tradeDate": "20260728",
        "indexcode": 399001,
        "indexname": "深证成指",
        "peDynamic": 27.4,
        "pb": 2.91,
    }

    result = adapt_valuation_record(raw, target_name="深证成指", source="cnindex")

    assert result == {
        "date": "2026-07-28",
        "name": "深证成指",
        "code": "399001",
        "pe_ttm": 27.4,
        "pb": 2.91,
        "source": "国证指数",
    }


def test_rejects_proxy_index():
    raw = {
        "tradeDate": "2026-07-29",
        "indexCode": "000016",
        "indexName": "上证50",
        "peg": 11.73,
        "pb": 1.17,
    }

    with pytest.raises(ValuationDataError, match="拒绝使用代理指数"):
        adapt_valuation_record(raw, target_name="上证指数", source="csindex")


def test_reports_missing_source_field():
    raw = {
        "tradeDate": "2026-07-28",
        "indexcode": "399006",
        "indexname": "创业板指",
        "peDynamic": 31.5,
    }

    with pytest.raises(ValuationDataError, match="pb"):
        adapt_valuation_record(raw, target_name="创业板指", source="cnindex")
