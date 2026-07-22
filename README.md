# 投资助手 Agent 系统

基于 LangGraph 构建的多 Agent 系统，覆盖数据采集、LLM 分析、内容生成、多渠道消息推送。

收盘后自动拉取行情 → DeepSeek 分析 → 生成走势图 → 转文案 → 推送飞书+企微。

## 技术栈

LangGraph · DeepSeek · akshare · matplotlib · Pydantic · pytest · ruff · Docker · Tailscale

## 快速开始

```bash
cp .env.example .env   # 填 DeepSeek API Key
pip install -r requirements.txt
python src/main.py
```

## 项目结构

```
src/
  main.py           # 入口
  graph.py          # LangGraph 图定义
  agents/
    models.py       # Pydantic 数据模型
    collector.py    # Node 1: 数据采集
    analyzer.py     # Node 2: 分析 + 图表
    content.py      # Node 3: 内容生成
    publisher.py    # Node 4: 发布
tests/
output/             # 运行输出（gitignore）
docker/
```
