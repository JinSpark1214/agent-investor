"""从官方来源采集指数估值，再交给统一适配层。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from .valuation import (
    ValuationDataError,
    ValuationIncompleteError,
    ValuationRecord,
    adapt_valuation_record,
)

CNINDEX_DATE_URL = "https://www.cnindex.com.cn/index/queryDay"
CNINDEX_LIST_URL = "https://www.cnindex.com.cn/index/indexList"
CNINDEX_LIST_PARAMS = {
    "channelCode": "-1",
    "rows": "2000",
    "pageNum": "1",
}
CNINDEX_TARGETS = {
    "深证成指": "399001",
    "创业板指": "399006",
}
REQUEST_TIMEOUT_SECONDS = 10
CHINA_TIMEZONE = timezone(timedelta(hours=8))


def fetch_cnindex_valuations(
    session: requests.Session | None = None,
) -> dict[str, ValuationRecord]:
    """获取国证官方估值，并返回项目统一记录。"""
    owns_session = session is None
    http = session or requests.Session()
    if owns_session:
        # 不继承电脑代理，避免已确认过的代理 HTTPS 异常。
        http.trust_env = False

    date_payload = _request_json(http, CNINDEX_DATE_URL)
    trade_date = _extract_trade_date(date_payload)

    list_payload = _request_json(http, CNINDEX_LIST_URL, params=CNINDEX_LIST_PARAMS)
    rows = _extract_rows(list_payload)
    rows_by_code = {
        str(row.get("indexcode", "")).strip(): row for row in rows if isinstance(row, Mapping)
    }

    result: dict[str, ValuationRecord] = {}
    for target_name, target_code in CNINDEX_TARGETS.items():
        row = rows_by_code.get(target_code)
        if row is None:
            raise ValuationIncompleteError(f"国证指数列表未找到{target_name}({target_code})")

        raw = dict(row)
        raw["tradeDate"] = trade_date
        result[target_name] = adapt_valuation_record(
            raw,
            target_name=target_name,
            source="cnindex",
        )

    return result


def _request_json(
    session: requests.Session,
    url: str,
    *,
    params: Mapping[str, str] | None = None,
) -> Mapping[str, Any]:
    try:
        response = session.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise ValuationDataError(f"国证指数网络请求失败: {exc}") from exc
    except ValueError as exc:
        raise ValuationDataError("国证指数返回的不是有效 JSON") from exc

    if not isinstance(payload, Mapping):
        raise ValuationDataError("国证指数返回格式错误: 顶层不是对象")
    return payload


def _extract_trade_date(payload: Mapping[str, Any]) -> str:
    _check_api_success(payload, action="交易日查询")
    raw_timestamp = payload.get("data")
    try:
        milliseconds = float(raw_timestamp)
    except (TypeError, ValueError) as exc:
        raise ValuationDataError(f"国证指数交易日格式错误: {raw_timestamp}") from exc

    if not math.isfinite(milliseconds) or milliseconds <= 0:
        raise ValuationDataError(f"国证指数交易日格式错误: {raw_timestamp}")

    return (
        datetime.fromtimestamp(
            milliseconds / 1000,
            tz=CHINA_TIMEZONE,
        )
        .date()
        .isoformat()
    )


def _extract_rows(payload: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    _check_api_success(payload, action="指数列表查询")
    data = payload.get("data")
    rows = data.get("rows") if isinstance(data, Mapping) else None
    if not isinstance(rows, list) or not rows:
        raise ValuationDataError("国证指数列表为空或格式错误")
    return rows


def _check_api_success(payload: Mapping[str, Any], *, action: str) -> None:
    if payload.get("code") != 200:
        message = payload.get("message", "未知错误")
        raise ValuationDataError(f"国证指数{action}失败: {message}")
