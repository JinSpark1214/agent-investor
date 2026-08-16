# 私人投资研究助手 Agent 系统

> 面试版 v1 验收：2026-07-31｜Docker 本机验收：2026-08-07

基于 LangGraph 的四节点私人投资研究工作流，用于演示多源数据接入、数据质量校验、大模型调用、失败边界和可重复测试。

收盘后拉取 A 股 5 个指数、美股 2 个指数和 A 股 PE/PB 估值 → 校验指数身份、字段、缺失值和交易日 → DeepSeek 生成客观研究底稿 → 生成私人投资研究汇报与图表 → 本地存档，可选飞书推送。

## 已实现

- LangGraph：collect → analyze → content → publish
- AkShare：A 股和美股指数行情
- 中证指数和国证指数官方估值数据
- 统一估值字段和指数代码校验，拒绝代理指数冒充原指数
- 单条估值使用 `complete / incomplete / error` 数据状态
- 估值比较使用 `ready / limited / blocked` 质量状态：五个目标同日完整为 `ready`，至少两个目标同日完整时可做明确披露范围的 `limited` 比较，日期不一致或可比目标不足时为 `blocked`
- DeepSeek 客观市场研究底稿和私人投资研究汇报
- 提示词约束加代码兜底，防止无数据支持的估值判断
- matplotlib 无界面图表
- 飞书文字、图片推送与本地存档
- `success / partial / failed` 最终运行状态
- 47 个离线自动测试和 Ruff 检查
- Docker 镜像与 Compose 启动方式，包含 Linux 无界面绘图和中文字体

## 数据流和失败边界

```mermaid
flowchart LR
    A["A股/美股行情<br/>中证/国证官方估值"] --> B["collect<br/>采集并统一字段"]
    B --> C{"同日完整目标数"}
    C -- "5个" --> D["ready<br/>完整估值比较"]
    C -- "2至4个" --> E["limited<br/>限定范围比较并披露排除项"]
    C -- "不足2个或日期不一致" --> I["blocked<br/>阻止估值结论"]
    D --> F["content<br/>生成私人汇报并检查越界句"]
    E --> F
    I --> F
    F --> G["publish<br/>本地存档/可选飞书"]
    G --> H["success / partial / failed"]
```

关键原则：数据缺失时停止相关结论，不一定停止整个系统。

## 最新验收结果

2026-07-31 进行了一次真实数据、真实 DeepSeek、仅本地存档的统一入口运行（当时版本的历史基线）：

- A 股 4/4，美股 2/2；
- 估值 3/4，估值结论 `blocked`；
- 对比图、DeepSeek 分析、文案和本地存档成功；
- 估值图按规则跳过，最终状态为 `partial`；
- 输出未检出 API Key、Token 或飞书密钥特征。

详细证据见 [`docs/演示证据/2026-07-31-面试版v1验收.md`](docs/演示证据/2026-07-31-面试版v1验收.md)。

2026-08-10 对当前版本重新验证：Docker 中42项离线测试、Ruff规则检查和格式检查全部通过；官方估值实测为4/5，`上证指数/沪深300/深证成指/创业板指` 同属 2026-08-07，质量状态为 `limited`，科创50因缺少同日 PB 被明确排除。

## 当前边界

- 科创 50 在中证每日估值列表中缺少同日 PB；当前系统保留其行情，并将其明确排除在当日 PE/PB 比较之外，不使用旧值或代理指数补齐。
- 沪深300已同时接入行情与中证官方估值；当前目标口径为 A 股行情5个、估值5个，2026-08-10 官方估值实测为4/5、质量状态 `limited`。
- 外部行情网站和 DeepSeek 可能超时或变更字段，普通测试因此使用 Mock。
- Docker 镜像已在本机 Linux x86_64 环境完成构建、测试、Ruff和真实运行验收；尚未部署到远程服务器。
- CI、定时任务和重复发布保护尚未完成。
- 当前 V0 尚未接入私人持仓、ETF 候选池、欧易代币化美股或加密货币数据；报告必须明确披露这些边界，不能生成个性化买卖结论。
- 短期、中期和长期研究栏目在证据不足时会降级为“数据不足，继续观察”；候选筛选、仓位限制和量化信号将在后续小版本中实现。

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

2026-08-07 验收结果：镜像构建成功，容器内当时的36项测试和Ruff通过，真实行情与DeepSeek链路完成一次仅本地存档运行，中文图表正常。详见 [`docs/演示证据/2026-08-07-Docker运行验收.md`](docs/演示证据/2026-08-07-Docker运行验收.md)。当前版本已扩展为47项离线测试。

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
    content.py         # Node 3：私人汇报与越界检查
    publisher.py       # Node 4：本地存档与飞书
tests/                 # 离线固定样本和全链路测试
output/                # 运行输出，不提交
Dockerfile             # Python 3.12、依赖和中文字体镜像
compose.yaml           # 环境变量与 output 目录挂载
.dockerignore          # 阻止密钥、缓存和本地输出进入镜像
```

## 项目表达边界

这是 AI 协作开发项目。AI 负责复杂代码生成和修改建议；用户负责需求拆解、运行、数据核验、报错分类、修改决策和最终验收。当前仍在补部署和独立维护能力。

本项目输出用于个人投资研究、技术演示和可重复实验，不构成投资建议，不承诺收益，也不会自动连接真实资金下单。
