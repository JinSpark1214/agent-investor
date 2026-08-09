"""
投资助手 Agent 系统 — 程序入口。

启动后自动执行全链路：
collect → analyze → content → publish
"""

import logging

from dotenv import load_dotenv  # 读取 .env 文件中的环境变量

from src.agents.models import AgentState  # 数据容器
from src.graph import build_graph  # 图构建函数
from src.run_summary import summarize_run  # 最终运行状态

# 1. 加载 .env 文件（DEEPSEEK_API_KEY、FEISHU_APP_ID 等）
load_dotenv()

# 2. 配置日志格式
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """主函数：构建图 → 创建初始状态 → 执行全链路"""
    logger.info("========== 投资助手 Agent 启动 ==========")

    # 构建 LangGraph 图（4 个节点串联）
    graph = build_graph()

    # 创建初始状态（所有字段都是 None，等各节点填充）
    initial_state = AgentState()

    # 执行全链路：自动按 collect→analyze→content→publish 顺序跑
    result = graph.invoke(initial_state)

    # 打印最终结果摘要
    run_summary = summarize_run(result)
    logger.info(f"========== 全链路结束 | 状态={run_summary['status']} ==========")
    analysis = result.get("analysis") or {}

    logger.info(
        f"最终 State: "
        f"A股{run_summary['a_share_ok']}/{run_summary['a_share_target_count']}, "
        f"美股{run_summary['us_index_ok']}/{run_summary['us_index_target_count']}, "
        f"估值结论={run_summary['valuation_status']}, "
        f"draft={len(result.get('draft', '') or '')}字, "
        f"对比图={bool(analysis.get('chart_comparison'))}, "
        f"估值图={bool(analysis.get('chart_valuation'))}, "
        f"发布={result.get('publish_result')}"
    )
    if run_summary["issues"]:
        logger.warning(f"本次运行问题: {'；'.join(run_summary['issues'])}")


# Python 惯例：只有直接运行这个文件时才执行 main()
# 如果被 import 则不执行（方便测试）
if __name__ == "__main__":
    main()
