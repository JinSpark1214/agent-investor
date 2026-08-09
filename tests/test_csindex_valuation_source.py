import pytest
import requests

from src.csindex_valuation_source import (
    CSINDEX_VALUATION_URL,
    REQUEST_TIMEOUT_SECONDS,
    fetch_csindex_valuation,
)
from src.valuation import ValuationDataError

FIXED_CSINDEX_RESPONSE = {
    "code": "200",
    "msg": "Success",
    "data": {
        "tradeDate": "20260729",
        "indexValuations": [
            {
                "tradeDate": "20260729",
                "indexName": "上证指数",
                "peg": 15.04,
                "pb": 1.37,
            },
            {
                "tradeDate": "20260729",
                "indexName": "沪深300",
                "peg": 13.88,
                "pb": 1.42,
            },
            {
                "tradeDate": "20260729",
                "indexName": "上证50",
                "peg": 11.73,
                "pb": 1.17,
            },
        ],
    },
}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_fetches_sse_index_from_fixed_csindex_response():
    """固定样本来自 2026-07-30 对中证官方接口的人工核验。"""
    session = FakeSession([FakeResponse(FIXED_CSINDEX_RESPONSE)])

    result = fetch_csindex_valuation("上证指数", session=session)

    assert result == {
        "date": "2026-07-29",
        "name": "上证指数",
        "code": "000001",
        "pe_ttm": 15.04,
        "pb": 1.37,
        "source": "中证指数",
    }
    assert session.calls == [
        (
            CSINDEX_VALUATION_URL,
            {"timeout": REQUEST_TIMEOUT_SECONDS},
        )
    ]


def test_reports_star_50_missing_same_day_pb():
    session = FakeSession([FakeResponse(FIXED_CSINDEX_RESPONSE)])

    with pytest.raises(ValuationDataError, match="无法取得同日 PB"):
        fetch_csindex_valuation("科创50", session=session)


def test_fetches_csi_300_from_fixed_csindex_response():
    session = FakeSession([FakeResponse(FIXED_CSINDEX_RESPONSE)])

    result = fetch_csindex_valuation("沪深300", session=session)

    assert result == {
        "date": "2026-07-29",
        "name": "沪深300",
        "code": "000300",
        "pe_ttm": 13.88,
        "pb": 1.42,
        "source": "中证指数",
    }


def test_reports_csindex_network_failure():
    session = FakeSession([requests.Timeout("fixed timeout")])

    with pytest.raises(ValuationDataError, match="网络请求失败"):
        fetch_csindex_valuation("上证指数", session=session)
