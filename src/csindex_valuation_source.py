"""采集中证官方每日指数估值。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import requests

from .valuation import (
    ValuationDataError,
    ValuationIncompleteError,
    ValuationRecord,
    adapt_valuation_record,
)

CSINDEX_VALUATION_URL = "https://www.csindex.com.cn/csindex-home/data-service/indexValuation"
CSINDEX_TARGETS = {
    "上证指数": "000001",
    "沪深300": "000300",
    "科创50": "000688",
}
REQUEST_TIMEOUT_SECONDS = 10


def fetch_csindex_valuation(
    target_name: str,
    session: requests.Session | None = None,
) -> ValuationRecord:
    """获取一条中证官方估值；缺少同日 PE/PB 时明确失败。"""
    target_code = CSINDEX_TARGETS.get(target_name)
    if target_code is None:
        raise ValuationDataError(f"未知中证估值目标: {target_name}")

    owns_session = session is None
    http = session or requests.Session()
    if owns_session:
        # 不继承电脑代理，避免已确认过的代理 HTTPS 异常。
        http.trust_env = False

    try:
        payload = _request_json(http)
    finally:
        if owns_session:
            http.close()

    if str(payload.get("code")) != "200":
        message = payload.get("msg", "未知错误")
        raise ValuationDataError(f"中证每日估值查询失败: {message}")

    data = payload.get("data")
    rows = data.get("indexValuations") if isinstance(data, Mapping) else None
    trade_date = data.get("tradeDate") if isinstance(data, Mapping) else None
    if not isinstance(rows, list) or not rows:
        raise ValuationDataError("中证每日估值列表为空或格式错误")

    row = next(
        (
            item
            for item in rows
            if isinstance(item, Mapping) and item.get("indexName") == target_name
        ),
        None,
    )
    if row is None:
        raise ValuationIncompleteError(
            f"中证每日估值列表未提供{target_name}({target_code})，无法取得同日 PB"
        )

    raw = dict(row)
    raw["tradeDate"] = raw.get("tradeDate") or trade_date
    raw["indexCode"] = target_code
    return adapt_valuation_record(
        raw,
        target_name=target_name,
        source="csindex",
    )


def _request_json(session: requests.Session) -> Mapping[str, Any]:
    try:
        response = session.get(
            CSINDEX_VALUATION_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise ValuationDataError(f"中证指数网络请求失败: {exc}") from exc
    except ValueError as exc:
        raise ValuationDataError("中证指数返回的不是有效 JSON") from exc

    if not isinstance(payload, Mapping):
        raise ValuationDataError("中证指数返回格式错误: 顶层不是对象")
    return payload
