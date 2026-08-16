# Private Investment Report V0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the public-content-style market recap with a private investment research report while preserving every existing valuation safety guard.

**Architecture:** Keep the existing `collect → analyze → content → publish` graph and `AgentState` unchanged. Adjust the analyzer's role wording, make the content prompt demand a private structured report, and update the publisher title and Markdown archive filename. Use prompt-contract tests and publisher unit tests so the change remains offline and reproducible.

**Tech Stack:** Python 3.12, LangGraph, DeepSeek through the existing OpenAI-compatible client, Pydantic, pytest, Ruff.

## Global Constraints

- V0 may use only the currently available A-share index, U.S. index, and PE/PB valuation inputs.
- Do not add ETF screening, OKX tokenized stocks, cryptocurrency data, portfolio files, databases, or trading execution in V0.
- Do not change `AgentState`, graph node order, JSON report field names, or external dependencies.
- The report must define short term as 1–20 trading days, medium term as 21–120 trading days, and long term as 121 or more trading days.
- Allowed research actions are exactly: `继续观察`, `分批试仓`, `持有观察`, `分批减仓`, `暂时回避`.
- When evidence is insufficient, the prompt must require the exact downgrade phrase `数据不足，继续观察`.
- When portfolio input is absent, the prompt must require `持仓数据尚未接入`; it must not claim that the user is empty or invested.
- Preserve the existing `ready / limited / blocked` valuation behavior and code guards.
- Keep real API keys, Feishu secrets, holdings, and output files out of Git.
- `docs/学习路线.md` is currently an untracked private file: update it locally but never stage it in this plan.
- Every code task follows red → green test-driven development and ends with a focused commit.

---

## File Structure

**Modify:**

- `src/agents/content.py` — owns the final private-report prompt and post-generation valuation guard.
- `src/agents/analyzer.py` — owns the structured market-research JSON prompt.
- `src/agents/publisher.py` — owns the Feishu message wrapper and local report archive.
- `tests/test_content_valuation_guard.py` — verifies the private-report prompt contract and valuation boundaries.
- `tests/test_analyzer.py` — verifies the analyzer remains a private, objective JSON research layer.
- `README.md` — documents the user-facing V0 capability and honest boundaries.
- `docs/学习路线.md` — records the local learning task and result without being staged.

**Create:**

- `tests/test_publisher.py` — verifies the private Feishu title and `report.md` archive name.

**Do not modify:**

- `src/agents/models.py` — V0 has no portfolio state.
- `src/graph.py` — V0 keeps the four-node graph.
- valuation source, adapter, quality, and guard modules — their behavior must remain unchanged.

---

### Task 1: Replace the public content prompt with a private report contract

**Files:**
- Modify: `tests/test_content_valuation_guard.py`
- Modify: `src/agents/content.py:1-37`
- Modify: `src/agents/content.py:70-156`

**Interfaces:**
- Consumes: `AgentState.analysis: dict | None` and existing valuation quality under `AgentState.raw_data`.
- Produces: `content_node(state: AgentState) -> dict` with the unchanged shape `{"draft": str}`.
- Preserves: `_remove_blocked_valuation_claims()` and `_apply_limited_valuation_guard()` behavior.

- [ ] **Step 1: Add a failing private-report prompt-contract test**

Append this test to `tests/test_content_valuation_guard.py`:

```python
def test_private_report_prompt_defines_private_structure(monkeypatch):
    captured: dict[str, str] = {}

    def fake_chat(prompt, system):
        captured["prompt"] = prompt
        captured["system"] = system
        return "固定样本私人汇报"

    monkeypatch.setattr(content_module, "chat", fake_chat)

    result = content_module.content_node(_state(can_generate_conclusion=True))

    assert result["draft"] == "固定样本私人汇报"
    assert "私人投资研究助理" in captured["system"]
    assert "单一用户" in captured["system"]
    assert "持仓数据尚未接入" in captured["system"]
    assert "数据不足，继续观察" in captured["system"]
    assert "短期（未来1～20个交易日）" in captured["system"]
    assert "中期（未来21～120个交易日）" in captured["system"]
    assert "长期（未来121个交易日以上）" in captured["system"]
    assert "继续观察、分批试仓、持有观察、分批减仓、暂时回避" in captured["system"]
    assert "触发条件" in captured["system"]
    assert "失效条件" in captured["system"]
    assert "复盘问题" in captured["system"]
    assert "约800～1200字" in captured["system"]
    assert "生成私人投资研究汇报" in captured["prompt"]
    assert "小红书" not in captured["system"]
    assert "评论区" not in captured["system"]
    assert "财经大V" not in captured["system"]
```

- [ ] **Step 2: Run the focused test and confirm the red state**

Run:

```powershell
python -m pytest tests/test_content_valuation_guard.py::test_private_report_prompt_defines_private_structure -v
```

Expected: FAIL because the current prompt still contains public-content wording and does not contain `私人投资研究助理`.

- [ ] **Step 3: Replace the content role and output contract**

Change the module docstring to:

```python
"""Node 3: 私人汇报 — 把市场分析转成个人投资研究报告"""
```

Replace `CONTENT_SYSTEM_PROMPT` with this exact prompt:

```python
CONTENT_SYSTEM_PROMPT = """你是为单一用户服务的私人投资研究助理。

⸻ 工作目标 ⸻
- 根据输入中的市场数据和研究底稿，帮助用户形成可核验的个人研究记录
- 先说明证据，再给出判断；不写吸引流量、公开发布或引导互动的内容
- 代码计算结果决定数据是否可用，你只能解释已有结果，不能凭空制造信号

⸻ 数据和持仓边界 ⸻
- 当前阶段尚未接入投资组合文件，汇报必须明确写“持仓数据尚未接入”
- 不得把“持仓尚未接入”写成“当前空仓”，也不得虚构持仓、成本或收益
- 使用当前可用数据中的数字，不得补写缺失数据
- 只有估值质量允许时才能判断贵、便宜或合理，且不得评价被排除的指数
- 中长期证据不足时必须写“数据不足，继续观察”，不得强行给出交易结论

⸻ 时间周期与建议动作 ⸻
- 短期（未来1～20个交易日）
- 中期（未来21～120个交易日）
- 长期（未来121个交易日以上）
- 建议动作只能从“继续观察、分批试仓、持有观察、分批减仓、暂时回避”中选择
- 每项建议必须同时说明判断依据、触发条件、主要风险和失效条件

⸻ 固定结构 ⸻
1. 结论摘要
2. 数据质量与持仓状态
3. 市场观察
4. 短期、中期、长期研究判断
5. 风险预警
6. 研究动作、触发条件与失效条件
7. 下一步观察
8. 今日复盘问题
9. 研究边界

⸻ 写作规则 ⸻
- 报告约800～1200字，先摘要、后详情，使用清楚的小标题
- 语气客观、克制，允许表达判断，但必须写明数据依据
- 不荐股、不喊单、不承诺收益，不使用“必涨”“稳赚”“必须买入”等确定性表述
- 结尾只提出一条复盘问题，帮助用户记录自己的判断和交易纪律"""
```

Change the `content_node` docstring to:

```python
"""
Node 3：把结构化市场分析转成私人投资研究汇报。

输入：state.analysis（analyze 节点产出的 JSON 研究底稿）
输出：state.draft（纯文本私人汇报）
"""
```

Replace the beginning and ending of the current user prompt while retaining the existing interpolated market fields and `valuation_rule`. The resulting prompt must be:

```python
prompt = f"""请根据以下市场研究底稿生成私人投资研究汇报：

{overview}

A股各指数：
{chr(10).join(a_parts) if a_parts else "  数据缺失"}

美股：{us_note}

横向对比：{cross}

估值面：{val_note}

估值规则：{valuation_rule}

风险：{risk}

要求：严格使用系统提示词规定的结构；当前持仓数据尚未接入；短期、中期、长期分别判断；每项建议包含依据、触发条件和失效条件；证据不足时明确降级，不得补写输入中不存在的数据。"""
```

Change the start log message to `"[content] 开始生成私人投资研究汇报..."` and the success log message to `"[content] 私人汇报生成完成 | {len(draft)}字"`.

- [ ] **Step 4: Run all content guard tests**

Run:

```powershell
python -m pytest tests/test_content_valuation_guard.py -v
```

Expected: 4 passed. The three existing valuation guard tests must remain green.

- [ ] **Step 5: Run focused Ruff checks**

Run:

```powershell
python -m ruff check src/agents/content.py tests/test_content_valuation_guard.py
python -m ruff format --check src/agents/content.py tests/test_content_valuation_guard.py
```

Expected: both commands exit successfully with no violations.

- [ ] **Step 6: Commit the private content prompt**

```powershell
git add src/agents/content.py tests/test_content_valuation_guard.py
git commit -m "feat: generate private investment research reports"
```

---

### Task 2: Reposition the analyzer as a private research layer

**Files:**
- Modify: `tests/test_analyzer.py:7-12`
- Modify: `tests/test_analyzer.py` (append one test)
- Modify: `src/agents/analyzer.py:46-71`

**Interfaces:**
- Consumes: the existing market and valuation data assembled by `analyze_node`.
- Produces: the unchanged JSON fields `overview`, `a_shares`, `us_note`, `cross_compare`, `valuation_note`, and `risk`.
- Preserves: chart generation, JSON parsing, and valuation-claim cleanup.

- [ ] **Step 1: Add a failing analyzer-role test**

Add `ANALYSIS_SYSTEM_PROMPT` to the existing import list in `tests/test_analyzer.py`, then append:

```python
def test_analysis_prompt_is_private_objective_research_layer():
    assert "单一用户" in ANALYSIS_SYSTEM_PROMPT
    assert "客观研究底稿" in ANALYSIS_SYSTEM_PROMPT
    assert "不负责直接生成买卖指令" in ANALYSIS_SYSTEM_PROMPT
    assert "严格JSON" in ANALYSIS_SYSTEM_PROMPT
    assert "你的读者" not in ANALYSIS_SYSTEM_PROMPT
```

- [ ] **Step 2: Run the focused test and confirm the red state**

Run:

```powershell
python -m pytest tests/test_analyzer.py::test_analysis_prompt_is_private_objective_research_layer -v
```

Expected: FAIL because the current role describes `你的读者` and does not describe a single-user research layer.

- [ ] **Step 3: Replace the analyzer system prompt without changing its JSON contract**

Replace `ANALYSIS_SYSTEM_PROMPT` with:

```python
ANALYSIS_SYSTEM_PROMPT = """你是为单一用户服务的每日市场研究分析助手。

⸻ 你的职责 ⸻
- 使用输入数据生成客观、克制、可追溯的市场研究底稿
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
```

- [ ] **Step 4: Run the analyzer test file**

Run:

```powershell
python -m pytest tests/test_analyzer.py -v
```

Expected: 6 passed, including the five existing chart/alignment tests.

- [ ] **Step 5: Run focused Ruff checks**

```powershell
python -m ruff check src/agents/analyzer.py tests/test_analyzer.py
python -m ruff format --check src/agents/analyzer.py tests/test_analyzer.py
```

Expected: both commands exit successfully.

- [ ] **Step 6: Commit the analyzer positioning change**

```powershell
git add src/agents/analyzer.py tests/test_analyzer.py
git commit -m "refactor: position analysis as private research"
```

---

### Task 3: Rename the Feishu wrapper and Markdown archive

**Files:**
- Create: `tests/test_publisher.py`
- Modify: `src/agents/publisher.py:1-31`
- Modify: `src/agents/publisher.py:107-126`
- Modify: `src/agents/publisher.py:211-240`

**Interfaces:**
- Consumes: `_send_feishu_text(chat_id: str, text: str)` and `_archive(state: AgentState)`.
- Produces: the same status strings and archive-directory path as before.
- Changes: text wrapper becomes `📊 个人投资研究汇报`; Markdown filename becomes `report.md`.

- [ ] **Step 1: Create failing publisher tests**

Create `tests/test_publisher.py` with:

```python
import json
from pathlib import Path

import src.agents.publisher as publisher_module
from src.agents.models import AgentState


class _SuccessfulResponse:
    def json(self):
        return {"code": 0}


def test_send_feishu_text_uses_private_report_title(monkeypatch):
    captured: dict = {}

    monkeypatch.setattr(publisher_module, "_get_feishu_token", lambda: "fake-token")

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["json"] = kwargs["json"]
        return _SuccessfulResponse()

    monkeypatch.setattr(publisher_module.requests, "post", fake_post)

    status = publisher_module._send_feishu_text("fake-chat", "测试报告")

    assert status == "ok"
    message = json.loads(captured["json"]["content"])
    assert message["text"] == "📊 个人投资研究汇报\n\n测试报告"


def test_archive_writes_report_markdown(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    state = AgentState(raw_data={}, analysis={}, draft="# 私人投资研究汇报")

    archive_path = Path(publisher_module._archive(state))

    assert (archive_path / "report.md").read_text(encoding="utf-8") == (
        "# 私人投资研究汇报"
    )
    assert not (archive_path / "draft.md").exists()
```

- [ ] **Step 2: Run the publisher tests and confirm the red state**

Run:

```powershell
python -m pytest tests/test_publisher.py -v
```

Expected: 2 failed. The first failure shows the old `📊 每日复盘` title; the second shows that `report.md` was not created.

- [ ] **Step 3: Make the minimal publisher changes**

Apply these exact text changes in `src/agents/publisher.py`:

```python
"""Node 4: 发布 — 私人研究汇报飞书推送（文字+图片） + 本地存档"""
```

In `publish_node`'s docstring, change the archive list to:

```text
存档：raw_data.json + analysis.json + report.md + 两张图
```

In `_send_feishu_text`, change only the wrapper value to:

```python
"content": json.dumps({"text": f"📊 个人投资研究汇报\n\n{text}"}),
```

In `_archive`'s docstring, replace the Markdown entry with:

```text
report.md           — 私人投资研究汇报
```

Replace the Markdown write target with:

```python
with open(out_dir / "report.md", "w", encoding="utf-8") as f:
    f.write(draft)
```

- [ ] **Step 4: Run the publisher tests**

```powershell
python -m pytest tests/test_publisher.py -v
```

Expected: 2 passed.

- [ ] **Step 5: Run the integration and run-summary regression tests**

```powershell
python -m pytest tests/test_graph_integration.py tests/test_run_summary.py -v
```

Expected: 5 passed. The internal state field remains `draft`, so these tests require no semantic changes.

- [ ] **Step 6: Run focused Ruff checks**

```powershell
python -m ruff check src/agents/publisher.py tests/test_publisher.py
python -m ruff format --check src/agents/publisher.py tests/test_publisher.py
```

Expected: both commands exit successfully.

- [ ] **Step 7: Commit the publishing changes**

```powershell
git add src/agents/publisher.py tests/test_publisher.py
git commit -m "feat: publish private research reports"
```

---

### Task 4: Update honest project documentation and run the full quality gate

**Files:**
- Modify: `README.md`
- Modify locally only: `docs/学习路线.md`

**Interfaces:**
- Consumes: the tested behavior from Tasks 1–3.
- Produces: user-facing documentation that distinguishes V0 from unimplemented portfolio and quantitative features.
- Git boundary: only `README.md` is staged; `docs/学习路线.md` remains untracked and private.

- [ ] **Step 1: Run the complete automated test suite before documenting success**

```powershell
python -m pytest -q
```

Expected: 46 passed. Do not update the README test count if this command does not pass.

- [ ] **Step 2: Run the complete Ruff quality gate**

```powershell
python -m ruff check src tests
python -m ruff format --check src tests
```

Expected: both commands exit successfully.

- [ ] **Step 3: Update the README product wording**

Make these exact documentation changes:

1. Change the title to:

```markdown
# 私人投资研究助手 Agent 系统
```

2. Replace the opening two paragraphs with:

```markdown
基于 LangGraph 的四节点私人投资研究工作流，用于演示多源数据接入、数据质量校验、大模型调用、失败边界和可重复测试。

收盘后拉取 A 股 5 个指数、美股 2 个指数和 A 股 PE/PB 估值 → 校验指数身份、字段、缺失值和交易日 → DeepSeek 生成客观研究底稿 → 生成私人投资研究汇报与图表 → 本地存档，可选飞书推送。
```

3. In `已实现`, replace `DeepSeek 分析和内容生成` with:

```markdown
- DeepSeek 客观市场研究底稿和私人投资研究汇报
```

4. Change the test-count bullet from 42 to 46.

5. In the Mermaid graph, replace `生成文案并检查越界句` with `生成私人汇报并检查越界句`.

6. Add these bullets at the end of `当前边界`:

```markdown
- 当前 V0 尚未接入私人持仓、ETF 候选池、欧易代币化美股或加密货币数据；报告必须明确披露这些边界，不能生成个性化买卖结论。
- 短期、中期和长期研究栏目在证据不足时会降级为“数据不足，继续观察”；候选筛选、仓位限制和量化信号将在后续小版本中实现。
```

7. In the project tree, change the `content.py` comment to `私人汇报与越界检查`.

8. Replace the last sentence with:

```markdown
本项目输出用于个人投资研究、技术演示和可重复实验，不构成投资建议，不承诺收益，也不会自动连接真实资金下单。
```

- [ ] **Step 4: Update the private learning route locally**

In `docs/学习路线.md`, make these local-only changes:

1. Change `当前定位` to:

```markdown
> 当前定位：私人投资研究工具，同时服务求职作品与毕业论文
```

2. Insert after the long-term quant direction section:

```markdown
### 2026-08-15 私人投资研究系统分阶段路线

- 已确认研究范围：A 股股票指数 ETF、欧易代币化美股、欧易可交易的市值前 20 热门加密货币（排除稳定币）；
- 已确认报告结构：先结论摘要，后数据质量、三类资产研究、短中长期、风险、建议动作、失效条件和复盘问题；
- 已确认风险参数：组合回撤 10%/20%/30% 三级预警，加密货币合计上限 10%、单项上限 5%；
- 建设顺序：V0 私人汇报 → V1 本地组合文件 → V2 三类资产数据 → V3 筛选与风险引擎 → V4 数据库与回测 → V5 模拟组合与展示；
- 正式设计：`docs/superpowers/specs/2026-08-15-private-investment-research-system-design.md`。
```

3. Replace the current-task paragraph with:

```markdown
#### V0：私人投资研究汇报改造

- 当前只修改私人汇报提示词、分析角色、飞书标题、本地报告文件名和相关测试；
- 本版本不接入持仓、ETF、欧易或加密货币数据；
- 用户验证任务：运行一个提示词测试，查看一份真实私人汇报，并用自己的话解释为什么大模型只能解释已有数据。
```

4. Replace the next-task paragraph with:

```markdown
V0 通过自动测试和人工核验后，下一小步只设计 V1 `portfolio.local.json` 的字段和空仓行为，不立即接入三类资产行情或量化策略。
```

Do not add a “V0 completed” progress row until Task 5's user verification succeeds.

- [ ] **Step 5: Verify the documentation contains the new boundaries**

```powershell
rg -n "私人投资研究助手|当前 V0 尚未接入|数据不足，继续观察|不承诺收益" README.md
rg -n "2026-08-15 私人投资研究系统分阶段路线|V0：私人投资研究汇报改造|portfolio.local.json" 'docs/学习路线.md'
```

Expected: every quoted phrase appears at least once.

- [ ] **Step 6: Check the tracked diff and whitespace**

```powershell
git diff --check -- README.md src tests
git status --short
```

Expected: no whitespace error; `README.md` is modified; `docs/学习路线.md` remains untracked and is not staged.

- [ ] **Step 7: Commit only the public README**

```powershell
git add README.md
git diff --cached --name-only
git commit -m "docs: document private report v0"
```

Expected before commit: the cached name list contains only `README.md`.

---

### Task 5: User verification and learning checkpoint

**Files:**
- Modify locally after success: `docs/学习路线.md`
- Inspect generated file: `report.md` in the newest date-named subdirectory under `output/`

**Interfaces:**
- Consumes: the fully tested V0 and the user's configured DeepSeek environment.
- Produces: human verification evidence and one user-restated knowledge point.
- External boundary: a live data or DeepSeek failure is classified and recorded; it is not disguised as a successful run.

- [ ] **Step 1: Explain the changed files before asking the user to run anything**

Explain in simple Chinese:

- `analyzer.py` creates a structured, objective research draft;
- `content.py` converts the draft into a private report and enforces missing-data rules;
- `publisher.py` saves `report.md` and optionally sends the same private report to Feishu;
- data still flows through `collect → analyze → content → publish`.

- [ ] **Step 2: Give the user a 5–15 minute focused test task**

Ask the user to run:

```powershell
python -m pytest tests/test_content_valuation_guard.py::test_private_report_prompt_defines_private_structure -v
```

Expected: 1 passed.

- [ ] **Step 3: Run one real local-only report attempt**

Keep Feishu disabled for this verification and run:

```powershell
$env:FEISHU_CHAT_ID = ""
python -m src.main
```

Expected successful path: the newest date-named subdirectory under `output/` contains `report.md`, `raw_data.json`, `analysis.json`, and any charts allowed by data quality.

If it fails, use the project's required diagnosis order: read the final error block, find the first project-file location, classify it as environment, dependency, configuration, data, or code, and reproduce only that cause. Do not change unrelated code.

- [ ] **Step 4: Ask the user to inspect the report**

The user checks that:

- there is no public-post, comment-section, or influencer wording;
- the report begins with conclusions and then provides details;
- it distinguishes short, medium, and long term;
- missing evidence produces `数据不足，继续观察`;
- it says `持仓数据尚未接入` rather than claiming an empty portfolio;
- it ends with one review question;
- any valuation statement is supported by the reported data quality.

- [ ] **Step 5: Ask for the required knowledge restatement**

Ask the user to explain in their own words:

> 为什么候选排名和风险信号以后必须由代码计算，而不能让大模型直接编一个买卖建议？

Completion requires the answer to mention that code rules are reproducible and testable, while a model may invent unsupported conclusions.

- [ ] **Step 6: Record the verified outcome locally**

After both the automated and human checks succeed, append this row to the progress table in the untracked `docs/学习路线.md`:

```markdown
| 2026-08-15 | V0 私人投资研究汇报 | 46 项离线测试与 Ruff 通过；私人汇报改造完成人工核验 | 代码产生可验证边界，大模型只解释已有数据 | V1 本地组合文件字段与空仓行为 |
```

Keep `docs/学习路线.md` untracked and do not stage it.

- [ ] **Step 7: Run the final clean verification before claiming completion**

```powershell
python -m pytest -q
python -m ruff check src tests
python -m ruff format --check src tests
git status --short
```

Expected: 46 passed; both Ruff checks pass; only the user's pre-existing untracked private files remain; no V0 source or tracked documentation changes remain uncommitted.

---

## Completion Evidence

V0 is complete only when all of the following are true:

- four focused commits exist: content prompt, analyzer role, publisher output, and README;
- 46 pytest tests pass offline;
- Ruff rule and format checks pass;
- a local-only real report attempt has been inspected or an external failure has been honestly classified and recorded;
- the user has checked the report wording and restated the code-versus-model boundary;
- `docs/学习路线.md` has been updated locally without being staged;
- no holdings, ETF screening, OKX, crypto, database, or real-order feature has been claimed as implemented.
