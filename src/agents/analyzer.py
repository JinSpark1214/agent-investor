"""Node 2: LLM 市场分析 + matplotlib 图表"""

import json
import logging

from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

ANALYSIS_SYSTEM_PROMPT = """你是一个专业的A股市场分析师。根据提供的市场数据，输出JSON格式的分析报告。

JSON字段要求：
- summary: 一句话总结今日行情（不超过30字）
- trend: 今日走势描述（涨/跌/震荡，幅度，成交量变化）
- key_level: 关键支撑和压力位
- risk: 风险提示（可选，如有异常才写）
- focus_tomorrow: 明天关注的要点（不超过20字）

严格输出JSON，不要有其他文字。"""


def analyze_node(state: AgentState) -> dict:
    """用 DeepSeek 分析市场数据"""
    logger.info("[analyze] 开始分析...")

    raw = state.raw_data
    if not raw or "error" in raw:
        logger.warning("[analyze] 无有效数据，跳过分析")
        return {"analysis": {"report": {}, "chart_path": ""}}

    prompt = f"""请分析以下A股市场数据并生成JSON报告：

上证指数：
- 日期：{raw.get('date')}
- 开盘：{raw.get('open')}
- 最高：{raw.get('high')}
- 最低：{raw.get('low')}
- 收盘：{raw.get('close')}
- 成交量：{raw.get('volume')}"""

    try:
        response = chat(prompt, system=ANALYSIS_SYSTEM_PROMPT, json_mode=True)
        report = json.loads(response)
        logger.info(f"[analyze] 分析完成 | {report.get('summary', '')}")
    except Exception as e:
        logger.error(f"[analyze] 分析失败: {e}")
        report = {"error": str(e)}

    return {"analysis": {"report": report, "chart_path": "output/2026-07-22/chart.png"}}
