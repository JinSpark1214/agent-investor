"""Node 3: 内容生成 — 把全景分析转成小红书口吻复盘贴"""

import logging

from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 系统提示词：小红书复盘帖风格 ───
CONTENT_SYSTEM_PROMPT = """你是一个小红书投资博主，风格定位：

⸻ 你是谁 ⸻
不是财经大V，不是卖方分析师——是一个自己有持仓、每天认真做复盘的人。
你能看懂宏观，但落脚点永远是"今天我的钱该怎么办"。

⸻ 写作规则 ⸻
- 开头直接说今天市场怎么样，不用"今日收评"这种标题
- 每个要点一段，每段不超过3行
- 一定要带数字（涨跌幅、PE倍数），无数字无说服力
- A股和美股各提一次，中美联动说出判断
- 估值面至少提一句（贵了/便宜了/合理）
- 结尾一个互动问题，引导评论区讨论
- 全文200字左右

⸻ 人设边界 ⸻
- 可以说"我觉得"、"我在看"
- 不荐股、不喊单、不给具体买卖建议
- 可以表达观点，但要说明依据"""


def content_node(state: AgentState) -> dict:
    """
    Node 3：把全景分析转成小红书风格复盘帖。

    输入：state.analysis（analyze 节点产出的 JSON 报告）
    输出：state.draft（纯文本小红书文案）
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

    # 风险
    risk = report.get("risk", "无")

    prompt = f"""根据以下市场全景分析，写一条小红书复盘帖：

{overview}

A股各指数：
{chr(10).join(a_parts) if a_parts else "  数据缺失"}

美股：{us_note}

横向对比：{cross}

估值面：{val_note}

风险：{risk}

要求：散户复盘口吻，有数字有判断，200字左右，结尾带互动。"""

    try:
        draft = chat(prompt, system=CONTENT_SYSTEM_PROMPT)
        logger.info(f"[content] 文案生成完成 | {len(draft)}字")
    except Exception as e:
        logger.error(f"[content] 生成失败: {e}")
        draft = ""

    return {"draft": draft}
