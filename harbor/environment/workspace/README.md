# Cinder

Cinder 是一个小型动态语言：词法/语法分析 → 字节码编译 → 栈式虚拟机，支持一等函数与闭包
（upvalue 捕获）、列表、`while`/`break`/`continue`、`throw`/`try`/`catch`。
实现为纯 Python 标准库、零第三方运行时依赖。

当前仓库带有一个**闭包生命周期相关的已知缺陷**，详见 [`docs/BUG_REPORT.md`](docs/BUG_REPORT.md)；
语言的权威口径见 [`docs/SPEC.md`](docs/SPEC.md)。修复任务与验收要求见 `TASK.md`（Harbor 下为
`instruction.md`）。

## 快速开始

```bash
python -m cinder path/to/program.cinder    # 运行一个脚本（退出码 0/1/2）
python -m pytest -q                         # 公开测试 + 报告复现
python -m pytest tests/test_public.py -q    # 23 passed（当前）
python -m pytest tests/test_reported.py -q  # 3 failed, 1 passed（当前，即待修复缺陷）
```

## 目录

| 路径 | 作用 |
| --- | --- |
| `cinder/` | 解释器实现：`lexer.py`、`nodes.py`、`parser.py`、`bytecode.py`、`compiler.py`、`vm.py`、`values.py`、`errors.py`、`cli.py`。**唯一可以修改源码的地方** |

| `tests/test_public.py` | 公开一致性测试（23 项，当前全绿），受保护 |
| `tests/test_reported.py` | `docs/BUG_REPORT.md` 的 4 个最小复现（R1–R3 当前失败），受保护 |
| `tests/runner.py` | 测试辅助：通过公开 CLI 跑一段源码并断言 stdout/stderr/退出码 |
| `docs/SPEC.md` | 语言规范（权威口径） |
| `docs/BUG_REPORT.md` | 缺陷现象、复现与修复要求 |
| `pyproject.toml` | pytest / ruff 配置（受保护） |

## 写回归测试

新增 `tests/test_regression.py`，通过公开 CLI 行为断言（可复用 `tests/runner.py`）：

```python
from tests.runner import assert_ok

def test_my_case() -> None:
    assert_ok("print(1 + 1);", "2\n")
```

不要读取 `cinder/` 源码或依赖内部实现细节（隐藏验收会把你的回归测试跑在注入缺陷的变体上，
只按行为判定）；详细要求见 `TASK.md`。
