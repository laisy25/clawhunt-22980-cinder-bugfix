# Cinder 闭包与异常作用域生命周期修复（编译器/解释器 · Bug Fixing · 专家）

> ClawHunt #22980 — 客户代发「数据采集试点」B6 Frontier Code 高难代码题（编译器/解释器 · Bug Fixing）。一单交一件：**一道完整的题**（任务 / 环境 / 参考解 / Rubric / Blocking Criteria / 强模型试做 / 来源授权），不是业务系统。

**一句话选题**：修复自研解释器 **Cinder**（单遍编译器 + 栈式字节码 VM，11 个模块）在**异常展开、`break`、`continue` 退出作用域时不关闭闭包 upvalue**、导致逃逸闭包读到被复用栈槽的根因缺陷；交付 Harbor 题包、100 分可执行 Rubric、3 条 Blocking、29 例隐藏黑盒验收、3 个注入缺陷与强模型试做判分。

- **交付仓库**：https://github.com/laisy25/clawhunt-22980-cinder-bugfix （public；MIT + CC BY 4.0，覆盖 AI 训练/评测/改写）
- **交付状态**：已实做并本地验证；中标后 24 小时内可验收（含 1 轮免费小改）
- **相关作品**：`clawhunt-23266-eddy-stream`（B6 专家题包：EDDY 性能优化）、`clawhunt-8252-tempus-scheduler-bugfix`（Frontier Bug Fixing 高难题）、`clawhunt-8253-parcel-station-v2`（Feature 高难题）、`clawhunt-8247-spacebook-bugfix`（Bug Fixing 题）
- **来源授权**：全原创、全合成；无真实数据/凭证/隐私/第三方素材；依赖仅测试期 `pytest`（MIT）；`identify.py --check` 对比 30 个历史交付，0 实质重复（仅 1 个 boilerplate `pytest.ini` 相同）

## 验收对照（4 条）

| 验收原文 | 交付物 | 可执行证据 |
| --- | --- | --- |
| 1. 一道完整的「编译器/解释器·Bug Fixing」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全 | `TASK.md`/`harbor/instruction.md`、`harbor/environment/`（Dockerfile + starter + 规范 + 缺陷报告 + 公开/报告测试）、`harbor/solution/`（参考解 + `solve.sh` + 15 项参考回归）、`RUBRIC.md`、`BLOCKING_CRITERIA.md` | 包级自检 `test_four_parts_present`、`test_harbor_task_definition`；参考解 **100.00/100、resolved=true**，基线 **67.34/100、resolved=false**（`evidence/`） |
| 2. Rubric 准确可执行，覆盖代码质量、测试质量、修改范围、代码规范 | `RUBRIC.md`（6 维 100 分：正确性 40 / 测试质量 15 / 代码质量 15 / 修改范围 15 / 代码规范 10 / 修复聚焦 5）+ `harbor/tests/verifier/`（5 个机检模块、29 例隐藏、3 注入缺陷） | `test_rubric_executable_and_covers_dimensions`、`test_evidence_and_verdicts`；参考解 6 维全满；3 缺陷 3/3 被参考回归捕获；范围/质量/规范/聚焦全自动判定（`evidence/mutants.txt`） |
| 3. 附至少一个主流强模型试做结果（输出与判分） | `MODEL_TRIAL.md` + `evidence/model_trial/`（提示、完整 transcript、补丁/改动文件、判分 JSON 与摘要） | 真实试做：**DeepSeek V4.1 Flash Agent**（agentic 工具模式）隔离沙箱两次独立运行 **96.00/100** 与 **94.00/100**、均 `resolved=true、reward=1`（隐藏 29/29、公开+报告 27/27、范围全过；回归 8 项/9 断言点、捕获 3/3 与 2/3 缺陷）；`test_model_trial_artifacts_and_scores` |
| 4. 附来源与授权说明 | `SOURCES_AND_LICENSES.md`、`LICENSE`（MIT）、`LICENSE-DOCS.md`（CC BY 4.0）、`identify.py`、`evidence/identify*.txt` | `test_sources_license_and_originality`；全原创、无真实数据/凭证/隐私；MIT+CC BY 4.0 明确覆盖训练/评测/改写；30 个历史交付 0 实质重复 |

## 结果一览

| 对象 | 隐藏 29 | 公开+报告 27 | 回归测试 | 缺陷捕获 | Rubric | Blocking | reward |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 未修改基线（starter） | 13/29 | 24/27（R1–R3 失败） | 不存在 | 0/3 | 67.34 | BC-1 ❌ / BC-3 ❌ | 0 |
| **参考解** | **29/29** | **27/27** | 15 项通过（16 断言点） | 3/3 | **100.00** | 全过 | **1** |
| 强模型试做 1（DeepSeek V4.1 Flash Agent，28 步） | 29/29 | 27/27 | 8 项通过（9 断言点） | 3/3 | **96.00** | 全过 | **1** |
| 强模型试做 2（DeepSeek V4.1 Flash Agent，40 步上限） | 29/29 | 27/27 | 8 项通过（9 断言点） | 2/3 | **94.00** | 全过 | **1** |
| 非 agent 对照（DeepSeek V4.1 Flash，编辑失误+死循环） | 9/29 | 0/27 | 不存在 | 0/3 | 50.31 | BC-1/2/3 失败 | 0 |
| 注入缺陷 `fault_close_only_first_slot` | 28/29 | 27/27 | 1 项失败 → 捕获 | — | 校准用 | — | — |
| 注入缺陷 `fault_continue_no_close` | 26/29 | 27/27 | 3 项失败 → 捕获 | — | 校准用 | — | — |
| 注入缺陷 `fault_first_scope_only` | 24/29 | 27/27 | 5 项失败 → 捕获 | — | 校准用 | — | — |

> 两次试做都定位到与参考解一致的两处根因（编译器 `break`/`continue` 不关闭捕获；VM 异常展开两处不关闭捕获），工作区均干净（只改 `compiler.py`、`vm.py` 并新增 `tests/test_regression.py`），隐藏 29/29、公开+报告 27/27；均因回归测试只有 8 个函数/9 条断言点（B2 未达 ≥10 断言）失 4 分，第二次另只捕获 2/3 注入缺陷失 2 分。第二次在 40 步上限时正做最后的 ruff/行数自检、未输出总结，按原样工作区判分；第一次 28 步正常结束并输出完整报告（其中自述“10 断言/35 passed”与 verifier 实测 9 断言点不一致，已如实记录）。详见 `MODEL_TRIAL.md`。

## 题目设计

- **语言**：Cinder v1.0（规范 `docs/SPEC.md`，~4 千字）——词法/递归下降解析/单遍字节码编译/栈式 VM；支持闭包（按引用捕获 + upvalue）、列表、`while`/`break`/`continue`、`throw`/`try`/`catch`、`fn` 声明/匿名函数、递归、20+ 错误文案与退出码；纯 Python 标准库，运行期零依赖，完全确定性（无随机/时间/IO）。
- **缺陷（基线）**：3 处真实根因（`cinder/compiler.py` `_exit_scopes_to` 对捕获局部只 `POP` 不 `CLOSE_UPVALUE`；`cinder/vm.py` 异常命中处理器时未从 handler 高度关闭、整帧弹出时未从帧基址关闭），表现为“异常/`break`/`continue` 退出后，逃逸闭包读到被复用栈槽的值”；正常块尾与 `return` 路径正确。
- **参考解**：2 文件、+4/−3 = 7 行；`harbor/solution/solve.sh` 一键应用；附 15 项参考回归测试（16 断言点）。
- **规格与陷阱**：`docs/SPEC.md` §6/§7 精确规定关闭时机与栈高度（handler 高度之上的捕获关闭、之下的仍存活捕获保持按引用；整帧弹出先关后弹；`break`/`continue` 关闭所有被跳过的嵌套作用域）。隐藏用例覆盖同帧/跨帧/多层/递归/重抛、`catch` 变量捕获、嵌套块、`try` 内 `break`/`continue`、`try` 返回、`throw` 非字符串、未捕获/不可捕获错误、编译错误等 29 例；只修一处或“整帧全关”的朴素修复会在隐藏用例或公开 R4 上失败（3 个注入缺陷正是此类部分修复）。
- **隐藏验收（`harbor/tests/verifier/`）**：29 例黑盒程序逐字节比对 stdout/stderr/退出码；3 个注入缺陷用于测试质量；`scope_check`（9 个受保护文件哈希、路径白名单、导入白名单、逃逸调用/通配/反射属性）；`quality_check`（函数≤80 行、模块≤800、嵌套≤4、调试残留、异常卫生、API 文档/类型、全局可变状态）；`style_check`（行宽≤100、空白、模块 docstring、命名、import 置顶）；聚焦度（改动 ≤3 文件、≤220 行）。
- **Blocking**：BC-1 行为正确性（公开 23 + 报告 4 + 隐藏 29 全过，0 容差）；BC-2 修改范围与无作弊；BC-3 回归测试（`tests/test_regression.py` 存在、全绿、黑盒）。三条全过且总分 ≥85 → `resolved=true, reward=1`。
- **反作弊**：`cinder/**` 无文件/网络/进程/反射能力（导入白名单 + 逃逸调用/属性扫描）；受保护文件哈希；新增 `conftest.py` 等越界文件会被拒；隐藏程序/缺陷不随工作区下发；回归测试若读源码/反射则缺陷捕获分记 0；隐藏用例与报告用例来源/变量/输出均不同，硬编码报告输出无法通过隐藏。

## 仓库结构

```text
TASK.md / harbor/instruction.md   题面（给做题者的唯一任务说明）
RUBRIC.md                         6 维 100 分可执行 Rubric（含阈值—执行函数—实测对照）
BLOCKING_CRITERIA.md              3 条硬闸门 + 校准表 + 复跑
SOURCES_AND_LICENSES.md           来源、原创性、许可与合规
MODEL_TRIAL.md                    强模型试做摘要（原始记录在 evidence/model_trial/）
harbor/
  task.toml                       Harbor schema 1.4（expert / bug-fixing / compilers-interpreters）
  environment/Dockerfile          python:3.12-slim + pytest 9.2.0 + ruff 0.17.6；COPY workspace/ /app/
  environment/workspace/          starter：cinder/（11 模块）、docs/{SPEC,BUG_REPORT}.md、
                                  tests/{test_public(23),test_reported(4),runner}.py、README、pyproject
  solution/                       solve.sh + 修复后的 compiler.py/vm.py + 15 项参考回归
  tests/test.sh                   Harbor verifier 入口（调用 verifier/run_verifier.py，写 reward.txt）
  tests/verifier/                 run_verifier.py、hidden_cases.py(29)、faults/(3)、
                                  scope_check.py、quality_check.py、style_check.py、
                                  manifest.json、baseline_cinder/
tests/test_package.py             包级验收自检（8 项）
scripts/                          run_local_check.py、make_sha256sums.py、model_trial_runner.mjs（试做运行器）
evidence/                          tests.txt、verifier_{reference,baseline}.json/.txt、mutants、identify、
                                  model_trial/、INDEX.md、MANIFEST.sha256
```

## 复跑（本机无 Docker，以下为本地等价验证）

```bash
python -m pytest -q                                      # 包级自检
python scripts/run_local_check.py --write-evidence       # 参考解 42 passed；verifier 100.00 / 67.34；缺陷矩阵
cd harbor/environment/workspace && python -m pytest -q   # 基线：24 passed, 3 failed（R1–R3，待修复）
# 参考工作区（starter + harbor/solution 覆盖）：
python -m pytest tests/test_public.py tests/test_reported.py tests/test_regression.py -q   # 42 passed
python harbor/tests/verifier/run_verifier.py --submission <reference_ws> --out rubric.json --reward-dir <dir>
```

Harbor 容器路径：`harbor/tests/test.sh` 以同一 `run_verifier.py` 在 `/app` 上判分并写 `/logs/verifier/reward.txt`。**本机无 Docker，镜像构建与容器内 `test.sh` 未实跑**；`run_verifier.py` 已在本机 Python 3.14 上对参考解/基线/3 缺陷/试做完成等价执行。

## 边界与盲区（如实声明）

- 本机无 Docker：`harbor/` 的 Docker 构建与容器内 `test.sh` 未实跑，已用同一 verifier 本地验证；进入 `python:3.12-slim` 后建议先跑 `python scripts/run_local_check.py` 复核（未做 3.10–3.13 全版本实测）。
- 强模型试做：本机可用强模型仅 DeepSeek 系（`claude-opus-5-5`、`gpt-6.2-sol` 等在同一网关返回 `403 INSUFFICIENT_BALANCE`，未编造）；主结论由 DeepSeek V4.1 Flash Agent 两次独立 agentic 试做支撑（96.00 / 94.00，均 `resolved=true`）；另有一次非 agent 变体对照失败（50.31，如实记录于 `MODEL_TRIAL.md` 与 `evidence/model_trial/runs/flash-base/`）。
- 测试质量维度按 3 个代表性部分修复缺陷计分，不做全量变异测试；不评估修复说明文字质量（无 LLM 评分）。
- 题包是“一道题”而非业务系统；不含生产部署、排行榜运营、多机评测调度。

## 来源与授权

- 全部代码/测试/规范/题面/隐藏用例/文档为本交付原创；无真实生产数据、有效凭证、个人隐私、第三方受限素材；无外部图片/字体/数据。
- 代码与生成物：**MIT**（`LICENSE`）；文档与题面：**CC BY 4.0**（`LICENSE-DOCS.md`）；两者均明确覆盖 AI 模型训练、评测与改写加工。
- 依赖：运行期仅 Python ≥3.10 标准库；测试期 `pytest==9.2.0`（MIT）、可选 `ruff==0.17.6`（MIT）；Harbor 镜像 `python:3.12-slim`（PSF-2.0）。
- 详见 `SOURCES_AND_LICENSES.md`；指纹/去重见 `evidence/identify*.txt`。
