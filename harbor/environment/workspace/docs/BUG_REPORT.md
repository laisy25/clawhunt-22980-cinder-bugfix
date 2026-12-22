# Bug 报告：闭包在作用域异常退出后读到错误的值

- 状态：Open
- 影响：Cinder 解释器（`cinder/compiler.py`、`cinder/vm.py` 及其它 `cinder/**`）
- 复现：`python -m pytest tests/test_reported.py -q`（当前 3 failed, 1 passed）
- 规范：`docs/SPEC.md` 是权威口径，尤其是 §6（闭包生命周期）与 §7（异常展开）。

## 现象

闭包按引用捕获变量。只要作用域走**正常退出路径**（块尾、函数返回），行为都正确：每个闭包保留各自的值，见 `tests/test_public.py`。

但当包含被捕获变量的作用域是通过**异常展开**、**`break`** 或 **`continue`** 退出时，之后调用逃逸出去的闭包会读到**别的值**：

- 看起来像是闭包仍然指着原来的栈槽，而那个槽位已经被后续的局部变量/临时值复用了；
- 有时错误值恰好是“抛出点之后重新声明/赋值的某个局部变量”，有时多个闭包会一起读到同一个“最后一个值”；
- 同样的写法，只要把 `throw` 换成正常走到块尾、或把 `break`/`continue` 换成正常循环结束，就是对的。

`tests/test_reported.py` 是最小复现（R1–R3 当前失败；R4 当前通过，修复后必须继续通过）：

| 编号 | 场景 | 期望 | 当前实际 |
| --- | --- | --- | --- |
| R1 | `try` 块内创建闭包后 `throw`，同帧 `catch`，之后重新声明局部变量 | `[1, 2, 3]` | `[2, 2, 3]` |
| R2 | 被调函数内创建闭包后 `throw`，调用者 `catch` 并继续使用栈槽 | `[7, 91, 92, 93]` | `[92, 91, 92, 93]` |
| R3 | 循环体内创建闭包后 `break`，循环外重新声明局部变量 | `[0, 10, 20, 111, 222]` | `[0, 10, 111, 111, 222]` |
| R4 | `try` 之前已捕获、`catch` 中继续修改的变量 | `[12, 12]` | `[12, 12]`（当前正确） |

补充观察：

- 把 R3 的 `break` 换成 `continue` 也会出错（循环里每个闭包都读到同一个被复用的槽位）。
- 异常在多层调用之间展开、`catch` 捕获变量被闭包带走、循环里嵌套块再 `break`/`continue`、`try`/`catch` 里再 `throw` 等组合也可能触发同类问题；当前报告只列了最小复现。
- 正常运行（不涉及上述退出路径）的公开测试 23 项全部通过，说明基础语义没有坏。

## 修复要求

1. 按 `docs/SPEC.md` §6/§7 从根因修复，不要针对上面几个程序做特判或输出硬编码。
2. 修复必须同时覆盖：异常展开（同帧处理器、跨帧展开、多层展开）、`break`、`continue`、以及它们与 `try`/`catch`、嵌套块、`catch` 变量、共享捕获的组合。
3. 不得破坏仍存活捕获的“按引用”语义（R4），不得破坏公开测试与其它规范行为。
4. 在 `tests/test_regression.py` 补充回归测试（见 `TASK.md` 的交付要求），覆盖你修复的根因及其边界。
5. 修改范围与代码规范要求见 `TASK.md`；`docs/`、`tests/`（除新增 `tests/test_regression.py` 外）、`pyproject.toml`、`README.md` 均为受保护文件，不得修改。

## 快速复现

```bash
python -m pytest tests/test_public.py -q      # 23 passed（当前）
python -m pytest tests/test_reported.py -q    # 3 failed, 1 passed（当前）
python -m cinder <你的复现脚本>.cinder
```
