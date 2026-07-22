"""投资助手 Agent 系统 — 入口"""

import logging

from dotenv import load_dotenv

from src.agents.models import AgentState
from src.graph import build_graph

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    logger.info("========== 投资助手 Agent 启动 ==========")

    graph = build_graph()
    initial_state = AgentState()
    result = graph.invoke(initial_state)

    logger.info("========== 全链路完成 ==========")
    logger.info(f"最终 State: raw_data={bool(result.get('raw_data'))}, "
                f"analysis={bool(result.get('analysis'))}, "
                f"draft={len(result.get('draft', '') or '')}字, "
                f"publish={result.get('publish_result')}")


if __name__ == "__main__":
    main()
