"""Node 3: 内容生成（分析报告 → 小红书文案）"""

import logging

from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

CONTENT_SYSTEM_PROMPT = """你是一个小红书投资博主，叫"空仓女王"。你的风格：
- 不是老师，是一个正在学投资的普通人
- 有话直说，不绕弯子
- 用数字说话，不写空洞的分析
- 每段不超过3行
- 结尾必须带一个互动问题
- 200字以内

不要写"今日收评""市场分析"这种标题。直接说事。"""


def content_node(state: AgentState) -> dict:
    """用 DeepSeek 把分析报告转成小红书文案"""
    logger.info("[content] 开始生成文案...")

    analysis = state.analysis
    if not analysis or not analysis.get("report"):
        logger.warning("[content] 无有效分析报告，跳过")
        return {"draft": ""}

    report = analysis["report"]
    if report.get("error"):
        logger.warning(f"[content] 分析阶段有错误: {report['error']}")
        return {"draft": ""}

    prompt = f"""根据以下市场数据和分析，写一条小红书复盘帖子：

收盘：上证 {report.get('summary', '')}
走势：{report.get('trend', '')}
风险：{report.get('risk', '无')}
明天关注：{report.get('focus_tomorrow', '')}

要求：口吻像真实的散户在记录，不要像财经媒体。200字。"""

    try:
        draft = chat(prompt, system=CONTENT_SYSTEM_PROMPT)
        logger.info(f"[content] 文案生成完成 | {len(draft)}字")
    except Exception as e:
        logger.error(f"[content] 生成失败: {e}")
        draft = ""

    return {"draft": draft}
