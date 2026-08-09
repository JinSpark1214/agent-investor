"""组合两个官方来源，生成五个目标指数的估值状态。"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TypedDict

from .csindex_valuation_source import CSINDEX_TARGETS, fetch_csindex_valuation
from .valuation import (
    ValuationDataError,
    ValuationIncompleteError,
    ValuationRecord,
    ValuationResult,
    collect_valuation_with_status,
)
from .valuation_quality import ValuationQualitySummary, summarize_valuation_quality
from .valuation_sources import CNINDEX_TARGETS, fetch_cnindex_valuations

CnindexFetcher = Callable[[], Mapping[str, ValuationRecord]]
CsindexFetcher = Callable[[str], ValuationRecord]


class ValuationCollectionReport(TypedDict):
    """五个目标的逐条状态和估值结论质量摘要。"""

    results: dict[str, ValuationResult]
    quality: ValuationQualitySummary


def collect_official_valuations(
    *,
    cnindex_fetcher: CnindexFetcher = fetch_cnindex_valuations,
    csindex_fetcher: CsindexFetcher = fetch_csindex_valuation,
) -> ValuationCollectionReport:
    """采集国证和中证目标；单个来源失败也要为每个目标留下状态。"""
    results: dict[str, ValuationResult] = {}

    try:
        cnindex_records = cnindex_fetcher()
    except ValuationDataError as exc:
        for target_name in CNINDEX_TARGETS:
            results[target_name] = _result_from_error(target_name, exc)
    else:
        for target_name in CNINDEX_TARGETS:
            results[target_name] = collect_valuation_with_status(
                target_name,
                lambda name=target_name: _require_record(cnindex_records, name),
            )

    for target_name in CSINDEX_TARGETS:
        results[target_name] = collect_valuation_with_status(
            target_name,
            lambda name=target_name: csindex_fetcher(name),
        )

    return {
        "results": results,
        "quality": summarize_valuation_quality(results),
    }


def _require_record(
    records: Mapping[str, ValuationRecord],
    target_name: str,
) -> ValuationRecord:
    record = records.get(target_name)
    if record is None:
        raise ValuationIncompleteError(f"官方来源未返回{target_name}的完整估值")
    return record


def _result_from_error(
    target_name: str,
    error: ValuationDataError,
) -> ValuationResult:
    def raise_source_error() -> ValuationRecord:
        raise error

    return collect_valuation_with_status(target_name, raise_source_error)
