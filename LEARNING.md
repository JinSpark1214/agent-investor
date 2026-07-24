# agent-investor 学习笔记

> 7/22 搭建 → 7/24 bug 修复 + 术语贯通

---

## 一、整体框架（用你自己的话讲）

### 这个项目是一条 4 人流水线

```
搬运工(collect) → 分析师(analyze) → 文案(content) → 发布(publish)
     ↓                 ↓                ↓              ↓
  akshare拉数据    画图+调AI分析    AI改写口吻     飞书推送+存档
```

**传送带 = LangGraph**，负责让工人按顺序干活、数据自动传给下一个。
**箱子 = AgentState**，数据在工人之间传递的容器。
**安检门 = Pydantic**，检查箱子里塞的东西格式对不对。
**质检员 = pytest**，改完代码自动跑检查。

### 数据流

```
collect → raw_data {"date", "open", "close", "history", ...}
analyze → analysis {"report": {...}, "chart_path": "output/.../chart.png"}
content → draft "今天上证缩量上涨..."
publish → publish_result {"feishu": "ok", "archive": "output/..."}
```

### 错误处理

每个调外部接口的地方都有 `try...except` 兜底。AI 崩了不会炸掉整条线——记录日志、返回错误标记、下游跳过、继续往下走。这叫**优雅降级**。

---

## 二、术语白话对照

| 术语 | 一句话 | 你的项目里 |
|:--|:--|:--|
| **LangGraph** | 流水线传送带，管理工人干活顺序 | `graph.py` — 4节点5条边 |
| **Pydantic** | 箱子入口的安检门，格式不对当场拦住 | `AgentState` — 4字段类型检查 |
| **AgentState** | 传送带上的箱子 | 4节点之间的数据容器 |
| **pytest** | 质检员，跑测试看有没有搞坏 | `tests/` — 3个全绿 |
| **matplotlib** | 自动画图的人，数字变折线图 | `_generate_chart` — 5日走势 |
| **akshare** | 金融数据搬运工（不是数据库！） | `ak.stock_zh_index_daily()` |
| **Docker** | 搬家打包箱，整个项目带走就能跑 | 还没用到（8/4~8/5） |
| **LLM 调用** | 让AI干活——设身份+给任务+定格式 | DeepSeek，兼容OpenAI接口 |
| **System Prompt** | 给AI的身份卡和行为规则 | analyzer当分析师，content当博主 |
| **JSON** | 程序间通用的数据翻译格式 | loads()翻译进来，dumps()翻译出去 |

---

## 三、面试模拟（7/24 已过）

### Q：这个项目做了什么？
> 收盘后自动拉上证指数 → 画走势图 + DeepSeek分析 → 生成小红书文案 → 推送到飞书。全链路自动化。

### Q：AI 崩了怎么办？
> 崩不了。每个调AI的地方都写了 try-except 兜底，崩了记日志不打仗，下游看到错误标记跳过。图表照画，只是不发文案。

### Q：你自己写的 vs 现成工具？
> 框架设计、节点分工、数据流我定的。代码借助AI辅助但每行都读过。比如图表生成那个bug是我自己发现自己改的。

### Q：LLM 调用的三点关键？
> ① system prompt 定身份 ② prompt 给任务 ③ json_mode 控制输出格式。DeepSeek和OpenAI接口一样，换模型只改URL。

---

## 四、今天踩过并修掉的 bug

`analyzer.py` 的 `analyze_node` 里：`_generate_chart` 写好了但没被调用，`chart_path` 硬编码成 `2026-07-22`。

**修法：** 在 return 前加一行 `chart_path = _generate_chart(raw)`。

修完 pytest 3 passed 全绿。

---

## 五、还需补的

- [ ] README 架构图（mermaid）
- [ ] 图表标题动态显示日期（"上证指数走势 (2026-07-24)"）
- [ ] Docker 部署
- [ ] .env 和 git 的概念还没过
- [ ] SQL 还没开始
