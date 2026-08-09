"""对大模型生成的估值文案做确定性边界检查。"""

from __future__ import annotations

import re
from collections.abc import Iterable

VALUATION_CLAIM_TERMS = (
    "估值",
    "PE",
    "PB",
    "市盈率",
    "市净率",
    "便宜",
    "低估",
    "高估",
    "偏贵",
    "过贵",
    "贵了",
)


def remove_all_valuation_claims(text: str) -> str:
    """删除所有估值相关句子。"""
    return _remove_matching_segments(text, excluded_targets=None)


def remove_excluded_target_valuation_claims(
    text: str,
    excluded_targets: Iterable[str],
) -> str:
    """删除对未进入比较范围目标作出的估值句子。"""
    targets = tuple(excluded_targets)
    if not targets:
        return text.strip()
    return _remove_matching_segments(text, excluded_targets=targets)


def limited_valuation_notice(excluded_targets: Iterable[str]) -> str:
    """生成限定范围比较的固定披露说明。"""
    names = "、".join(excluded_targets)
    if not names:
        return ""
    return f"{names}因同日 PE/PB 数据不完整，未参与本次估值比较。"


def _remove_matching_segments(
    text: str,
    *,
    excluded_targets: tuple[str, ...] | None,
) -> str:
    segments = re.findall(r"[^。！？!?\n]+[。！？!?]?|\n+", text)
    kept_segments = []
    for segment in segments:
        upper_segment = segment.upper()
        has_valuation_term = any(term in upper_segment for term in VALUATION_CLAIM_TERMS)
        names_match = excluded_targets is None or any(name in segment for name in excluded_targets)
        if has_valuation_term and names_match:
            continue
        kept_segments.append(segment)
    return "".join(kept_segments).strip()
