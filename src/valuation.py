"""把不同官方来源的指数估值转换为项目统一格式。"""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import date, datetime
from typing import Any, Literal, Mapping, TypedDict

ValuationSource = Literal["csindex", "cnindex"]


class ValuationDataError(ValueError):
    """估值原始数据缺失、字段变化或指数不匹配。"""


class ValuationIncompleteError(ValuationDataError):
    """官方来源没有提供生成结论所需的完整估值数据。"""


class ValuationRecord(TypedDict):
    """项目内部统一使用的一条指数估值记录。"""

    date: str
    name: str
    code: str
    pe_ttm: float
    pb: float
    source: str


class ValuationResult(TypedDict):
    """一次估值采集的状态；只有 complete 可以用于生成结论。"""

    name: str
    status: Literal["complete", "incomplete", "error"]
    can_use_for_conclusion: bool
    record: ValuationRecord | None
    message: str


class IndexDefinition(TypedDict):
    code: str
    source: ValuationSource


TARGET_INDICES: dict[str, IndexDefinition] = {
    "上证指数": {"code": "000001", "source": "csindex"},
    "沪深300": {"code": "000300", "source": "csindex"},
    "深证成指": {"code": "399001", "source": "cnindex"},
    "创业板指": {"code": "399006", "source": "cnindex"},
    "科创50": {"code": "000688", "source": "csindex"},
}

SOURCE_NAMES: dict[ValuationSource, str] = {
    "csindex": "中证指数",
    "cnindex": "国证指数",
}

SOURCE_FIELDS: dict[ValuationSource, dict[str, str]] = {
    "csindex": {
        "date": "tradeDate",
        "name": "indexName",
        "code": "indexCode",
        "pe_ttm": "peg",
        "pb": "pb",
    },
    "cnindex": {
        "date": "tradeDate",
        "name": "indexname",
        "code": "indexcode",
        "pe_ttm": "peDynamic",
        "pb": "pb",
    },
}


def adapt_valuation_record(
    raw: Mapping[str, Any],
    *,
    target_name: str,
    source: ValuationSource,
) -> ValuationRecord:
    """校验目标指数，并把一个来源记录转换为统一字段。"""
    if not raw:
        raise ValuationDataError(f"{SOURCE_NAMES[source]}返回空数据")

    target = TARGET_INDICES.get(target_name)
    if target is None:
        raise ValuationDataError(f"未知目标指数: {target_name}")
    if target["source"] != source:
        expected_source = SOURCE_NAMES[target["source"]]
        raise ValuationDataError(
            f"{target_name}应使用{expected_source}，不能使用{SOURCE_NAMES[source]}"
        )

    fields = SOURCE_FIELDS[source]
    raw_name = _require_field(raw, fields["name"], source)
    code = _normalize_code(_require_field(raw, fields["code"], source))
    if code != target["code"]:
        raise ValuationDataError(
            f"{target_name}代码应为{target['code']}，实际得到{raw_name}({code})，拒绝使用代理指数"
        )
    if str(raw_name).strip() != target_name:
        raise ValuationDataError(f"{target_name}名称不匹配，实际得到{raw_name}，拒绝使用错误指数")

    return {
        "date": _normalize_date(_require_field(raw, fields["date"], source)),
        "name": target_name,
        "code": code,
        "pe_ttm": _normalize_positive_number(
            _require_field(raw, fields["pe_ttm"], source),
            field_name="pe_ttm",
        ),
        "pb": _normalize_positive_number(
            _require_field(raw, fields["pb"], source),
            field_name="pb",
        ),
        "source": SOURCE_NAMES[source],
    }


def collect_valuation_with_status(
    target_name: str,
    fetcher: Callable[[], ValuationRecord],
) -> ValuationResult:
    """把采集结果分成完整、缺失或错误三种状态。"""
    try:
        record = fetcher()
    except ValuationIncompleteError as exc:
        return {
            "name": target_name,
            "status": "incomplete",
            "can_use_for_conclusion": False,
            "record": None,
            "message": str(exc),
        }
    except ValuationDataError as exc:
        return {
            "name": target_name,
            "status": "error",
            "can_use_for_conclusion": False,
            "record": None,
            "message": str(exc),
        }

    return {
        "name": target_name,
        "status": "complete",
        "can_use_for_conclusion": True,
        "record": record,
        "message": "估值数据完整",
    }


def _require_field(raw: Mapping[str, Any], field_name: str, source: ValuationSource) -> Any:
    value = raw.get(field_name)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValuationIncompleteError(f"{SOURCE_NAMES[source]}缺少字段或值为空: {field_name}")
    return value


def _normalize_code(value: Any) -> str:
    code = str(value).strip()
    if code.endswith(".0"):
        code = code[:-2]
    if not code.isdigit():
        raise ValuationDataError(f"指数代码格式错误: {value}")
    return code.zfill(6)


def _normalize_date(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()

    text = str(value).strip()
    for date_format in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, date_format).date().isoformat()
        except ValueError:
            continue
    raise ValuationDataError(f"估值日期格式错误: {value}")


def _normalize_positive_number(value: Any, *, field_name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValuationDataError(f"{field_name}不是有效数字: {value}") from exc

    if not math.isfinite(number) or number <= 0:
        raise ValuationDataError(f"{field_name}必须是大于0的有限数字: {value}")
    return number
