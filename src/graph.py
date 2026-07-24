"""
LangGraph 图定义 — 把 4 个 Node 串成一条流水线。

流程：collect → analyze → content → publish
每个节点处理完自动把结果传给下一个节点。
"""

from langgraph.graph import END, START, StateGraph

from src.agents.analyzer import analyze_node
from src.agents.collector import collect_node
from src.agents.content import content_node
from src.agents.models import AgentState
from src.agents.publisher import publish_node


def build_graph() -> StateGraph:
    """
    构建 4 节点顺序执行图。

    图结构（有向无环图）：
        START
          ↓
       collect  (Node 1: akshare 采集行情)
          ↓
       analyze  (Node 2: DeepSeek 分析 + 画图)
          ↓
       content  (Node 3: 分析 → 小红书文案)
          ↓
       publish  (Node 4: 飞书推送 + 本地存档)
          ↓
         END

    每个箭头 = builder.add_edge(上一个, 下一个)
    数据通过 AgentState 对象在节点间自动传递。
    """
    # 创建状态图，指定数据容器类型为 AgentState
    builder = StateGraph(AgentState)

    # 注册 4 个节点
    builder.add_node("collect", collect_node)  # Node 1: 采数据
    builder.add_node("analyze", analyze_node)  # Node 2: 分析+图表
    builder.add_node("content", content_node)  # Node 3: 写文案
    builder.add_node("publish", publish_node)  # Node 4: 发布

    # 连线：定义执行顺序
    builder.add_edge(START, "collect")  # 从起点到采集
    builder.add_edge("collect", "analyze")  # 采集完→分析
    builder.add_edge("analyze", "content")  # 分析完→写文案
    builder.add_edge("content", "publish")  # 写完→发布
    builder.add_edge("publish", END)  # 发布完→结束

    # 编译成可执行的图对象
    return builder.compile()
