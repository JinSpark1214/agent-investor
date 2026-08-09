# 投资助手 Agent 系统

> 面试版 v1 验收：2026-07-31｜Docker 本机验收：2026-08-07

基于 LangGraph 的四节点投资复盘工作流，用于演示多源数据接入、数据质量校验、大模型调用、失败边界和可重复测试。

收盘后拉取 A 股 4 个指数、美股 2 个指数和 A 股 PE/PB 估值 → 校验指数身份、字段、缺失值和交易日 → DeepSeek 分析 → 生成图表与文案 → 本地存档，可选飞书推送。

## 已实现

- LangGraph：collect → analyze → content → publish
- AkShare：A 股和美股指数行情
- 中证指数和国证指数官方估值数据
- 统一估值字段和指数代码校验，拒绝代理指数冒充原指数
- `complete / incomplete / error` 数据状态
- 四个目标全部完整且同一交易日才允许跨指数估值比较
- DeepSeek 分析和内容生成
- 提示词约束加代码兜底，防止无数据支持的估值判断
- matplotlib 无界面图表
- 飞书文字、图片推送与本地存档
- `success / partial / failed` 最终运行状态
- 36 个离线自动测试和 Ruff 检查
- Docker 镜像与 Compose 启动方式，包含 Linux 无界面绘图和中文字体

## 数据流和失败边界

```mermaid
flowchart LR
    A["A股/美股行情<br/>中证/国证官方估值"] --> B["collect<br/>采集并统一字段"]
    B --> C{"估值完整且同日？"}
    C -- "是" --> D["analyze<br/>行情+估值分析"]
    C -- "否" --> E["analyze<br/>保留行情，阻止估值结论"]
    D --> F["content<br/>生成文案并检查越界句"]
    E --> F
    F --> G["publish<br/>本地存档/可选飞书"]
    G --> H["success / partial / failed"]
```

关键原则：数据缺失时停止相关结论，不一定停止整个系统。

## 最新验收结果

2026-07-31 进行了一次真实数据、真实 DeepSeek、仅本地存档的统一入口运行：

- A 股 4/4，美股 2/2；
- 估值 3/4，估值结论 `blocked`；
- 对比图、DeepSeek 分析、文案和本地存档成功；
- 估值图按规则跳过，最终状态为 `partial`；
- 输出未检出 API Key、Token 或飞书密钥特征。

详细证据见 [`docs/演示证据/2026-07-31-面试版v1验收.md`](docs/演示证据/2026-07-31-面试版v1验收.md)。

## 当前边界

- 科创 50 在 2026-07-31 的中证每日估值列表中缺少同日 PB，实际运行因此阻止完整估值结论。
- 外部行情网站和 DeepSeek 可能超时或变更字段，普通测试因此使用 Mock。
- Docker 镜像已在本机 Linux x86_64 环境完成构建、测试、Ruff和真实运行验收；尚未部署到远程服务器。
- CI、定时任务和重复发布保护尚未完成。

可以表述为“已完成本机Docker容器化与运行验收”；不声称“已部署到远程服务器”“已定时自动运行”或未经核验的报告数量。

## 技术栈

已使用：LangGraph · DeepSeek · AkShare · Requests · matplotlib · Pydantic · pytest · Ruff · Docker

计划补齐：运行编号与故障摘要 · 定时任务 · CI

## 快速开始

```bash
python -m venv .venv
python -m pip install -r requirements.txt
cp .env.example .env
python -m src.main
```

Windows PowerShell 中可以用 `Copy-Item .env.example .env` 复制配置。`DEEPSEEK_API_KEY` 必填；飞书配置可选，`FEISHU_CHAT_ID` 留空时只保存到本地。

## Docker 运行

先复制并填写配置；`.env` 只保存在本机，不会进入镜像：

```powershell
Copy-Item .env.example .env
docker compose build
docker compose run --rm agent-investor
```

项目输出会通过目录挂载保存在宿主机的 `output/`。普通离线测试也可以在相同镜像中运行：

```powershell
docker compose run --rm agent-investor python -m pytest -q
docker compose run --rm agent-investor python -m ruff check src tests
```

Docker Desktop 必须处于运行状态。镜像内使用 Python 3.12、无界面绘图后端 `Agg` 和 Noto CJK 中文字体；Compose 只在运行时读取 `.env`，不会把密钥复制进镜像。

2026-08-07 验收结果：镜像构建成功，容器内36项测试和Ruff通过，真实行情与DeepSeek链路完成一次仅本地存档运行，中文图表正常。详见 [`docs/演示证据/2026-08-07-Docker运行验收.md`](docs/演示证据/2026-08-07-Docker运行验收.md)。

## 项目结构

```text
src/
  main.py              # 入口和最终运行摘要
  graph.py             # LangGraph 四节点流程
  valuation.py         # 统一估值记录和数据状态
  valuation_quality.py # 完整性和同日口径检查
  run_summary.py       # success / partial / failed
  agents/
    collector.py       # Node 1：数据采集
    analyzer.py        # Node 2：分析与图表
    content.py         # Node 3：文案与越界检查
    publisher.py       # Node 4：本地存档与飞书
tests/                 # 离线固定样本和全链路测试
output/                # 运行输出，不提交
Dockerfile             # Python 3.12、依赖和中文字体镜像
compose.yaml           # 环境变量与 output 目录挂载
.dockerignore          # 阻止密钥、缓存和本地输出进入镜像
```

## 项目表达边界

这是 AI 协作开发项目。AI 负责复杂代码生成和修改建议；用户负责需求拆解、运行、数据核验、报错分类、修改决策和最终验收。当前仍在补部署和独立维护能力。

本项目输出用于技术演示和每日复盘，不构成投资建议。
