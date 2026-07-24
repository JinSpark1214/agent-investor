"""Node 2: LLM 市场分析 + matplotlib 走势图生成"""

import json
import logging
from pathlib import Path

import matplotlib.pyplot as plt

from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 系统提示词：告诉 DeepSeek 它的角色和输出格式 ───
ANALYSIS_SYSTEM_PROMPT = """你是一个专业的A股市场分析师。根据提供的市场数据，输出JSON格式的分析报告。

JSON字段要求：
- summary: 一句话总结今日行情（不超过30字）
- trend: 今日走势描述（涨/跌/震荡，幅度，成交量变化）
- key_level: 关键支撑和压力位
- risk: 风险提示（可选，如有异常才写）
- focus_tomorrow: 明天关注的要点（不超过20字）

严格输出JSON，不要有其他文字。"""


# ─── 图表生成函数 ───
def _generate_chart(raw_data: dict, output_dir: Path | None = None) -> str:
    """
    用 matplotlib 画近5日收盘价走势折线图，保存为 PNG。

    参数:
        raw_data:   collector 采集的原始数据，必须有 "history" 字段
                    history 格式：[{"date": "2026-07-20", "close": 3500.0}, ...]
        output_dir: 图片保存目录（默认 output/日期/）

    返回:
        图片文件的绝对路径字符串，如 "output/2026-07-24/chart.png"
        如果 history 为空则返回空字符串 ""
    """
    # 1. 从 raw_data 里取出近5日历史数据
    history = raw_data.get("history", [])
    if not history:
        logger.warning("[analyze] 无历史数据，跳过图表生成")
        return ""

    # 2. 拆成两个列表：日期列表 + 收盘价列表（matplotlib 需要）
    dates = [item["date"] for item in history]  # ["2026-07-20", "2026-07-21", ...]
    closes = [item["close"] for item in history]  # [3500.0, 3510.0, ...]

    # 3. 确定保存路径：output/日期/
    date = str(raw_data.get("date", "unknown"))[:10]  # 只取 yyyy-mm-dd
    target_dir = output_dir or Path("output") / date
    target_dir.mkdir(parents=True, exist_ok=True)  # 自动创建目录
    chart_path = target_dir / "chart.png"

    # 4. 画图
    plt.figure(figsize=(10, 5))  # 画布尺寸：10×5 英寸
    plt.plot(dates, closes, marker="o", linewidth=2)  # 折线 + 圆点标记
    plt.title("SSE Composite: 5-Day Close")  # 标题
    plt.xlabel("Date")  # X 轴标签
    plt.ylabel("Close")  # Y 轴标签
    plt.grid(True, alpha=0.3)  # 网格线（半透明）
    plt.xticks(rotation=30)  # X 轴标签旋转 30 度（日期太长会重叠）
    plt.tight_layout()  # 自动调整布局防止标签被切

    # 5. 保存 + 关闭（释放内存）
    plt.savefig(chart_path, dpi=150, bbox_inches="tight")
    plt.close()

    logger.info(f"[analyze] 图表已生成 → {chart_path}")
    return str(chart_path)


# ─── 分析节点（LangGraph Node 2） ───
def analyze_node(state: AgentState) -> dict:
    """
    Node 2：调 DeepSeek 分析市场 + 生成走势图。

    工作流程：
    1. 检查 raw_data 是否有效（collect 节点产出的）
    2. 把行情数据拼成 prompt 发给 DeepSeek
    3. DeepSeek 返回 JSON 分析报告
    4. ⚠️ BUG：_generate_chart 没有被调用！chart_path 是写死的！

    返回:
        {"analysis": {"report": {...}, "chart_path": "..."}}
    """
    logger.info("[analyze] 开始分析...")

    # 从上一个 Node (collect) 拿 raw_data
    raw = state.raw_data

    # 如果采集失败或没有数据，跳过分析
    if not raw or "error" in raw:
        logger.warning("[analyze] 无有效数据，跳过分析")
        return {"analysis": {"report": {}, "chart_path": ""}}

    # 拼 prompt：把行情数字变成自然语言描述
    prompt = f"""请分析以下A股市场数据并生成JSON报告：

上证指数：
- 日期：{raw.get('date')}
- 开盘：{raw.get('open')}
- 最高：{raw.get('high')}
- 最低：{raw.get('low')}
- 收盘：{raw.get('close')}
- 成交量：{raw.get('volume')}"""

    try:
        # 调 DeepSeek，json_mode=True → 强制返回 JSON
        response = chat(prompt, system=ANALYSIS_SYSTEM_PROMPT, json_mode=True)
        report = json.loads(response)  # 把 JSON 字符串转成 Python dict
        logger.info(f"[analyze] 分析完成 | {report.get('summary', '')}")
    except Exception as e:
        logger.error(f"[analyze] 分析失败: {e}")
        report = {"error": str(e)}

    # 生成走势图，传入 raw 作为数据源
    chart_path = _generate_chart(raw)
    return {
        "analysis": {
            "report": report,
            "chart_path": chart_path, 
        }
    }
