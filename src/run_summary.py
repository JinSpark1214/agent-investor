"""根据四个节点的最终输出，判断本次运行成功、部分完成或失败。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal, TypedDict

from .valuation import TARGET_INDICES

A_SHARE_TARGET_COUNT = len(TARGET_INDICES)
US_INDEX_TARGET_COUNT = 2


class RunSummary(TypedDict):
    """程序结束时用于日志和验收的简要状态。"""

    status: Literal["success", "partial", "failed"]
    a_share_ok: int
    a_share_target_count: int
    us_index_ok: int
    us_index_target_count: int
    valuation_status: str
    draft_created: bool
    archive_created: bool
    issues: list[str]


def summarize_run(result: Mapping[str, Any]) -> RunSummary:
    """分类最终运行状态，不把局部失败写成全链路成功。"""
    critical_issues: list[str] = []
    partial_issues: list[str] = []

    raw_data = result.get("raw_data") or {}
    a_shares = raw_data.get("a_shares") or {}
    us_indices = raw_data.get("us_indices") or {}
    a_share_ok = sum(1 for data in a_shares.values() if "error" not in data)
    us_index_ok = sum(1 for data in us_indices.values() if "error" not in data)

    if not raw_data:
        critical_issues.append("未产生原始数据")
    else:
        if a_share_ok < A_SHARE_TARGET_COUNT:
            partial_issues.append(f"A股行情仅成功 {a_share_ok}/{A_SHARE_TARGET_COUNT}")
        if us_index_ok < US_INDEX_TARGET_COUNT:
            partial_issues.append(f"美股行情仅成功 {us_index_ok}/{US_INDEX_TARGET_COUNT}")

    valuation = raw_data.get("valuation") or {}
    valuation_quality = valuation.get("quality") or {}
    valuation_status = str(valuation_quality.get("conclusion_status", "missing"))
    if raw_data and valuation_status == "limited":
        partial_issues.append("估值比较范围受限")
    elif raw_data and valuation_status != "ready":
        partial_issues.append("估值结论已阻止")

    analysis = result.get("analysis") or {}
    report = analysis.get("report") or {}
    if not report or report.get("error"):
        critical_issues.append("分析报告生成失败")
    elif not analysis.get("chart_comparison"):
        partial_issues.append("行情对比图未生成")

    if valuation_status in {"ready", "limited"} and not analysis.get("chart_valuation"):
        partial_issues.append("估值图未生成")

    draft_created = bool(result.get("draft"))
    if not draft_created:
        critical_issues.append("最终文案未生成")

    publish_result = result.get("publish_result") or {}
    archive = publish_result.get("archive")
    archive_created = bool(archive and archive != "skipped")
    if not archive_created:
        critical_issues.append("本地存档未生成")

    feishu_status = str(publish_result.get("feishu", "skipped"))
    if feishu_status.startswith("err"):
        partial_issues.append("飞书发布失败")

    if critical_issues:
        status: Literal["success", "partial", "failed"] = "failed"
    elif partial_issues:
        status = "partial"
    else:
        status = "success"

    return {
        "status": status,
        "a_share_ok": a_share_ok,
        "a_share_target_count": A_SHARE_TARGET_COUNT,
        "us_index_ok": us_index_ok,
        "us_index_target_count": US_INDEX_TARGET_COUNT,
        "valuation_status": valuation_status,
        "draft_created": draft_created,
        "archive_created": archive_created,
        "issues": critical_issues + partial_issues,
    }
