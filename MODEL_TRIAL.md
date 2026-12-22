# MODEL TRIAL — 强模型试做结果（摘要）

> 原始记录：`evidence/model_trial/`（主试做：提示、完整 transcript、补丁/改动文件、判分 JSON 与摘要、provenance）；`evidence/model_trial/runs/`（追加运行）。以下数字全部来自交付自带 verifier 对**模型最终工作区原样判分**，未做人工调整。试做运行器：`scripts/model_trial_runner.mjs`（本次实际使用的脚本，已脱敏为读 `MY_API_KEY` / `--credentials`；协议与参数见各 `provenance.txt`）。

## 主试做（agentic，DeepSeek V4.1 Flash Agent）

| 项 | 值 |
| --- | --- |
| 模型 | **DeepSeek V4.1 Flash Agent**（`deepseek-v4.1-flash-agent`，OpenAI 兼容 function-calling，agent 模式） |
| 协议 | 上限 48 步 / 22 分钟；工具：`bash`（Windows PowerShell 5.1，隐藏窗口）、`read_file`、`write_file`、`edit_file`、`list_files`；隔离沙箱只给 `harbor/instruction.md` 原文 + starter 工作区；看不到参考解、隐藏用例、注入缺陷、verifier | 
| 运行 | 2026-12-22 14:33–14:39（**28 步 / 340 s**，`finish_reason=stop`）；tokens：prompt 638,995 / completion 19,718；temperature 0，`reasoning_effort=low`，`max_tokens=16384` |
| 结果 | **96.00/100，resolved=true，reward=1**；隐藏 **29/29**、公开+报告 **27/27**；范围 15/15、代码质量 15/15、规范 10/10、聚焦 5/5；测试质量 **11/15** |
| 改动 | 仅 `cinder/compiler.py`、`cinder/vm.py` 修改（2 文件、+8/−2 = 10 行）并新增 `tests/test_regression.py`；工作区干净（无越界/临时文件） |
| 回归测试 | 8 个 `test_*` 函数、**9 条断言点**（7 次 `assert_ok` + 2 次 `assert_error`）；捕获 **3/3** 注入缺陷（分别 1/1/2 项失败） |
| 失分 | 仅 B2：断言点 9 < 10 → 4 分未得；其余全满。B1=5、B3=6 |
| 诚实记录 | 模型在最终报告中自述“8 tests, 10 CLI-level assertions”“35 passed”；verifier 实测为 **8 函数 / 9 断言点**（AST 计数 `assert` 语句与 `assert_ok`/`assert_error` 调用；`assert_ok` 5 次 + `assert_error` 2 次 + 另 2 次 `assert_error` 调用，共 9），故 B2 记 0。其 `35 passed` 为 23 公开 + 4 报告 + 8 回归，与 verifier 的公开+报告 27/27、回归 8 项通过一致 |

**模型最终报告（节选，逐字）**：

> Captured locals are represented by *open* `Upvalue` objects that point at a stack slot. They must be **closed** (value copied out) whenever their lexical scope is left, otherwise the escaping closure keeps aliasing a slot that later code reuses for other locals. The VM already closed upvalues on the normal paths (block end via `OP_CLOSE_UPVALUE`, `return`), but not on the three **abrupt** paths:
> 1. `cinder/vm.py::VM._raise` — when unwinding into a same-frame `catch` it rewound the stack with `del self.stack[height:]` without closing the upvalues that lived above that height; when popping a frame it dropped the frame's stack window without closing any upvalues the frame still owned.
> 2. `cinder/compiler.py::Compiler._exit_scopes_to` — `break`/`continue` emitted a plain `OP_POP` for every skipped local, even for locals the compiler had marked `is_captured`, so their upvalues stayed open over reused slots.
>
> Fix (2 files, ~6 changed lines) … Reverting the compiler hunk alone fails 4 regression tests; reverting the VM hunks fails up to 3 … `python -m pytest -q` → **35 passed** …

**过程**：3–8 步读规范/缺陷报告/编译器/VM/字节码并复现；第 6–7 步完成两处修复；第 8 步 27/27；第 9–13 步自造压力程序覆盖多层展开、嵌套块、共享捕获、跨帧；第 14–18 步写 8 项回归并用“人为回退补丁块”验证能抓到两类缺陷；第 19–24 步清理临时文件、检查改动范围/行宽/行数；第 25–28 步最终 pytest 并输出总结。完整过程见 `evidence/model_trial/transcript.jsonl` 与 `report.md`。

## 第二 run（agentic，同一模型，40 步上限）

| 项 | 值 |
| --- | --- |
| 运行 | 2026-12-22 14:23–14:31，**40 步 / 447 s** 触达步数上限（`finish_reason` 为空，未输出最终总结）；tokens：prompt 976,384 / completion 37,856 |
| 结果 | **94.00/100，resolved=true，reward=1**；隐藏 29/29、公开+报告 27/27；范围/质量/规范/聚焦全过；测试质量 **9/15** |
| 改动 | 同样只改 `cinder/compiler.py`、`cinder/vm.py`（2 文件、+8/−3 = 11 行）+ 新增 `tests/test_regression.py`；工作区干净 |
| 回归测试 | 8 函数 / 9 断言点；捕获 **2/3** 缺陷（捕获 `continue` 与 `first-scope`，未捕获 `close-only-first-slot`）→ B3=4、B2=0 |
| 诚实记录 | 触达 40 步上限时正在做最后的 ruff/行数检查，未再输出总结；按原样工作区判分。完整记录见 `evidence/model_trial/runs/agent-run1/` |

## 第三 run（非 agent 变体对照，`deepseek-v4.1-flash`）— 失败，如实记录

| 项 | 值 |
| --- | --- |
| 运行 | 2026-12-22 14:23–14:44，**27 步 / 1201 s**（20 分钟预算耗尽，`finish_reason=budget_exceeded`，未输出总结）；tokens：prompt 526,218 / completion 2,746 |
| 结果 | **50.31/100，resolved=false，reward=0**；隐藏 **9/29**；公开+报告 **0/27**（多条 `throw` 用例死循环，pytest 在 120 s 超时后被进程树清理并判失败）；范围 11/15（遗留越界临时文件 `tmp_r4.cinder` → BC-2 fail）；无 `tests/test_regression.py`（BC-3 fail）；BC-1 fail |
| 失败原因 | 第 8 步一次 `edit_file` 误删 `VM._raise` 的 handler 分支与 `frames.pop()`，使 `throw` 落入 `while True` 死循环；随后多轮自检命令均 120 s 超时（并留下孤儿子进程，已清理），模型把预算用于排查环境/语法，未回滚到正确版本；另遗留临时文件 `tmp_r4.cinder`。 |
| 备注 | 这是同网关非 agent 变体的单次对照，**不**计入“强模型可解”主结论（主结论由两次 agent run 支撑）。它同时验证：verifier 对“会挂死”的提交能在约 5.5 分钟内完成判分（超时按进程树终止，不卡死），并如实给出 50.31 分与全部失败明细。完整记录见 `evidence/model_trial/runs/flash-base/`。 |

## 结论

- **可解性**：带工具的强模型（DeepSeek V4.1 Flash Agent）两次独立试做均通过全部 29 个隐藏用例、全部 27 项公开+报告测试，并保持范围/质量/规范全过（96.00 与 94.00，`resolved=true`）；说明题目对当前主流 coding agent 可解，且根因（upvalue 生命周期 + 异常/跳转退出路径）可被真实诊断与修复。
- **区分度**：两次 agent run 都在测试质量失分（断言点 9 < 10；一次只捕获 2/3 注入缺陷），说明 Rubric 不是“修好就满分”，而是对回归测试的覆盖与缺陷捕获有真实要求；主 run 的自述（10 断言）与 verifier 计数（9）不一致，也说明机检口径独立于模型自报。
- **难度**：隐藏 29 例要求精确的“handler 高度之上关闭、之下保持按引用、整帧先关后弹、break/continue 关闭全部跳过作用域”语义；基线 13/29、三个“看似修好”的部分修复变体分别 28/26/24；朴素整帧关闭会在 R4 与 guard 用例失败。非 agent 变体因一次错误编辑引入死循环后未能恢复。

## 局限

- **模型可用性**：本机凭证可用的强模型只有 DeepSeek 系；同一网关的 `claude-opus-5-5`、`gpt-6.2-sol`、`gpt-6.2-astra`、`claude-sonnet-5-5`、`claude-haiku-5-5` 均返回 `403 INSUFFICIENT_BALANCE`，`deepseek-v4.1-flash-official` 与直连 `deepseek-v4-pro` 返回 `402`；未编造其他模型结果。
- **环境**：试做在本地隔离沙箱 + 同一 `run_verifier.py` 上完成，未走 Harbor 容器（本机无 Docker）；沙箱与判分均为 Windows 11 x64 / Python 3.14.0。
- **样本量**：2 次 agent run + 1 次非 agent run，未做多次重复的统计置信区间；主试做在 28 步内完成，第二 run 40 步上限，均未人工干预补丁内容。
- **判分**：分数即 verifier 输出；模型自报数字与实测不一致处已如实列出（见主试做“诚实记录”）。
