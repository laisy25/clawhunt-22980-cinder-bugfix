# SOURCES AND LICENSES — Cinder 闭包与异常作用域生命周期修复题

本交付为 **ClawHunt #22980**（客户代发「数据采集试点」B6：编译器/解释器 · Bug Fixing · 专家）的完整题包交付物。以下逐项说明素材/代码来源、可追溯性、授权范围与合规性。

## 1. 来源总表

| 组成 | 来源 | 获取方式 / 证据 |
| --- | --- | --- |
| 题面、验收标准 | ClawHunt #22980 任务原文（客户代发需求：任务/环境/参考解/Rubric/Blocking/强模型试做/来源授权） | `GET /api/v1/problems/22980`；转录为 `TASK.md`、`harbor/instruction.md` |
| 语言规范 `docs/SPEC.md` | 本仓库原创（Cinder v1.0 语义定义，含 §6 闭包生命周期、§7 异常展开） | 随题下发，受保护；隐藏用例只按该口径判定 |
| 缺陷报告 `docs/BUG_REPORT.md` | 本仓库原创（基于自建基线的真实失败现象，R1–R4 由 `tests/test_reported.py` 复现） | `python -m pytest tests/test_reported.py -q`；基线 3 failed / 1 passed |
| Cinder 解释器（lexer/parser/compiler/VM/CLI） | 本仓库原创，纯 Python 标准库；架构参考经典的“单遍编译器 + 栈式字节码 VM + upvalue”设计思想（Crafting Interpreters 公开教学思路），**未复制任何第三方代码** | `harbor/environment/workspace/cinder/`（基线）、`harbor/solution/cinder/`（参考解）；`identify.py --check` 与人工核对 |
| 公开测试 23 项 / 报告复现 4 项 | 本仓库原创 | `harbor/environment/workspace/tests/test_public.py`、`test_reported.py` |
| 参考解（+4/−3 行、2 文件）与参考回归测试 15 项 | 本仓库原创 | `harbor/solution/cinder/{compiler.py,vm.py}`、`harbor/solution/tests/test_regression.py`、`solve.sh` |
| 隐藏验收 29 例 | 本仓库原创，不随工作区下发；与公开/报告用例的来源程序、变量名、输出均不同 | `harbor/tests/verifier/hidden_cases.py` |
| 3 个注入缺陷变体 | 本仓库原创（由参考解最小改动构造，均通过公开+报告测试） | `harbor/tests/verifier/faults/`、`evidence/mutants.txt` |
| 基线快照（用于聚焦度与完整性校验） | 本仓库原创 | `harbor/tests/verifier/baseline_cinder/` |
| 强模型试做（输出与判分） | **真实运行**：DeepSeek V4.1 Flash Agent（`deepseek-v4.1-flash-agent`，带 shell/文件工具的 agent 模式）两次独立运行 + 同一网关非 agent 变体一次对照，隔离沙箱中只给题面与 starter；原始对话、补丁、判分见 `evidence/model_trial/` | `MODEL_TRIAL.md`、`evidence/model_trial/transcript.jsonl`、`submission/trial.diff`、`verifier_result.json`、`runs/` |
| 依赖 | 运行期仅 Python ≥3.10 标准库；测试期 `pytest==9.2.0`（MIT）；可选 `ruff==0.17.6`（MIT）；Harbor schema 1.4 题包结构（`task.toml`/`environment`/`solution`/`tests`） | `pyproject.toml`、`harbor/environment/Dockerfile`、`harbor/task.toml`；不捆绑第三方源码 |
| 文档/图表 | 本仓库原创（无外部图片、字体、模板、数据） | `README.md`、`TASK.md`、`RUBRIC.md`、`BLOCKING_CRITERIA.md`、`MODEL_TRIAL.md`、`SOURCES_AND_LICENSES.md` |

## 2. 原创性与可追溯性

- **全原创**：语言设计、解释器实现、规范、题面、测试、隐藏用例、注入缺陷、Rubric 与文档均为本交付新写；无外部代码、示例数据、题库、论文、网页片段或图像素材。
- **交叉核对**：`python identify.py` 输出内容指纹与分组摘要；`python identify.py --check` 与同目录其它 `clawhunt-*` 交付逐文件比对，确认无实质性重复（结果见 `evidence/identify.txt`、`evidence/identify_check.txt`）。
- **构建可复现**：`python scripts/run_local_check.py --write-evidence` 从 starter + 参考解重建全部测试与 verifier 证据；`evidence/MANIFEST.sha256` 与根目录 `SHA256SUMS` 封存交付文件哈希。
- **无真实数据/凭证/隐私**：没有真实生产数据、用户信息、账号、密钥、Cookie、内网地址或第三方受限内容；全部程序与数据为手写/合成，脚本中无任何凭证。
- **无网络/外网依赖**：题包运行与判分完全离线（`network_mode = "no-network"`、运行期零第三方依赖）。

## 3. 授权与许可

| 范围 | 许可 | 说明 |
| --- | --- | --- |
| 代码（`cinder/**`、`harbor/**` 中的程序与测试、`scripts/**`、`tests/**`、`identify.py`） | **MIT License**（见 `LICENSE`） | 允许复制、修改、合并、发布、分发、再许可与销售；允许用于 **AI 模型训练、评测与改写加工**；保留版权与许可声明即可 |
| 文档与题面（`TASK.md`、`RUBRIC.md`、`BLOCKING_CRITERIA.md`、`SOURCES_AND_LICENSES.md`、`MODEL_TRIAL.md`、`README.md`、`docs/**`、`evidence/**` 中的文字说明） | **CC BY 4.0**（见 `LICENSE-DOCS.md`） | 允许共享与改编（含商业用途与 **AI 训练/评测/改写**），需署名 |
| 程序输出、试做对话与判分记录 | 与代码同许可（MIT） | 由本仓库运行产生，不含个人信息 |

- **训练/评测/改写覆盖**：上述许可明确覆盖 AI 模型训练、评测与改写加工；客户可将题包纳入数据采集/评测集合并二次加工。
- **第三方依赖**：仅测试期使用 `pytest`（MIT）与可选 `ruff`（MIT），未修改、未捆绑其源码；容器镜像 `python:3.12-slim` 遵循 Python 软件基金会许可（PSF-2.0）。
- **无权利瑕疵**：不包含任何需要商业授权、署名以外的第三方素材，不包含真实生产数据、有效凭证、个人隐私或无权对外交付的内容。

## 4. 合规声明

- 本交付不涉及任何真实个人/企业数据；题面中的程序示例均为合成。
- 未使用客户或第三方未公开信息；#22980 任务原文仅用于理解验收口径。
- 交付内容可公开（GitHub 公开仓库）并供客户按上述许可使用、训练与评测。
- 如客户对授权条款有额外要求（例如需要显式签署的 DPA/授权书或排除再分发），可在验收轮中补充文本，不影响题包技术内容。
