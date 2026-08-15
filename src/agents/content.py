"""Node 3: 私人汇报 — 把市场分析转成个人投资研究报告"""

import logging

from ..valuation_guard import (
    limited_valuation_notice,
    remove_all_valuation_claims,
    remove_excluded_target_valuation_claims,
)
from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 系统提示词：私人投资研究汇报 ───
CONTENT_SYSTEM_PROMPT = """你是为单一用户服务的私人投资研究助理。

⸻ 工作目标 ⸻
- 根据输入中的市场数据和研究底稿，帮助用户形成可核验的个人研究记录
- 先说明证据，再给出判断；不写吸引流量、公开发布或引导互动的内容
- 代码计算结果决定数据是否可用，你只能解释已有结果，不能凭空制造信号

⸻ 数据和持仓边界 ⸻
- 当前阶段尚未接入投资组合文件，汇报必须明确写“持仓数据尚未接入”
- 不得把“持仓尚未接入”写成“当前空仓”，也不得虚构持仓、成本或收益
- 使用当前可用数据中的数字，不得补写缺失数据
- 只有估值质量允许时才能判断贵、便宜或合理，且不得评价被排除的指数
- 中长期证据不足时必须写“数据不足，继续观察”，不得强行给出交易结论

⸻ 时间周期与建议动作 ⸻
- 短期（未来1～20个交易日）
- 中期（未来21～120个交易日）
- 长期（未来121个交易日以上）
- 建议动作只能从“继续观察、分批试仓、持有观察、分批减仓、暂时回避”中选择
- 每项建议必须同时说明判断依据、触发条件、主要风险和失效条件

⸻ 固定结构 ⸻
1. 结论摘要
2. 数据质量与持仓状态
3. 市场观察
4. 短期、中期、长期研究判断
5. 风险预警
6. 研究动作、触发条件与失效条件
7. 下一步观察
8. 今日复盘问题
9. 研究边界

⸻ 写作规则 ⸻
- 报告约800～1200字，先摘要、后详情，使用清楚的小标题
- 语气客观、克制，允许表达判断，但必须写明数据依据
- 不荐股、不喊单、不承诺收益，不使用“必涨”“稳赚”“必须买入”等确定性表述
- 结尾只提出一条复盘问题，帮助用户记录自己的判断和交易纪律"""

BLOCKED_VALUATION_NOTICE = "估值数据不完整，本次未生成估值结论。"
EMPTY_SECTION_FALLBACKS = {
    "## 5. 风险预警": "估值比较范围受限，主要风险是把不完整数据误当成交易依据。",
    "## 7. 下一步观察": "继续补充连续行情和完整估值数据，证据充分后再调整研究动作。",
}


def _valuation_conclusion_blocked(state: AgentState) -> bool:
    """只在上游明确返回 False 时启用估值结论防护。"""
    raw_data = state.raw_data or {}
    valuation = raw_data.get("valuation") or {}
    quality = valuation.get("quality") or {}
    return quality.get("can_generate_conclusion") is False


def _remove_blocked_valuation_claims(draft: str) -> str:
    """删除不受数据支持的估值句子，并加入固定说明。"""
    cleaned = remove_all_valuation_claims(draft)
    cleaned = _fill_empty_required_sections(cleaned)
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
    cleaned = _fill_empty_required_sections(cleaned)
    notice = limited_valuation_notice(excluded_targets)
    if cleaned and notice:
        return f"{cleaned}\n\n{notice}"
    return cleaned or notice


def _fill_empty_required_sections(draft: str) -> str:
    """估值过滤清空固定章节时，补入不依赖缺失数据的保守说明。"""
    lines = draft.splitlines()
    for heading, fallback in EMPTY_SECTION_FALLBACKS.items():
        for heading_index, line in enumerate(lines):
            if line.strip() != heading:
                continue

            section_end = len(lines)
            for next_index in range(heading_index + 1, len(lines)):
                if lines[next_index].lstrip().startswith("## "):
                    section_end = next_index
                    break

            section_lines = lines[heading_index + 1 : section_end]
            if not any(line.strip() for line in section_lines):
                lines[heading_index + 1 : heading_index + 1] = ["", fallback, ""]
            break

    return "\n".join(lines).strip()


def content_node(state: AgentState) -> dict:
    """
    Node 3：把结构化市场分析转成私人投资研究汇报。

    输入：state.analysis（analyze 节点产出的 JSON 研究底稿）
    输出：state.draft（纯文本私人汇报）
    """
    logger.info("[content] 开始生成私人投资研究汇报...")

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

    prompt = f"""请根据以下市场研究底稿生成私人投资研究汇报：

{overview}

A股各指数：
{chr(10).join(a_parts) if a_parts else "  数据缺失"}

美股：{us_note}

横向对比：{cross}

估值面：{val_note}

估值规则：{valuation_rule}

风险：{risk}

要求：严格使用系统提示词规定的结构；当前持仓数据尚未接入；短期、中期、长期分别判断；每项建议包含依据、触发条件和失效条件；证据不足时明确降级，不得补写输入中不存在的数据。"""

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
        logger.info(f"[content] 私人汇报生成完成 | {len(draft)}字")
    except Exception as e:
        logger.error(f"[content] 生成失败: {e}")
        draft = ""

    return {"draft": draft}
