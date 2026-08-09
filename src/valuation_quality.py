"""汇总五个目标指数的估值状态和可比较范围。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, TypedDict

from .valuation import TARGET_INDICES, ValuationResult


class ValuationQualitySummary(TypedDict):
    """目标指数能否支持完整或限定范围的估值结论。"""

    conclusion_status: Literal["ready", "limited", "blocked"]
    can_generate_conclusion: bool
    comparable_targets: list[str]
    excluded_targets: list[str]
    comparison_date: str | None
    target_count: int
    complete_count: int
    incomplete_count: int
    error_count: int
    issues: list[str]


def summarize_valuation_quality(
    results: Mapping[str, ValuationResult],
) -> ValuationQualitySummary:
    """同日完整记录可比较；缺少部分目标时明确缩小比较范围。"""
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
            record = result["record"]
            if record is None:
                error_count += 1
                issues.append(f"{target_name}: 状态完整但没有估值记录")
            else:
                complete_count += 1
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

    target_names = list(TARGET_INDICES)
    target_count = len(target_names)
    has_one_comparison_date = len(date_values) == 1

    if len(date_values) > 1 or complete_count < 2 or not has_one_comparison_date:
        conclusion_status: Literal["ready", "limited", "blocked"] = "blocked"
        can_generate_conclusion = False
        comparable_targets: list[str] = []
        excluded_targets = target_names
        comparison_date = None
    else:
        comparable_targets = [name for name in target_names if name in complete_dates]
        excluded_targets = [name for name in target_names if name not in complete_dates]
        comparison_date = next(iter(date_values))
        can_generate_conclusion = True
        conclusion_status = "ready" if not excluded_targets else "limited"

    return {
        "conclusion_status": conclusion_status,
        "can_generate_conclusion": can_generate_conclusion,
        "comparable_targets": comparable_targets,
        "excluded_targets": excluded_targets,
        "comparison_date": comparison_date,
        "target_count": target_count,
        "complete_count": complete_count,
        "incomplete_count": incomplete_count,
        "error_count": error_count,
        "issues": issues,
    }
