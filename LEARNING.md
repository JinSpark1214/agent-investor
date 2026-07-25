# agent-investor 学习笔记

> 7/22 搭建 → 7/24 bug修复+术语贯通 → 7/25 多市场全景升级

---

## 一、整体框架（用你自己的话讲）

### 这个项目是一条 4 人流水线

```
搬运工(collect) → 分析师(analyze) → 文案(content) → 发布(publish)
     ↓                 ↓                ↓              ↓
  akshare拉多市场    画图+调AI分析     AI写复盘贴    飞书推送+存档
```

**传送带 = LangGraph**，负责让工人按顺序干活、数据自动传给下一个。
**箱子 = AgentState**，数据在工人之间传递的容器。
**安检门 = Pydantic**，检查箱子里塞的东西格式对不对。
**质检员 = pytest**，改完代码自动跑检查。

### 数据流（v2 — 多市场版）

```
collect → raw_data {
    "date": "2026-07-25",
    "a_shares": {上证/深证/创业板/科创50 — 行情+近5日},
    "us_indices": {纳斯达克/标普500 — 收盘+涨跌+近5日},
    "valuation": {各指数PE/PB}
}

analyze → analysis {
    "report": {overview, a_shares, us_note, cross_compare, valuation_note, risk},
    "chart_comparison": "output/日期/chart_comparison.png",  ← 6线归一化对比
    "chart_valuation": "output/日期/chart_valuation.png"      ← PE/PB柱状图
}

content → draft (200字小红书复盘帖)
publish → publish_result {feishu文本, feishu图片, 本地存档}
```

### 核心设计决策

**为什么归一化**：上证3000点、纳指20000点，直接画在一起没法看。归一化以每指数第1天收盘价为基准100，后面算相对变化，只看趋势方向。

**为什么两张图分开**：对比图看"谁涨得多"，估值图看"谁贵谁便宜"——两个完全不同的维度，混一起反而乱。

---

## 二、术语白话对照

| 术语 | 一句话 | 你的项目里 |
|:--|:--|:--|
| **LangGraph** | 流水线传送带 | `graph.py` — 4节点5条边 |
| **Pydantic** | 箱子入口的安检门 | `AgentState` — 4字段类型检查 |
| **AgentState** | 传送带上的箱子 | 4节点之间的数据容器 |
| **pytest** | 质检员 | `tests/` — 3个全绿 |
| **matplotlib** | 自动画图的人 | 双图：归一化走势 + PE/PB柱状 |
| **akshare** | 金融数据搬运工 | 多接口：指数行情 + PE/PB + 美股 |
| **Docker** | 搬家打包箱 | 还没用到（8/4~8/5） |
| **LLM 调用** | 让AI干活 | DeepSeek，兼容OpenAI接口 |
| **System Prompt** | 给AI的身份卡 | analyzer当市场复盘人，content当复盘博主 |
| **JSON** | 程序间通用翻译格式 | loads()翻译进来，dumps()翻译出去 |
| **归一化 (normalize)** | 把不同量级拉平比趋势 | 上证3000和纳指20000没法比，都折算成100起点 |

---

## 三、面试模拟

### Q：这个项目做了什么？
> 收盘后自动拉A股4大指数 + 美股2大指数 → 画两张专业图表 → DeepSeek全景复盘 → 文案输出 + 飞书推送。全链路自动化，端到端。

### Q：为什么做多市场对比？
> 单看上证等于瞎子摸象。A股内部大票/小票/科技方向必须拆开看，美股是外部参照系——中美市场方向是否同频，本身就是一个信号。

### Q：AI 崩了怎么办？
> 每个调外部接口的地方都有 try-except 兜底。akshare 崩了 → 个别指数标 error 继续。DeepSeek 崩了 → 图表照画，只是不发分析文案。

### Q：你自己写的 vs 现成工具？
> 框架设计、多指数采集策略、归一化对比方案、图表布局、prompt 工程设计——这些是我定的。代码借助AI辅助但每行都读过、理解过。

### Q：图表为什么用归一化？
> 上证3000点和纳指20000点画在一张图上是技术事故——两个数量级不同，小的会变成一条贴地直线。归一化把每条线折算成以首日收盘为100的相对走势，只看方向和幅度不看绝对点位。

---

## 四、7/25 改动清单

### collector.py
- 从单指数 → A股4个 + 美股2个 + PE/PB估值
- 新结构：`{"a_shares": {...}, "us_indices": {...}, "valuation": {...}}`
- 每个指数独立 try-except，一个崩不影响别的

### analyzer.py
- 新系统提示词：不叫"空仓女王"，改成专业市场复盘分析人
- 两张图替代原来一张：归一化走势对比 + PE/PB估值柱状
- 输出 JSON 字段变了：overview / a_shares / us_note / cross_compare / valuation_note / risk

### content.py
- 新提示词：小红书复盘博主，有持仓、有判断、带数字
- 适配新的 report JSON 结构

### publisher.py
- 新增图片上传 + 图片消息推送（之前只能发文字）
- 飞书图片流程：先 upload 拿 image_key → 再用 image_key 发消息
- 存档同时保存两张图

### 之前修过的
- ✅ `_generate_chart` bug 已修（原来没被调用）
- ✅ 全项目中文注释
- ✅ pytest 3 passed

---

## 五、还需补的

- [ ] 图表标题动态日期（现在写死的英文标题）
- [ ] Docker 部署（roadmap 8/4~8/5）
- [ ] .env 和 git 概念还没过
- [ ] SQL 还没开始
- [ ] README 架构图（mermaid）
- [ ] test 更新适配新 collector/analyzer 结构
