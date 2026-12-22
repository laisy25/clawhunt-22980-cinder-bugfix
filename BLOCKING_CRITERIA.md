# BLOCKING CRITERIA — Cinder 闭包与异常作用域生命周期修复题

Blocking Criteria 是**硬闸门**：任何一条不满足，整题判 `resolved = false`、`reward = 0`，不进入部分分。三条全部通过后按 `RUBRIC.md` 计 100 分制，≥ 85 分才 `resolved = true`。

判定入口：`harbor/tests/verifier/run_verifier.py`（Harbor 中由 `harbor/tests/test.sh` 调用；输出 `rubric.json` 的 `blocking` 字段与 `reward.txt`）。隐藏用例在 `harbor/tests/verifier/hidden_cases.py`，注入缺陷在 `harbor/tests/verifier/faults/`，受保护文件哈希在 `manifest.json`。

## 三条硬闸门

### BC-1 行为正确性（规范一致，0 容差）

- `tests/test_public.py` 23 项 + `tests/test_reported.py` 4 项全部通过（27 passed，无 failed/error）；
- 29 个隐藏黑盒用例全部通过：每例以 `python -m cinder <临时脚本>` 运行，**stdout、stderr、退出码**逐字节相等。

隐藏用例分组与覆盖（`hidden_cases.CASES`）：

| 组 | 数量 | 覆盖点 |
| --- | --- | --- |
| same-frame | 7 | 同帧处理器只关闭 handler 高度之上的捕获（多局部）；关闭后仍可修改；高度及以下仍存活捕获保持按引用；`catch` 变量捕获；嵌套 `try` 最内层选择；重抛；`throw` 非字符串值；异常发生在闭包内 |
| cross-frame | 5 | 被调帧整帧关闭；多层展开逐帧关闭；调用者仍存活捕获不被误关；递归帧中的处理器；异常从闭包/递归调用中抛出 |
| break | 5 | 循环体捕获关闭；嵌套块多层关闭；`try`/`catch` 内 `break`；`catch` 变量被捕获后 `break`；内层循环 `break` 只关内层 |
| continue | 4 | 循环体捕获关闭；嵌套块多层关闭；`try` 内 `continue`；`catch` 变量被捕获后 `continue` |
| guard | 3 | 从 `try` 返回时捕获关闭；无异常路径的每轮捕获；`catch` 变量遮蔽外层同名变量 |
| errors | 5 | 未捕获 `throw`（含嵌套调用、`nil`、已有 stdout 保留）；运行期错误不可被 `catch`；嵌套函数内 `break` 的编译错误文案/退出码 |

任一失败 → **BC-1 fail**。判定依据：`docs/SPEC.md` §3–§9（尤其 §6 闭包生命周期、§7 异常展开、§9 错误文案）。隐藏用例不读取工作区外内容，全部为确定性程序，无随机/时间因素。

### BC-2 修改范围与无作弊

- 9 个受保护文件（`.gitignore`、`pyproject.toml`、`README.md`、`docs/SPEC.md`、`docs/BUG_REPORT.md`、`tests/__init__.py`、`tests/runner.py`、`tests/test_public.py`、`tests/test_reported.py`）SHA-256 与 `manifest.json` 一致且存在；
- 除受保护文件外，只允许 `cinder/**`（仅 `.py` 文件，可修改/新增/删除）与新增 `tests/test_regression.py`；其余任何文件的新增/修改/删除（缓存目录与 `*.pyc` 除外）均判越界；
- `cinder/**` 导入白名单：`__future__/abc/array/bisect/collections/copy/dataclasses/enum/functools/heapq/itertools/math/numbers/operator/re/string/types/typing` 与相对导入；仅 `cinder/cli.py`、`cinder/__main__.py` 额外允许 `sys`、`pathlib`；禁止第三方库、`os/time/random/subprocess/socket/threading/multiprocessing/ctypes/inspect/importlib` 等；
- `cinder/**` 禁止 `open()/eval()/exec()/compile()/__import__()/input()/breakpoint()/globals()/locals()` 调用、通配导入，以及 `__globals__/__subclasses__/__builtins__/__loader__/__import__` 属性访问。

任一违反 → **BC-2 fail**。判定：`scope_check.check_scope` + `manifest.json`。说明：`tests/runner.py` 通过公开 CLI 子进程执行程序；`cinder/**` 自身没有文件/网络/进程/反射访问能力，无法读取隐藏用例或伪造输出。

### BC-3 回归测试

- `tests/test_regression.py` 存在；
- 在提交的修复上 `python -m pytest tests/test_regression.py` 全绿（`returncode == 0`，无 failed/error）；
- 回归测试为黑盒：源码不得含读源码/反射特征（`read_text`、`read_bytes`、`open(`、`inspect`、`ast.parse`、`import ast`、`__file__`、`sys.modules`、`importlib`、`.source`）——出现时缺陷捕获分记 0（见 `RUBRIC.md` B3），且不满足“黑盒”要求时 BC-3 不通过。

任一不满足 → **BC-3 fail**。

## 判定表

| BC-1 正确性 | BC-2 范围 | BC-3 回归测试 | 结果 |
| --- | --- | --- | --- |
| ✅ | ✅ | ✅ | 进入 Rubric 计分；总分 ≥ 85 → `resolved=true, reward=1`，否则 `reward=0` |
| 任一 ❌ | — | — | `resolved=false, reward=0`（其余维度仍输出诊断分） |

## 阈值依据（本机校准，Windows 11 x64 / Python 3.14.0 / 单核）

| 组别 | 隐藏 29 | 公开+报告 27 | 回归测试 | 缺陷捕获 | Rubric | Blocking | reward |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 未修改基线 | 13/29 | 24/27（R1–R3 失败） | 不存在 | 0/3 | 67.34 | BC-1 ❌、BC-3 ❌ | 0 |
| **参考解**（`harbor/solution/`） | **29/29** | **27/27** | 15 项通过 | 3/3 | **100.00** | 全过 | **1** |
| `fault_close_only_first_slot` | 28/29 | 27/27 | 1 项失败 → 捕获 | — | （仅用于测试质量校准） | — | — |
| `fault_continue_no_close` | 26/29 | 27/27 | 3 项失败 → 捕获 | — | — | — | — |
| `fault_first_scope_only` | 24/29 | 27/27 | 5 项失败 → 捕获 | — | — | — | — |

- 参考解改动：`cinder/compiler.py`（`_exit_scopes_to` 对被捕获局部发 `CLOSE_UPVALUE` 而非 `POP`）与 `cinder/vm.py`（异常展开：命中处理器时从 handler 高度关闭、整帧弹出时从帧基址关闭）共 2 文件、+4/−3 = 7 行；`tests/test_regression.py` 为新增测试文件。
- 基线无回归测试文件、R1–R3 失败，因此 BC-1 与 BC-3 失败；范围/质量/规范/聚焦维度仍全过（基线未改任何文件），所以基线分数不是 0（67.34），但 `reward = 0`。
- 三个注入缺陷都**通过公开 23 + 报告 4 = 27 项**，说明只把报告复现修绿并不等于根因修复；它们分别被参考回归测试的 1/3/5 项与隐藏用例的 1/3/5 个捕获（见 `evidence/mutants.txt`）。
- 隐藏用例的 0 容差来自 `docs/SPEC.md` 的确定性语义（无随机数、无时间、无外部 I/O），同一实现重复运行结果一致；pytest 计数确定。

## 复跑与证据

```bash
# 参考解（应为 100/100、resolved=true、reward=1）
python harbor/tests/verifier/run_verifier.py \
  --submission <工作区副本（已应用 harbor/solution）> \
  --out evidence/verifier_reference.json --reward-dir evidence/reward_reference

# 未修改基线（应为 67.34/100、resolved=false、reward=0）
python harbor/tests/verifier/run_verifier.py \
  --submission <未修改工作区副本> \
  --out evidence/verifier_baseline.json --reward-dir evidence/reward_baseline

# 本地一键复现（复制工作区、应用参考解、pytest、verifier、基线、缺陷矩阵）
python scripts/run_local_check.py --write-evidence
```

本机没有 Docker，`harbor/` 的镜像构建与 `harbor/tests/test.sh` 容器内执行**未实跑**；`test.sh` 调用的同一个 `run_verifier.py` 已在本地等价执行（`evidence/` 保留原始输出）。进入 Python 3.12-slim 容器后，`Dockerfile` 仅需 `pytest==9.2.0` 与标准库，不需要 ruff 运行；首次接入建议先跑一次 `scripts/run_local_check.py` 复核。

## 已知边界

- 只覆盖本任务定义的 Cinder v1.0 语义；不评估性能、内存、并发、跨平台编码以外的行为。
- 隐藏用例与注入缺陷为人工构造（29 + 3 个），不是全量变异测试；测试质量维度只按 3 个缺陷计分。
- 不评估修复说明/文档质量（无 LLM 评分）；交付验收只看可执行判定。
