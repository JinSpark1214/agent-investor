"""汇总四个目标指数的估值状态。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, TypedDict

from .valuation import TARGET_INDICES, ValuationResult


class ValuationQualitySummary(TypedDict):
    """四个目标指数能否支持完整的估值结论。"""

    conclusion_status: Literal["ready", "blocked"]
    can_generate_conclusion: bool
    target_count: int
    complete_count: int
    incomplete_count: int
    error_count: int
    issues: list[str]


def summarize_valuation_quality(
    results: Mapping[str, ValuationResult],
) -> ValuationQualitySummary:
    """统计四个目标的状态；只有全部完整且同日时才允许估值比较。"""
    complete_count = 0
    incomplete_count = 0
    error_count = 0
    issues: list[str] = []
    complete_dates: dict[str, str] = {}

    for target_name in TARGET_INDICES:
        result = results.get(target_name)
        if result is None:
            error_count += 1
            issues.append(f"{target_name}: 未产生估值状态")
            continue

        status = result["status"]
        if status == "complete":
            complete_count += 1
            record = result["record"]
            if record is None:
                issues.append(f"{target_name}: 状态完整但没有估值记录")
            else:
                complete_dates[target_name] = record["date"]
            continue
        if status == "incomplete":
            incomplete_count += 1
        else:
            error_count += 1
        issues.append(f"{target_name}: {result['message']}")

    date_values = set(complete_dates.values())
    if len(date_values) > 1:
        date_details = ", ".join(
            f"{name}={trade_date}" for name, trade_date in complete_dates.items()
        )
        issues.append(f"估值日期不一致: {date_details}")

    target_count = len(TARGET_INDICES)
    all_targets_have_one_date = len(complete_dates) == target_count and len(date_values) == 1
    can_generate_conclusion = complete_count == target_count and all_targets_have_one_date
    return {
        "conclusion_status": "ready" if can_generate_conclusion else "blocked",
        "can_generate_conclusion": can_generate_conclusion,
        "target_count": target_count,
        "complete_count": complete_count,
        "incomplete_count": incomplete_count,
        "error_count": error_count,
        "issues": issues,
    }
