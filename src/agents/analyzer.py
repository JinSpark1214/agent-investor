"""Node 2: LLM 市场分析 + 双图表生成（A股美股对比 & PE/PB估值）"""

import json
import logging
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.font_manager as fm
import numpy as np

from .llm import chat
from .models import AgentState

logger = logging.getLogger(__name__)

# ─── 中文字体设置 ───
# Windows: SimHei → Microsoft YaHei → 回退 DejaVu
_chinese_font = None
for _candidate in ["SimHei", "Microsoft YaHei", "Noto Sans CJK SC", "WenQuanYi Micro Hei"]:
    for f in fm.fontManager.ttflist:
        if _candidate in f.name:
            _chinese_font = f.name
            break
    if _chinese_font:
        break

if _chinese_font:
    plt.rcParams["font.sans-serif"] = [_chinese_font, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False  # 防止负号显示为方块
    logger.info(f"[analyze] 中文字体: {_chinese_font}")
else:
    logger.warning("[analyze] 未找到中文字体，图表中文可能显示为方块")

# ─── 系统提示词：专业市场复盘分析人 ───
ANALYSIS_SYSTEM_PROMPT = """你是一个每日市场复盘分析人。你的定位：

⸻ 你是谁 ⸻
不是自媒体博主，不是投资顾问，是一个用数据说话的市场观察者。
你的读者是有投资经验的人，他们需要的是冷静的行情梳理，不是情绪。

⸻ 怎么写 ⸻
- 客观、克制、不渲染——数据摆在前面，结论放在后面
- A股4大指数逐个过（上证/深证/创业板/科创50），每个两句话：涨跌 + 成交量信号
- 美股2大指数简评（纳指/标普），一句带过涨跌
- 横向对比：A股自身分化方向（大票 vs 小票 vs 科技），A股 vs 美股的方向是否同频
- PE/PB估值面：哪些指数偏高、哪些偏低，放在历史分位里说
- 风险提示：今天有没有值得警惕的信号（放量跌、分化极端、估值异常等）

⸻ 输出格式 ⸻
严格JSON，字段含义：
- overview: 一句话全景概括（30字以内）
- a_shares: A股4指数逐个复盘，key为指数名（"上证指数"/"深证成指"/"创业板指"/"科创50"），value为两句话
- us_note: 美股一句话简评
- cross_compare: A股分化 + 中美对比（100字以内）
- valuation_note: PE/PB估值面分析（80字以内）
- risk: 风险提示（如无明显风险写"无"）

只输出JSON，不要其他文字。"""


# ═══════════════════════════════════════════
# 图表1：A股 + 美股对比走势（归一化，base=100）
# ═══════════════════════════════════════════

def _generate_comparison_chart(raw_data: dict, output_dir: Path | None = None) -> str:
    """
    画 A股4指数 + 美股2指数 的归一化走势对比图。

    思路：不同指数点位差几个数量级（上证3000 vs 纳指20000），
    直接放一起没法看。所以归一化——以5日第一天为基准100，
    后面的点都折算成相对变化，只看趋势方向不看绝对点数。
    """
    a_shares = raw_data.get("a_shares", {})
    us_indices = raw_data.get("us_indices", {})

    # 收集所有有效指数的 history
    all_series: list[tuple[str, list[dict], str]] = []
    #                 名称      日期+收盘  颜色

    colors_a = {"上证指数": "#e74c3c", "深证成指": "#e67e22",
                "创业板指": "#3498db", "科创50": "#9b59b6"}
    colors_us = {"纳斯达克": "#2ecc71", "标普500": "#1abc9c"}

    for name, data in a_shares.items():
        if "error" not in data and data.get("history"):
            all_series.append((name, data["history"], colors_a.get(name, "#999")))

    for name, data in us_indices.items():
        if "error" not in data and data.get("history"):
            all_series.append((name, data["history"], colors_us.get(name, "#999")))

    if not all_series:
        logger.warning("[analyze] 无有效数据，跳过对比图")
        return ""

    # 确定输出路径
    date = raw_data.get("date", "unknown")[:10]
    target_dir = output_dir or Path("output") / date
    target_dir.mkdir(parents=True, exist_ok=True)
    chart_path = target_dir / "chart_comparison.png"

    fig, ax = plt.subplots(figsize=(12, 6))

    for name, history, color in all_series:
        closes = [h["close"] for h in history]
        dates = [h["date"] for h in history]
        # 归一化：base = 第一天 = 100
        base = closes[0] if closes[0] != 0 else 1
        normalized = [c / base * 100 for c in closes]
        ax.plot(dates, normalized, marker="o", linewidth=2, color=color, label=name)

    ax.axhline(y=100, color="#ccc", linestyle="--", linewidth=0.8)
    ax.set_title(f"指数走势对比 · 5日基准=100 ({date})", fontsize=14, fontweight="bold")
    ax.set_xlabel("日期")
    ax.set_ylabel("归一化走势 (首日=100)")
    ax.legend(loc="best", framealpha=0.9)
    ax.grid(True, alpha=0.3)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.savefig(chart_path, dpi=150, bbox_inches="tight")
    plt.close()

    logger.info(f"[analyze] 对比图 → {chart_path}")
    return str(chart_path)


# ═══════════════════════════════════════════
# 图表2：PE/PB 估值柱状图
# ═══════════════════════════════════════════

def _generate_valuation_chart(raw_data: dict, output_dir: Path | None = None) -> str:
    """
    画 A股4大指数 PE / PB 分组柱状图。

    左边一组柱子 = PE（市盈率），右边一组 = PB（市净率），
    每组4根柱子对应4个指数，直观看谁贵谁便宜。
    """
    valuation = raw_data.get("valuation", {})
    targets = ["上证指数", "深证成指", "创业板指", "科创50"]

    # 提取 PE 和 PB 数值
    pe_values: list[float] = []
    pb_values: list[float] = []

    # PE/PB 数据的字段名依 akshare 返回而定，常见为 "市盈率" / "市净率" 或 "PE" / "PB"
    for name in targets:
        pe_data = valuation.get(f"{name}_PE", {})
        pb_data = valuation.get(f"{name}_PB", {})

        # 尝试多种可能的 key
        pe_val = None
        for key in ["市盈率", "PE", "pe", "ttm", "TTM"]:
            v = pe_data.get(key)
            if v is not None and str(v).replace(".", "").replace("-", "").isdigit():
                pe_val = float(v)
                break

        pb_val = None
        for key in ["市净率", "PB", "pb"]:
            v = pb_data.get(key)
            if v is not None and str(v).replace(".", "").replace("-", "").isdigit():
                pb_val = float(v)
                break

        pe_values.append(pe_val if pe_val else 0)
        pb_values.append(pb_val if pb_val else 0)

    # 如果全为0，说明数据没拉到，生成空图
    if all(v == 0 for v in pe_values + pb_values):
        logger.warning("[analyze] PE/PB 数据全为空，跳过估值图")
        return ""

    date = raw_data.get("date", "unknown")[:10]
    target_dir = output_dir or Path("output") / date
    target_dir.mkdir(parents=True, exist_ok=True)
    chart_path = target_dir / "chart_valuation.png"

    fig, ax = plt.subplots(figsize=(10, 6))

    x = np.arange(len(targets))
    width = 0.35

    bars_pe = ax.bar(x - width / 2, pe_values, width, label="PE (市盈率)",
                     color="#3498db", edgecolor="white")
    bars_pb = ax.bar(x + width / 2, pb_values, width, label="PB (市净率)",
                     color="#e67e22", edgecolor="white")

    # 在柱子上方标数值
    for bar in bars_pe:
        h = bar.get_height()
        if h > 0:
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.3, f"{h:.1f}",
                    ha="center", va="bottom", fontsize=8, color="#3498db")
    for bar in bars_pb:
        h = bar.get_height()
        if h > 0:
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.3, f"{h:.1f}",
                    ha="center", va="bottom", fontsize=8, color="#e67e22")

    ax.set_title(f"主要指数 PE / PB 估值 ({date})", fontsize=14, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(targets)
    ax.legend(framealpha=0.9)
    ax.grid(True, alpha=0.2, axis="y")
    plt.tight_layout()
    plt.savefig(chart_path, dpi=150, bbox_inches="tight")
    plt.close()

    logger.info(f"[analyze] 估值图 → {chart_path}")
    return str(chart_path)


# ═══════════════════════════════════════════
# 分析主节点（LangGraph Node 2）
# ═══════════════════════════════════════════

def analyze_node(state: AgentState) -> dict:
    """
    Node 2：多市场全景分析 + 双图表生成。

    工作流程：
    1. 检测 raw_data 是否有效
    2. 并行生成两张图（对比图 + 估值图）
    3. 拼全景 prompt 发给 DeepSeek
    4. 打包 analysis 返回
    """
    logger.info("[analyze] ===== 多市场分析开始 =====")

    raw = state.raw_data
    if not raw:
        logger.warning("[analyze] 无 raw_data，跳过")
        return {"analysis": {"report": {}, "chart_comparison": "", "chart_valuation": ""}}

    a_shares = raw.get("a_shares", {})
    us_indices = raw.get("us_indices", {})
    valuation = raw.get("valuation", {})

    # 同时生成两张图（matplotlib 不是线程安全的，顺序执行）
    chart_comparison = _generate_comparison_chart(raw)
    chart_valuation = _generate_valuation_chart(raw)

    # ─── 拼 prompt ───
    prompt_parts = ["请分析以下市场数据并生成JSON复盘报告：\n"]

    # A股部分
    prompt_parts.append("## A股指数行情")
    for name in ["上证指数", "深证成指", "创业板指", "科创50"]:
        d = a_shares.get(name, {})
        if d and "error" not in d:
            prompt_parts.append(
                f"- {name}：收 {d.get('close')}，"
                f"涨跌 {d.get('change_pct', '?')}%，"
                f"成交量 {d.get('volume', '?')}"
            )
        else:
            prompt_parts.append(f"- {name}：数据缺失")

    # 美股部分
    prompt_parts.append("\n## 美股指数")
    for name in ["纳斯达克", "标普500"]:
        d = us_indices.get(name, {})
        if d and "error" not in d:
            prompt_parts.append(
                f"- {name}：收 {d.get('close')}，涨跌 {d.get('change_pct', '?')}%"
            )
        else:
            prompt_parts.append(f"- {name}：数据缺失")

    # PE/PB 估值
    prompt_parts.append("\n## PE/PB 估值")
    for name in ["上证指数", "深证成指", "创业板指", "科创50"]:
        pe_raw = valuation.get(f"{name}_PE", {})
        pb_raw = valuation.get(f"{name}_PB", {})
        prompt_parts.append(f"- {name}：PE={json.dumps(pe_raw, ensure_ascii=False, default=str)}，PB={json.dumps(pb_raw, ensure_ascii=False, default=str)}")

    prompt = "\n".join(prompt_parts)

    # 调 DeepSeek
    try:
        response = chat(prompt, system=ANALYSIS_SYSTEM_PROMPT, json_mode=True)
        report = json.loads(response)
        logger.info(f"[analyze] 分析完成 | {report.get('overview', '')}")
    except Exception as e:
        logger.error(f"[analyze] DeepSeek 失败: {e}")
        report = {"error": str(e)}

    return {
        "analysis": {
            "report": report,
            "chart_comparison": chart_comparison,
            "chart_valuation": chart_valuation,
        }
    }
