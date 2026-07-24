"""Node 3: 内容生成 — 把分析报告转成小红书风格文案"""

import logging

from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 系统提示词：设定小红书博主人设 ───
CONTENT_SYSTEM_PROMPT = """你是一个小红书投资博主，叫"空仓女王"。你的风格：
- 不是老师，是一个正在学投资的普通人
- 有话直说，不绕弯子
- 用数字说话，不写空洞的分析
- 每段不超过3行
- 结尾必须带一个互动问题
- 200字以内

不要写"今日收评""市场分析"这种标题。直接说事。"""


def content_node(state: AgentState) -> dict:
    """
    Node 3：把分析报告转成小红书口吻的文案。

    输入：state.analysis（analyze 节点产出的 JSON 报告）
    输出：state.draft（纯文本小红书文案）

    工作流程：
    1. 从 analysis 里取 DeepSeek 分析报告
    2. 把报告字段拼成 prompt
    3. 调 DeepSeek（不用 json_mode，这次要自然语言）
    4. 返回纯文本字符串
    """
    logger.info("[content] 开始生成文案...")

    analysis = state.analysis
    # 没有分析报告 → 跳过
    if not analysis or not analysis.get("report"):
        logger.warning("[content] 无有效分析报告，跳过")
        return {"draft": ""}

    report = analysis["report"]
    # 上一个节点出错了 → 跳过
    if report.get("error"):
        logger.warning(f"[content] 分析阶段有错误: {report['error']}")
        return {"draft": ""}

    # 拼 prompt：把分析报告的各个字段喂给 DeepSeek
    prompt = f"""根据以下市场数据和分析，写一条小红书复盘帖子：

收盘：上证 {report.get('summary', '')}
走势：{report.get('trend', '')}
风险：{report.get('risk', '无')}
明天关注：{report.get('focus_tomorrow', '')}

要求：口吻像真实的散户在记录，不要像财经媒体。200字。"""

    try:
        # 这次不用 json_mode，要的是自然语言文案
        draft = chat(prompt, system=CONTENT_SYSTEM_PROMPT)
        logger.info(f"[content] 文案生成完成 | {len(draft)}字")
    except Exception as e:
        logger.error(f"[content] 生成失败: {e}")
        draft = ""

    return {"draft": draft}
