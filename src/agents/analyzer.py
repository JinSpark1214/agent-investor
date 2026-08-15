"""Node 2: LLM 市场分析 + 双图表生成（A股美股对比 & PE/PB估值）"""

import json
import logging
from datetime import date, datetime
from pathlib import Path

import matplotlib
import matplotlib.dates as mdates
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

# 自动运行只保存图片，固定使用不需要桌面窗口的绘图后端。
matplotlib.use("Agg")

from ..valuation import TARGET_INDICES
from ..valuation_guard import (
    limited_valuation_notice,
    remove_excluded_target_valuation_claims,
)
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

# ─── 系统提示词：私人市场研究底稿 ───
ANALYSIS_SYSTEM_PROMPT = """你是为单一用户服务的每日市场研究分析助手。

⸻ 你的职责 ⸻
- 使用输入数据生成客观研究底稿，内容必须克制、可追溯
- 这份底稿会交给下游私人汇报模块，不是面向公众发布的内容
- 你不负责直接生成买卖指令，也不能补写输入中不存在的数据

⸻ 怎么分析 ⸻
- 数据摆在前面，结论放在后面，不渲染情绪
- A股5个指数逐个分析（上证/沪深300/深证/创业板/科创50），每个两句话：涨跌 + 成交量信号
- 美股2大指数简评（纳指/标普），一句带过涨跌
- 横向对比：A股自身分化方向（大票 vs 小票 vs 科技），A股 vs 美股的方向是否同频
- PE/PB估值面：只能比较输入明确列出的同日完整指数；不得评价被排除的指数
- 风险提示：今天有没有值得警惕的信号（放量跌、分化极端、估值异常等）

⸻ 输出格式 ⸻
严格JSON，字段含义：
- overview: 一句话全景概括（30字以内）
- a_shares: A股5指数逐个复盘，key为指数名
  （"上证指数"/"沪深300"/"深证成指"/"创业板指"/"科创50"），value为两句话
- us_note: 美股一句话简评
- cross_compare: A股分化 + 中美对比（100字以内）
- valuation_note: PE/PB估值面分析（80字以内）
- risk: 风险提示（如无明显风险写"无"）

只输出JSON，不要其他文字。"""

VALUATION_TARGETS = tuple(TARGET_INDICES)
BLOCKED_VALUATION_NOTE = "估值数据不完整，本次未生成估值结论"


def _comparable_valuation_records(valuation: dict) -> dict[str, dict] | None:
    """只返回质量摘要明确允许参与同日比较的记录。"""
    quality = valuation.get("quality", {})
    if quality.get("can_generate_conclusion") is not True:
        return None

    comparable_targets = quality.get("comparable_targets")
    if not isinstance(comparable_targets, list) or len(comparable_targets) < 2:
        return None

    results = valuation.get("results", {})
    complete_records: dict[str, dict] = {}
    for name in comparable_targets:
        if name not in TARGET_INDICES:
            return None
        result = results.get(name, {})
        record = result.get("record")
        if result.get("status") != "complete" or not isinstance(record, dict):
            return None
        complete_records[name] = record

    return complete_records


def _parse_history_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value).strip()).date()


def _align_comparison_series(
    all_series: list[tuple[str, list[dict], str]],
):
    """按真实日期排序，并让所有曲线使用同一个基准日。"""
    date_maps = []
    for name, history, color in all_series:
        date_map = {}
        for point in history:
            try:
                trade_date = _parse_history_date(point["date"])
                date_map[trade_date] = float(point["close"])
            except (KeyError, TypeError, ValueError):
                continue
        if date_map:
            date_maps.append((name, date_map, color))

    if not date_maps:
        return None

    common_dates = set.intersection(*(set(date_map) for _, date_map, _ in date_maps))
    if not common_dates:
        return None

    base_date = min(common_dates)
    prepared_series = []
    for name, date_map, color in date_maps:
        dates = sorted(trade_date for trade_date in date_map if trade_date >= base_date)
        base_close = date_map[base_date] or 1
        normalized = [date_map[trade_date] / base_close * 100 for trade_date in dates]
        prepared_series.append((name, dates, normalized, color))

    return base_date, prepared_series


# ═══════════════════════════════════════════
# 图表1：A股 + 美股对比走势（归一化，base=100）
# ═══════════════════════════════════════════


def _generate_comparison_chart(raw_data: dict, output_dir: Path | None = None) -> str:
    """
    画 A股5指数 + 美股2指数 的归一化走势对比图。

    思路：不同指数点位差几个数量级（上证3000 vs 纳指20000），
    直接放一起没法看。所以归一化——以5日第一天为基准100，
    后面的点都折算成相对变化，只看趋势方向不看绝对点数。
    """
    a_shares = raw_data.get("a_shares", {})
    us_indices = raw_data.get("us_indices", {})

    # 收集所有有效指数的 history
    all_series: list[tuple[str, list[dict], str]] = []
    #                 名称      日期+收盘  颜色

    colors_a = {
        "上证指数": "#e74c3c",
        "沪深300": "#c0392b",
        "深证成指": "#e67e22",
        "创业板指": "#3498db",
        "科创50": "#9b59b6",
    }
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

    aligned_series = _align_comparison_series(all_series)
    if aligned_series is None:
        logger.warning("[analyze] 指数没有共同交易日，跳过对比图")
        return ""
    base_date, prepared_series = aligned_series

    # 确定输出路径
    date = raw_data.get("date", "unknown")[:10]
    target_dir = output_dir or Path("output") / date
    target_dir.mkdir(parents=True, exist_ok=True)
    chart_path = target_dir / "chart_comparison.png"

    fig, ax = plt.subplots(figsize=(12, 6))

    for name, dates, normalized, color in prepared_series:
        ax.plot(dates, normalized, marker="o", linewidth=2, color=color, label=name)

    ax.axhline(y=100, color="#ccc", linestyle="--", linewidth=0.8)
    ax.set_title(
        f"指数走势对比 · 共同基准日 {base_date.isoformat()}=100（截至{date}）",
        fontsize=14,
        fontweight="bold",
    )
    ax.set_xlabel("日期")
    ax.set_ylabel("归一化走势（共同基准日=100）")
    ax.legend(loc="best", framealpha=0.9)
    ax.grid(True, alpha=0.3)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    fig.autofmt_xdate(rotation=30)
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
    画当前同日可比指数的 PE / PB 分组柱状图。

    左边一组柱子 = PE（市盈率），右边一组 = PB（市净率），
    每根柱子只对应质量摘要允许进入比较范围的指数。
    """
    valuation = raw_data.get("valuation", {})
    records = _comparable_valuation_records(valuation)
    if records is None:
        quality = valuation.get("quality", {})
        issues = quality.get("issues", ["估值状态或记录不完整"])
        logger.warning(f"[analyze] 没有安全的同日估值比较范围，跳过估值图: {issues}")
        return ""

    targets = list(records)
    try:
        pe_values = [float(records[name]["pe_ttm"]) for name in targets]
        pb_values = [float(records[name]["pb"]) for name in targets]
    except (KeyError, TypeError, ValueError) as exc:
        logger.warning(f"[analyze] 统一估值字段无效，跳过估值图: {exc}")
        return ""

    quality = valuation.get("quality", {})
    date = str(quality.get("comparison_date") or raw_data.get("date", "unknown"))[:10]
    target_dir = output_dir or Path("output") / date
    target_dir.mkdir(parents=True, exist_ok=True)
    chart_path = target_dir / "chart_valuation.png"

    fig, ax = plt.subplots(figsize=(10, 6))

    x = np.arange(len(targets))
    width = 0.35

    bars_pe = ax.bar(
        x - width / 2, pe_values, width, label="PE (市盈率)", color="#3498db", edgecolor="white"
    )
    bars_pb = ax.bar(
        x + width / 2, pb_values, width, label="PB (市净率)", color="#e67e22", edgecolor="white"
    )

    # 在柱子上方标数值
    for bar in bars_pe:
        h = bar.get_height()
        if h > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + 0.3,
                f"{h:.1f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color="#3498db",
            )
    for bar in bars_pb:
        h = bar.get_height()
        if h > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + 0.3,
                f"{h:.1f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color="#e67e22",
            )

    scope_label = "限定范围" if quality.get("conclusion_status") == "limited" else "完整范围"
    ax.set_title(
        f"主要指数 PE / PB 估值 · {scope_label} ({date})",
        fontsize=14,
        fontweight="bold",
    )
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
    valuation_records = _comparable_valuation_records(valuation)
    valuation_quality = valuation.get("quality", {})
    valuation_status = valuation_quality.get("conclusion_status")

    # 同时生成两张图（matplotlib 不是线程安全的，顺序执行）
    chart_comparison = _generate_comparison_chart(raw)
    chart_valuation = _generate_valuation_chart(raw)

    # ─── 拼 prompt ───
    prompt_parts = ["请分析以下市场数据并生成JSON复盘报告：\n"]

    # A股部分
    prompt_parts.append("## A股指数行情")
    for name in VALUATION_TARGETS:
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
            prompt_parts.append(f"- {name}：收 {d.get('close')}，涨跌 {d.get('change_pct', '?')}%")
        else:
            prompt_parts.append(f"- {name}：数据缺失")

    # PE/PB 估值
    prompt_parts.append("\n## PE/PB 估值")
    if valuation_records is None:
        issues = valuation_quality.get("issues") or ["估值状态或记录不完整"]
        issues_text = "；".join(str(issue) for issue in issues)
        prompt_parts.append("- 状态：数据不完整，禁止生成估值结论")
        prompt_parts.append(f"- 原因：{issues_text}")
    else:
        if valuation_status == "limited":
            excluded = valuation_quality.get("excluded_targets") or []
            prompt_parts.append("- 状态：只能在限定范围内生成估值比较")
            prompt_parts.append(f"- 允许比较：{'、'.join(valuation_records)}")
            prompt_parts.append(f"- 禁止评价：{'、'.join(excluded)}")
            prompt_parts.append("- 规则：被排除指数仍可分析行情，但不得判断其估值贵、便宜或合理")
        else:
            prompt_parts.append("- 状态：可以生成完整估值结论")
        for name, record in valuation_records.items():
            prompt_parts.append(
                f"- {name}：PE={record['pe_ttm']}，PB={record['pb']}，"
                f"日期={record['date']}，来源={record['source']}"
            )

    prompt = "\n".join(prompt_parts)

    # 调 DeepSeek
    try:
        response = chat(prompt, system=ANALYSIS_SYSTEM_PROMPT, json_mode=True)
        report = json.loads(response)
        if valuation_records is None:
            report["valuation_note"] = BLOCKED_VALUATION_NOTE
        elif valuation_status == "limited":
            excluded = valuation_quality.get("excluded_targets") or []
            original_note = str(report.get("valuation_note") or "")
            safe_note = remove_excluded_target_valuation_claims(
                original_note,
                excluded,
            )
            notice = limited_valuation_notice(excluded)
            report["valuation_note"] = " ".join(part for part in (safe_note, notice) if part)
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
