import pytest
import requests

from src.valuation import ValuationDataError
from src.valuation_sources import (
    CNINDEX_DATE_URL,
    CNINDEX_LIST_PARAMS,
    CNINDEX_LIST_URL,
    REQUEST_TIMEOUT_SECONDS,
    fetch_cnindex_valuations,
)

FIXED_DATE_RESPONSE = {
    "code": 200,
    "message": "成功",
    "data": 1785168000000,
}

FIXED_INDEX_RESPONSE = {
    "code": 200,
    "message": "成功",
    "data": {
        "rows": [
            {
                "indexcode": "399001",
                "indexname": "深证成指",
                "peDynamic": 26.4101,
                "pb": 2.70,
            },
            {
                "indexcode": "399006",
                "indexname": "创业板指",
                "peDynamic": 37.3507,
                "pb": 5.68,
            },
        ]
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


def test_fetches_cnindex_valuations_with_fixed_responses():
    """固定样本来自 2026-07-29 对国证官方接口的人工核验。"""
    session = FakeSession(
        [
            FakeResponse(FIXED_DATE_RESPONSE),
            FakeResponse(FIXED_INDEX_RESPONSE),
        ]
    )

    result = fetch_cnindex_valuations(session=session)

    assert result == {
        "深证成指": {
            "date": "2026-07-28",
            "name": "深证成指",
            "code": "399001",
            "pe_ttm": 26.4101,
            "pb": 2.7,
            "source": "国证指数",
        },
        "创业板指": {
            "date": "2026-07-28",
            "name": "创业板指",
            "code": "399006",
            "pe_ttm": 37.3507,
            "pb": 5.68,
            "source": "国证指数",
        },
    }
    assert session.calls == [
        (
            CNINDEX_DATE_URL,
            {"params": None, "timeout": REQUEST_TIMEOUT_SECONDS},
        ),
        (
            CNINDEX_LIST_URL,
            {
                "params": CNINDEX_LIST_PARAMS,
                "timeout": REQUEST_TIMEOUT_SECONDS,
            },
        ),
    ]


def test_reports_missing_target_index():
    one_index_response = {
        **FIXED_INDEX_RESPONSE,
        "data": {"rows": [FIXED_INDEX_RESPONSE["data"]["rows"][0]]},
    }
    session = FakeSession(
        [
            FakeResponse(FIXED_DATE_RESPONSE),
            FakeResponse(one_index_response),
        ]
    )

    with pytest.raises(ValuationDataError, match=r"创业板指\(399006\)"):
        fetch_cnindex_valuations(session=session)


def test_reports_cnindex_network_failure():
    session = FakeSession([requests.Timeout("fixed timeout")])

    with pytest.raises(ValuationDataError, match="网络请求失败"):
        fetch_cnindex_valuations(session=session)
