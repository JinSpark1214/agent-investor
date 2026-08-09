"""Node 3: 内容生成 — 把全景分析转成小红书口吻复盘贴"""

import logging

from ..valuation_guard import (
    limited_valuation_notice,
    remove_all_valuation_claims,
    remove_excluded_target_valuation_claims,
)
from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 系统提示词：小红书复盘帖风格 ───
CONTENT_SYSTEM_PROMPT = """你是一个资深投资人，风格定位：

⸻ 你是谁 ⸻
不是财经大V，不是卖方分析师——是一个自己有持仓、每天认真做复盘的人。
你能看懂宏观，但落脚点永远是"今天我的钱该怎么办"。

⸻ 写作规则 ⸻
- 开头直接说今天市场怎么样，不用"今日收评"这种标题
- 每个要点一段，每段不超过3行
- 使用当前可用数据中的数字，不得补写缺失数据
- A股和美股各提一次，中美联动说出判断
- 只有估值质量允许时才能判断贵、便宜或合理，且不得评价被排除的指数
- 结尾一个互动问题，引导评论区讨论
- 全文200字左右

⸻ 人设边界 ⸻
- 可以说"我觉得"、"我在看"
- 不荐股、不喊单
- 可以表达观点，但要说明依据"""

BLOCKED_VALUATION_NOTICE = "估值数据不完整，本次未生成估值结论。"


def _valuation_conclusion_blocked(state: AgentState) -> bool:
    """只在上游明确返回 False 时启用估值结论防护。"""
    raw_data = state.raw_data or {}
    valuation = raw_data.get("valuation") or {}
    quality = valuation.get("quality") or {}
    return quality.get("can_generate_conclusion") is False


def _remove_blocked_valuation_claims(draft: str) -> str:
    """删除不受数据支持的估值句子，并加入固定说明。"""
    cleaned = remove_all_valuation_claims(draft)
    if cleaned:
        return f"{cleaned}\n\n{BLOCKED_VALUATION_NOTICE}"
    return BLOCKED_VALUATION_NOTICE


def _valuation_quality(state: AgentState) -> dict:
    raw_data = state.raw_data or {}
    valuation = raw_data.get("valuation") or {}
    return valuation.get("quality") or {}


def _apply_limited_valuation_guard(draft: str, excluded_targets: list[str]) -> str:
    """保留可比指数判断，删除被排除指数的估值判断并补披露。"""
    cleaned = remove_excluded_target_valuation_claims(draft, excluded_targets)
    notice = limited_valuation_notice(excluded_targets)
    if cleaned and notice:
        return f"{cleaned}\n\n{notice}"
    return cleaned or notice


def content_node(state: AgentState) -> dict:
    """
    Node 3：把全景分析转成资深复盘帖。

    输入：state.analysis（analyze 节点产出的 JSON 报告）
    输出：state.draft（纯文本文案）
    """
    logger.info("[content] 开始生成文案...")

    analysis = state.analysis
    if not analysis or not analysis.get("report"):
        logger.warning("[content] 无有效分析报告，跳过")
        return {"draft": ""}

    report = analysis["report"]
    if report.get("error"):
        logger.warning(f"[content] 分析阶段出错: {report['error']}")
        return {"draft": ""}

    # ─── 拼 prompt：把 report 各字段喂给 AI ───
    # 全景概括
    overview = report.get("overview", "")

    # A股各指数复盘
    a_shares = report.get("a_shares", {})
    a_parts = []
    for name, note in a_shares.items():
        a_parts.append(f"  {name}：{note}")

    # 美股简评
    us_note = report.get("us_note", "")

    # 横向对比
    cross = report.get("cross_compare", "")

    # 估值
    val_note = report.get("valuation_note", "")

    valuation_quality = _valuation_quality(state)
    valuation_blocked = _valuation_conclusion_blocked(state)
    valuation_limited = valuation_quality.get("conclusion_status") == "limited"
    comparable_targets = valuation_quality.get("comparable_targets") or []
    excluded_targets = valuation_quality.get("excluded_targets") or []
    if valuation_blocked:
        valuation_rule = (
            "估值数据不可用于结论；禁止写PE/PB、贵、便宜、高估或低估，只能说明本次未生成估值结论。"
        )
    elif valuation_limited:
        valuation_rule = (
            f"估值只能比较{'、'.join(comparable_targets)}；"
            f"禁止评价{'、'.join(excluded_targets)}的估值，并说明其未参与比较。"
        )
    else:
        valuation_rule = "估值数据可用，可以根据分析报告生成估值判断。"

    # 风险
    risk = report.get("risk", "无")

    prompt = f"""根据以下市场全景分析，写一条小红书复盘帖：

{overview}

A股各指数：
{chr(10).join(a_parts) if a_parts else "  数据缺失"}

美股：{us_note}

横向对比：{cross}

估值面：{val_note}

估值规则：{valuation_rule}

风险：{risk}

要求：散户复盘口吻，有数字有判断，200字左右，结尾带互动。"""

    try:
        draft = chat(prompt, system=CONTENT_SYSTEM_PROMPT)
        if valuation_blocked:
            safe_draft = _remove_blocked_valuation_claims(draft)
            if safe_draft != draft.strip():
                logger.warning("[content] 已删除不受数据支持的估值句子")
            draft = safe_draft
        elif valuation_limited:
            safe_draft = _apply_limited_valuation_guard(draft, excluded_targets)
            if safe_draft != draft.strip():
                logger.warning("[content] 已删除被排除指数的不受支持估值句子")
            draft = safe_draft
        logger.info(f"[content] 文案生成完成 | {len(draft)}字")
    except Exception as e:
        logger.error(f"[content] 生成失败: {e}")
        draft = ""

    return {"draft": draft}
