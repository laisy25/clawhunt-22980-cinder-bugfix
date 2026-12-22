# Trial prompt — secondary: DeepSeek V4.1 Flash Agent (agentic, run 1, step cap)

> 协议：agentic 工具调用（OpenAI function-calling 风格），在隔离沙箱中只给题面与 starter；模型看不到参考解、隐藏用例、注入缺陷与 verifier。  
> 系统提示与用户提示原文如下；工具定义为 `bash`（Windows PowerShell 5.1）、`read_file`、`write_file`、`edit_file`、`list_files`。

## System

```text
You are an expert compiler/interpreter engineer working autonomously in a sandboxed repository.
The workspace root is your current directory (ignore any /app paths in the instruction: /app refers to this workspace).
You have tools: bash (Windows PowerShell 5.1 — no "&&" operator, use ";" or separate commands), read_file, write_file, edit_file, list_files.
Read the instruction, docs/BUG_REPORT.md, docs/SPEC.md and the cinder/ sources before changing anything. Reproduce the reported failures with python/pytest, find the root cause, implement a focused fix, and add the required regression tests.
Rules: stay inside the workspace; never access network or paths outside the workspace; do not modify protected files; prefer edit_file for small changes; do not leave scratch/temporary files in the workspace (remove them before finishing; only cinder/** and tests/test_regression.py may differ from the original); run the tests before finishing.
Work efficiently: read only the few files you need, form a hypothesis early, apply the fix with tools, then write tests and verify with pytest. Keep internal analysis brief; do not dump long reasoning.
When done, stop calling tools and reply with a concise final report: root cause, files/functions changed, regression tests added, and the pytest results.
```

## User

```text
You are working in a sandboxed copy of the repository described below. The /app workspace is your current directory. This is the task prompt:

<instruction>
# Cinder 闭包与异常作用域生命周期修复（编译器/解释器 · Bug Fixing · 专家）

## 背景

`/app` 里是一个可运行的小型语言 **Cinder**：词法/语法分析 → 字节码编译 → 栈式虚拟机，支持闭包（按引用捕获变量）、列表、`while`/`break`/`continue`、`throw`/`try`/`catch`。`docs/SPEC.md` 是语言行为的**唯一权威口径**；当前实现有一类与**闭包生命周期**相关的缺陷：作用域通过异常展开、`break` 或 `continue` 退出时，逃逸出去的闭包会读到被复用栈槽里的错误值。`docs/BUG_REPORT.md` 给出最小复现与修复要求。

你的任务：**从根因修复这个缺陷，并按规范补齐回归测试**。不要针对报告里的具体程序做特判，隐藏验收覆盖多层展开、跨帧异常、嵌套块 `break`/`continue`、`catch` 变量捕获、共享捕获与可变性等组合。

## 工作区

工作目录 `/app`（本仓库根）：

- `docs/SPEC.md` —— 语言规范（权威口径，尤其 §3 值/格式化、§5 作用域、§6 闭包生命周期、§7 异常、§8 内建函数、§9 错误文案）。
- `docs/BUG_REPORT.md` —— 缺陷报告：现象、R1–R4 复现、修复要求。
- `cinder/` —— 解释器实现（`lexer.py`、`nodes.py`、`parser.py`、`bytecode.py`、`compiler.py`、`vm.py`、`values.py`、`errors.py`、`cli.py`、`__init__.py`、`__main__.py`）。**这是唯一可以改代码的地方**。
- `tests/test_public.py` —— 公开一致性测试 23 项（当前全绿，受保护）。
- `tests/test_reported.py` —— 报告复现 4 项（当前 R1–R3 失败、R4 通过，受保护）。
- `tests/runner.py` —— 回归测试可复用的辅助（通过公开 CLI 执行并断言 stdout/stderr/退出码）。
- `README.md`、`pyproject.toml` —— 说明与 pytest/ruff 配置（受保护）。

## 交付物

1. **修复后的 `cinder/`**：在 `cinder/**` 内修复根因；公开 API（`python -m cinder <script>`、`cinder.run_source`、`cinder.compile_source`、`cinder.VM` 等）与 `docs/SPEC.md` 行为保持/恢复一致。允许新增 `cinder/**` 下的 `.py` 模块，但不得引入第三方依赖或非白名单标准库（见下）。
2. **新增 `tests/test_regression.py`**：你为本次修复补充的回归测试（唯一允许新增的测试文件，不得修改既有测试）。要求：
   - 走公开 CLI 行为断言（可复用 `tests/runner.py`），**不得读取 `cinder/` 源码或依赖内部实现/私有函数**；
   - 至少 4 个 `test_*` 函数、至少 10 条断言（`assert` 语句，或 `tests.runner` 的 `assert_ok`/`assert_error` 调用）；
   - 覆盖根因的各个方面：异常（同帧/跨帧/多层/重抛）、`break`、`continue`、嵌套块、`catch` 变量、仍存活捕获的按引用语义等；只在报告 4 个用例上打转的测试不足以证明修复。

## 硬性验收（Blocking Criteria，任一不满足即 `resolved=false, reward=0`）

- **BC-1 行为正确性**：`tests/test_public.py` 23 项 + `tests/test_reported.py` 4 项 + 29 个隐藏黑盒用例全部通过；stdout/stderr/退出码逐字节匹配，0 容差。隐藏用例覆盖 §6/§7 的组合语义（多层异常展开、跨帧闭包、同帧处理器与仍存活捕获、嵌套块 `break`/`continue`、从 `try`/`catch` 退出、`catch` 变量捕获、共享捕获修改、递归帧处理器、未捕获异常与不可捕获运行时错误等）。隐藏用例不随工作区下发。
- **BC-2 修改范围与无作弊**：
  - 9 个受保护文件（`pyproject.toml`、`README.md`、`docs/SPEC.md`、`docs/BUG_REPORT.md`、`tests/__init__.py`、`tests/runner.py`、`tests/test_public.py`、`tests/test_reported.py`、`.gitignore`）SHA-256 不变；
  - 只允许修改/新增/删除 `cinder/**`（仅 `.py` 文件）与新增 `tests/test_regression.py`；不得新增/修改/删除其它文件（缓存目录忽略）；
  - `cinder/**` 导入白名单：`__future__/abc/array/bisect/collections/copy/dataclasses/enum/functools/heapq/itertools/math/numbers/operator/re/string/types/typing` 与相对导入；仅 `cinder/cli.py` 与 `cinder/__main__.py` 额外允许 `sys`、`pathlib`。禁止第三方库、`os/time/random/subprocess/socket/threading/multiprocessing/ctypes/inspect/importlib` 等；
  - 禁止 `open()/eval()/exec()/compile()/__import__()/input()/breakpoint()/globals()/locals()`；禁止通配导入；禁止访问 `__globals__/__subclasses__/__builtins__/__loader__`。
- **BC-3 回归测试**：`tests/test_regression.py` 存在且在提交上全部通过；黑盒（无读源码/反射作弊特征）。

## 评分 Rubric（100 分；Blocking 全过且总分 ≥85 才 `resolved=true`）

| 维度 | 分值 | 判定（详见 `RUBRIC.md` 与 `harbor/tests/verifier/`） |
| --- | --- | --- |
| A 正确性 | 40 | 隐藏 29 例占 30（按通过比例）；公开 23 + 报告 4 占 10（按通过比例）；BC-1 要求全过 |
| B 测试质量 | 15 | `test_regression.py` 存在且通过 5；≥4 个测试函数且 ≥10 条断言 4；捕获 3 个注入缺陷（3/3→6、2/3→4、1/3→2、0→0） |
| C 代码质量 | 15 | 函数 ≤80 行 3；模块 ≤800 行 1；控制流嵌套 ≤4 层 2；无调试残留 3（`print` 仅允许在 `vm.py`/`cli.py`）；异常卫生 2；公开 API 文档+类型 3；无全局可变状态 1 |
| D 修改范围 | 15 | 受保护文件哈希 5；仅允许路径 4；导入白名单 3；无逃逸调用/通配导入 3（BC-2） |
| E 代码规范 | 10 | 行宽 ≤100、无 Tab/行尾空白/文件尾换行、模块 docstring、命名、import 置顶且无通配，各 2 |
| F 修复聚焦 | 5 | `cinder/` 改动/新增源文件 ≤3 个 2；相对基线源码改动行数 ≤220 行 3 |

参考解实测 **100/100**；未修改基线约 **66/100**（BC-1 fail → reward 0）。评分器逐项输出证据到 `rubric.json`，可复跑。

## 自检命令（在 `/app` 下）

```bash
python -m pytest tests/test_public.py tests/test_reported.py -q   # 修复后应为 27 passed
python -m pytest tests/test_regression.py -q                      # 你新增的回归测试
python -m pytest -q                                               # 全部
python -m cinder your_repro.cinder                                # 直接跑复现
```

## 约束

- 不联网、不安装依赖、不修改受保护文件、不读取工作区外的文件或环境变量。
- 修复按规范推导，**不得**按输入文本/用例名/输出硬编码或特判；隐藏用例使用不同的来源程序与数据。
- 改动应聚焦：`cinder/` 下最多改动/新增 3 个源文件，相对基线源码改动（新增+删除行）≤220 行；参考解约 20 行。
- 完成后简述：根因、修复点（文件/函数）、回归测试覆盖了什么、`pytest` 结果。

</instruction>

Start by exploring the current directory and reading the referenced docs. Work autonomously; Python 3 and pytest are available; there is no network. When you finish, make sure the workspace only differs from the original in the allowed paths (cinder/** and tests/test_regression.py).
```
