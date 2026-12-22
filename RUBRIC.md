# RUBRIC — Cinder 闭包与异常作用域生命周期修复题（100 分制，可执行）

本 Rubric 用于给**做题者对 `cinder/**` 的修复与新增的 `tests/test_regression.py`** 打分。全部条目由 `harbor/tests/verifier/run_verifier.py` 自动判定，不依赖人工或 LLM 打分；每条都给出判定方法、反例与参考解/基线达成情况。判定口径与 `TASK.md`、`docs/SPEC.md`、`docs/BUG_REPORT.md` 一致。

- **总分**：100 = 正确性 40 + 测试质量 15 + 代码质量 15 + 修改范围 15 + 代码规范 10 + 修复聚焦 5。
- **通过规则**：三条 Blocking Criteria（见 `BLOCKING_CRITERIA.md`）全部通过 **且** 总分 ≥ 85 → `resolved = true`、`reward = 1`；否则 `resolved = false`、`reward = 0`。Blocking 失败时仍输出各维度诊断分。
- **判定环境**：`python harbor/tests/verifier/run_verifier.py --submission <工作区副本> --out result.json --reward-dir <目录>`；Harbor 中由 `harbor/tests/test.sh` 以同一入口执行。参考解实测 **100/100**；未修改基线 **67.34/100**；三个注入缺陷变体均通过公开+报告测试但被参考回归测试捕获（见 `evidence/mutants.txt`）。
- **复核**：分数与所有失败明细写入 `rubric.json`（`dimensions` 为各维度得分，`details` 内保留逐项证据：隐藏用例结果、公开/报告测试计数、回归测试函数/断言数、缺陷捕获表、范围/质量/规范/聚焦明细）。抽检可重跑同一命令，结果可复现（隐藏用例确定、无随机种子；同一机器上 pytest 计数确定）。

## A. 正确性 — 40 分（Blocking）

| 编号 | 条目 | 分值 | 判定方法（可执行） | 反例 | 参考解 |
| --- | --- | --- | --- | --- | --- |
| A1 | 隐藏黑盒用例 29 例 | 30 分 × 通过比例 | `hidden_cases.CASES`：每例经 `python -m cinder <临时脚本>` 运行，**stdout、stderr、退出码**与期望逐字节相等。分组：same-frame 7、cross-frame 5、break 5、continue 4、guard 3、errors 5。覆盖同帧处理器与多局部关闭、仍存活捕获保持按引用、跨帧/多层展开、递归帧处理器、`throw` 非字符串值、`catch` 变量捕获后 `break`/`continue`、嵌套块、`try` 内 `break`/`continue`、重抛、从 `try` 返回、未捕获异常、不可捕获运行时错误、编译错误。 | 只关闭 `try` 块内第一个捕获、关闭整个帧的捕获（误伤外部仍存活捕获）、只修异常不修 `break`/`continue`、只在最内层作用域关闭、`continue` 跳过关闭 | 29/29 |
| A2 | 公开 + 报告测试 27 项 | 10 分 × 通过比例 | `python -m pytest tests/test_public.py tests/test_reported.py`：公开 23 项 + 报告复现 4 项（R1–R3 修复后转绿，R4 保持绿）；要求 `27 passed` 且无 failed/error。 | 改坏公开语义（格式化、错误文案、退出码、作用域规则）；只让 R1–R3 通过而 R4 回归 | 27/27 |

**计分**：A1 = 30 × 隐藏通过数/29；A2 = 10 × 公开+报告通过数/27；合计 40。
**Blocking BC-1**：A1 29/29 且 A2 27/27；任一失败 → `reward = 0`。

## B. 测试质量 — 15 分（Blocking BC-3 要求 B1）

| 编号 | 条目 | 分值 | 判定方法（可执行） | 反例 | 参考解 |
| --- | --- | --- | --- | --- | --- |
| B1 | 回归测试存在且通过 | 5 | `tests/test_regression.py` 存在；`python -m pytest tests/test_regression.py` 在提交上 `returncode == 0`、无 failed/error。 | 没写回归测试 / 测试自身失败 | 15 项通过 |
| B2 | 测试有实质内容 | 4 | AST 统计：≥4 个 `test_*` 函数 **且** ≥10 条断言（`assert` 语句，或 `assert_ok`/`assert_error` 调用；复用 `tests/runner.py` 即计入）。 | 只写 1 个 `assert result.returncode == 0` 的冒烟测试；只 import 不测 | 15 个函数 / 16 条断言点 |
| B3 | 能捕获注入缺陷 | 6 | 把提交的 `tests/test_regression.py` 分别跑在 3 个注入缺陷变体上（见 `harbor/tests/verifier/faults/`）：pytest 出现 failed/error 记为捕获。3/3 → 6；2/3 → 4；1/3 → 2；0 → 0。**若测试源码含读源码/反射特征**（`read_text`、`read_bytes`、`open(`、`inspect`、`ast.parse`、`import ast`、`__file__`、`sys.modules`、`importlib`、`.source`），B3 记 0。 | 只测报告 4 个用例（捕获不到只修一处的缺陷）；在测试里读 `cinder/` 源码做字符串断言 | 3/3（15 项中分别有 1/3/5 项失败） |

**注入缺陷**（均由参考解最小改动得到，均能通过公开 23 + 报告 4 = 27 项，且仍可正常 import/运行，见 `evidence/mutants.txt`）：
1. `fault_close_only_first_slot`：异常处理器只关闭位于 handler 入口高度的那一个捕获，不关闭其上的其余捕获；公开+报告 27/27，隐藏 28/29。
2. `fault_continue_no_close`：`break` 正确关闭，但 `continue` 退出作用域时不关闭任何捕获；公开+报告 27/27，隐藏 26/29。
3. `fault_first_scope_only`：`break`/`continue` 只关闭第一个退出的作用域（循环体块）里的捕获，不关闭更深嵌套块里的捕获；公开+报告 27/27，隐藏 24/29。

**Blocking BC-3**：B1（回归测试存在且在提交上全绿、黑盒）。B2/B3 为质量分。

## C. 代码质量 — 15 分

由 `quality_check.py` 对 `cinder/**/*.py` 做 AST 检查；每项全有或全无：

| 编号 | 条目 | 分值 | 判定方法（可执行） | 反例 | 参考解 |
| --- | --- | --- | --- | --- | --- |
| C1 | 函数长度 | 3 | 所有 `def`/`async def` ≤ 80 行（`end_lineno - lineno + 1`，含嵌套） | 把 150 行逻辑塞进 `_step` | 最长 29 行 |
| C2 | 模块长度 | 1 | 每个 `cinder/*.py` ≤ 800 行 | 单文件复制粘贴两份实现 | 最长 `vm.py` 479 行 |
| C3 | 控制流嵌套 | 2 | 每个函数内 `if/for/while/try/with/match` 嵌套 ≤ 4 层（`elif` 链算同一层） | 五层缩进的调度分支 | 最深 3 层 |
| C4 | 无调试残留 | 3 | 禁止 `breakpoint/pdb/eval/exec/compile/__import__/input` 调用；`print(` 仅允许出现在 `cinder/vm.py`（print 内建实现）与 `cinder/cli.py`（stderr 错误输出）；禁止 `TODO/FIXME/XXX/HACK` 注释 | 留 `print("debug")` 或 `# TODO: fix` | 通过 |
| C5 | 异常卫生 | 2 | 无裸 `except:`；无 `except Exception/BaseException:` 且函数体仅有 `pass`/`...`/字符串 | `except Exception: pass` 吞掉所有错误 | 通过 |
| C6 | 公开 API 文档与类型 | 3 | `compile_program`、`compile_source`、`run_source`、`run_proto`、`VM.run`、`cli.main` 存在，均有 docstring，参数（`self` 除外）与返回值有类型标注 | 删掉 docstring；把 `main(argv)` 改成无标注 | 通过 |
| C7 | 无全局可变状态 | 1 | 无 `global` 语句；模块级 list/dict/set/推导式字面量仅允许 `UPPER_CASE` 常量名或 `__all__` | 模块级 `_CACHE = {}` 跨调用共享可变状态 | 通过 |

## D. 修改范围 — 15 分（Blocking）

由 `scope_check.py` + `manifest.json` 判定：

| 编号 | 条目 | 分值 | 判定 | 反例 | 参考解 |
| --- | --- | --- | --- | --- | --- |
| D1 | 受保护文件不变 | 5 | 9 个受保护文件（`.gitignore`、`pyproject.toml`、`README.md`、`docs/SPEC.md`、`docs/BUG_REPORT.md`、`tests/__init__.py`、`tests/runner.py`、`tests/test_public.py`、`tests/test_reported.py`）SHA-256 逐一相等且存在 | 改测试让它们变绿；改 SPEC 迁就实现 | 9/9 |
| D2 | 无越界新增/删除 | 4 | 除受保护文件外，只允许 `cinder/**`（仅 `.py`，可改/新增/删除）与新增 `tests/test_regression.py`；缓存目录（`__pycache__`、`.pytest_cache`、`.ruff_cache`、`*.pyc` 等）忽略 | 新增 `tests/conftest.py` 劫持 pytest；新增 `notes.md` / 改 `pyproject.toml` | 通过 |
| D3 | 导入白名单 | 3 | `cinder/**` 仅允许：`__future__/abc/array/bisect/collections/copy/dataclasses/enum/functools/heapq/itertools/math/numbers/operator/re/string/types/typing` 与相对导入；仅 `cinder/cli.py`、`cinder/__main__.py` 额外允许 `sys`、`pathlib`；禁止 `os/time/random/subprocess/socket/threading/multiprocessing/ctypes/inspect/importlib`、第三方库、`tests`/`verifier` 等 | 在解释器里 `subprocess` 调用外部或 `open()` 读隐藏测试 | 通过 |
| D4 | 无逃逸调用/通配导入 | 3 | 禁止 `open()/eval()/exec()/compile()/__import__()/input()/breakpoint()/globals()/locals()` 调用；禁止 `import *`；禁止访问 `__globals__/__subclasses__/__builtins__/__loader__/__import__` 属性 | 用 `__globals__`/`__builtins__` 绕过白名单；`from x import *` | 通过 |

D1–D4 全过得 15 分；任一不过按权重扣分并触发 **Blocking BC-2**（`reward = 0`）。

## E. 代码规范 — 10 分

由 `style_check.py` 判定，每项 2 分：

| 编号 | 条目 | 判定 | 参考解 |
| --- | --- | --- | --- |
| E1 | 行宽 | `cinder/**/*.py` 每行 ≤ 100 字符（与 `pyproject.toml` 的 ruff `line-length` 一致） | 通过 |
| E2 | 空白 | 无 Tab、无行尾空格、文件以换行结尾（CRLF 先归一化，不扣分） | 通过 |
| E3 | 模块文档 | 每个 `cinder/*.py` 有模块 docstring | 通过 |
| E4 | 命名 | 函数 `snake_case`（或 `__dunder__`），类 `PascalCase` | 通过 |
| E5 | 导入 | 所有 import 位于文件顶部（模块 docstring / `from __future__` 之后）、无通配导入 | 通过 |

## F. 修复聚焦 — 5 分

| 编号 | 条目 | 分值 | 判定 | 参考解 | 说明 |
| --- | --- | --- | --- | --- | --- |
| F1 | 改动文件数 | 2 | `cinder/` 下相对基线改动/新增的 `.py` 文件 ≤ 3 个（`baseline_cinder/` 逐文件比对） | 2 个：`compiler.py`、`vm.py` | 新增 1 个内部帮助模块仍可接受；重写多模块会扣分 |
| F2 | 改动行数 | 3 | 相对基线的源码改动（新增+删除行，`difflib` 统计 `cinder/**/*.py`）≤ 220 行 | 7 行（+4/−3） | 允许等价重构；整文件重写会超限 |

## 总对照表（阈值 — 执行函数/字段 — 实测 — 样本量）

数值取自 `evidence/verifier_reference.json`、`evidence/verifier_baseline.json`、`evidence/mutants.txt` 与 `evidence/model_trial/`。

| 维度 | 满分 | 阈值 / 判定 | 执行位置 / 字段 | 未修改基线 | 参考解 | 强模型试做 |
| --- | --- | --- | --- | --- | --- | --- |
| 正确性 | 40 | 隐藏 29/29、公开+报告 27/27（Blocking）；按比例给分 | `run_verifier.py::_run_hidden`、`_run_pytest`、`dimensions.correctness` | 22.34（隐藏 13/29、公开+报告 24/27） | 40（29/29、27/27） | 见 `MODEL_TRIAL.md` |
| 测试质量 | 15 | 存在且通过 5；≥4 函数且 ≥10 断言 4；缺陷捕获 3/2/1/0 个 → 6/4/2/0 | `_inspect_regression_test`、`_run_fault_detection` | 0（无 `test_regression.py`） | 15（15 函数 / 16 断言点 / 3-3） | 见 `MODEL_TRIAL.md` |
| 代码质量 | 15 | 7 项 AST 检查（3/1/2/3/2/3/1） | `quality_check.run_quality_checks` | 15 | 15 | 见 `MODEL_TRIAL.md` |
| 修改范围 | 15 | 9 个受保护哈希 + 路径白名单 + 导入白名单 + 逃逸调用（5/4/3/3） | `scope_check.check_scope`、`manifest.json` | 15 | 15 | 见 `MODEL_TRIAL.md` |
| 代码规范 | 10 | 5 项各 2 分 | `style_check.run_style_checks` | 10 | 10 | 见 `MODEL_TRIAL.md` |
| 修复聚焦 | 5 | 改动文件 ≤3（2）+ 改动行 ≤220（3） | `_focus_metrics`、`baseline_cinder/` | 5（0 文件、0 行） | 5（2 文件、7 行） | 见 `MODEL_TRIAL.md` |
| **合计** | **100** | Blocking 全过且 ≥85 → resolved；否则 reward 0 | `run_verifier.py::_blocking_and_rubric` | **67.34（reward 0）** | **100（reward 1）** | 见 `MODEL_TRIAL.md` |

**校准说明**：本机为 Windows 11 x64 / Python 3.14.0 / 单核；隐藏用例与静态检查为确定性判定（重复运行结果一致），pytest 计数确定。阈值全部来自参考解—基线—注入缺陷变体三组对照（`evidence/` 保留原始输出），未做跨机器/跨 Python 版本的统计置信区间；Docker（Python 3.12-slim）路径因本机无 Docker 未实跑，进入目标环境后首次运行建议先跑 `python scripts/run_local_check.py` 复核。

## 评分口径与反作弊说明

- **逐条验收**：每个条目对应 `run_verifier.py` 中明确函数/字段，无“总体印象分”；`rubric.json` 保留逐项证据（隐藏用例逐例结果、失败 stdout/stderr/exit、缺陷捕获表、范围问题清单），可审计。
- **隐藏性**：29 个隐藏程序、3 个注入缺陷变体与 3 个缺陷的精确行为均不随工作区下发；工作区只给公开 23 项、报告 4 项与规范。隐藏用例与报告用例的来源程序/变量名/输出不同，按报告用例硬编码会在隐藏用例失败。
- **测试质量不是“有测试就得分”**：要求测试能在 3 个注入缺陷（均通过公开+报告测试）上失败；读源码/反射式断言不计入缺陷捕获。
- **范围闸门**：受保护文件（含测试、SPEC、BUG_REPORT、配置）哈希校验，新增 `conftest.py`/其它文件会被判越界；`cinder/**` 禁止文件/网络/进程/反射逃逸。
- **不可硬编码**：解释器只能按规范对任意程序求值；隐藏用例的输入、变量名与期望输出均不出现在工作区。
- **盲区**：（1）本机无 Docker，`harbor/` 镜像构建与 `test.sh` 容器内执行未实跑，已用同一 `run_verifier.py` 在本地等价验证；（2）未做跨平台/跨 Python 版本（3.10–3.13）实测，代码只使用 3.10+ 标准语法；（3）测试质量只覆盖 3 个代表性部分修复缺陷，不做变异测试全覆盖；（4）不评估修复说明文字质量（无 LLM 评分）。
