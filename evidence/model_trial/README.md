# model_trial/ — 强模型试做原始记录

本目录保存 **真实运行** 的强模型试做记录（不是编造或转述）：提示、每步工具调用与输出、最终补丁/改动文件、原样判分。摘要见根目录 [`MODEL_TRIAL.md`](../../MODEL_TRIAL.md)。

## 主试做（本目录顶层文件）

| 文件 | 内容 |
| --- | --- |
| `prompt.md` | 试做协议：系统提示 + 用户提示（`harbor/instruction.md` 原文）+ 工具定义说明 |
| `transcript.jsonl` | 完整对话（每步：assistant 文本/工具调用、工具输出、耗时、token、finish_reason） |
| `model_meta.json` | 模型、协议参数、步数、耗时、token 用量、finish_reason、sandbox 路径 |
| `submission/trial.diff` | 相对 starter 的全部改动（unified diff） |
| `submission/changed_files.json` | 改动/新增/删除文件清单 |
| `submission/files/**` | 模型提交的完整改动文件（`cinder/compiler.py`、`cinder/vm.py`、`tests/test_regression.py`） |
| `submission/test_regression.py` | 模型新增的回归测试（便于直接查看） |
| `verifier_result.json` / `verifier_summary.txt` | 用交付自带 verifier 对模型最终工作区原样判分的结果 |
| `report.md` | 试做报告：结果、各维得分、逐步日志、assistant 备注 |
| `provenance.txt` | 运行环境、协议、隔离与诚实性声明 |

**主试做结果**：DeepSeek V4.1 Flash Agent（`deepseek-v4.1-flash-agent`，agentic，40 步预算）——**94.00/100，resolved=true，reward=1**；隐藏 29/29、公开+报告 27/27；范围/质量/规范/聚焦全过；测试质量 9/15（8 函数/9 断言点，捕获 2/3 注入缺陷）。模型在第 40 步做收尾校验时触达步数上限，未输出最终总结；按原样工作区判分，未做任何人工调整。

## 其他运行

| 目录 | 模型/协议 | 结果 |
| --- | --- | --- |
| `runs/agent-run1/` | DeepSeek V4.1 Flash Agent，agentic；40 步上限（未输出总结，按最终工作区判分） | 94.00/100，resolved=true，reward=1；隐藏 29/29、公开+报告 27/27；回归 8 函数/9 断言点、捕获 2/3 缺陷 |
| `runs/flash-base/` | `deepseek-v4.1-flash`（非 agent 变体对照）；20 分钟预算耗尽 | 50.31/100，resolved=false，reward=0；隐藏 9/29、公开+报告 0/27；范围 fail（遗留 `tmp_r4.cinder`）、无回归测试；因一次错误编辑引入 `throw` 死循环未恢复 |

各目录均含完整 `prompt.md`、`transcript.jsonl`、`submission/`、`verifier_result.json`、`report.md`、`provenance.txt`。`MODEL_TRIAL.md` 的“第二 run / 第三 run”逐条汇总。

## 复现说明

- 试做在**隔离沙箱**中进行：沙箱是 starter 工作区的全新副本，不含参考解、隐藏用例、注入缺陷、verifier 或交付仓历史；工具层对 `../`、盘符、`/app`、`clawhunt`/`deliveries`/`state` 路径、`$env:` 与网络命令做拦截。
- 模型只看到 `harbor/instruction.md` 原文与工作区内的 `docs/BUG_REPORT.md`、`docs/SPEC.md`、`cinder/` 等；看不到 `harbor/solution/`、`harbor/tests/`。
- 判分直接调用 `harbor/tests/verifier/run_verifier.py --submission <试做后的沙箱>`，与交付验收同一入口、同一隐藏用例与阈值。
- 试做协议（步数/预算/温度/最大输出）与模型名记录在 `model_meta.json`；token 用量与 finish_reason 亦为网关原始返回。
- 运行器：`scripts/model_trial_runner.mjs`（本次实际使用的脚本，脱敏为读 `MY_API_KEY` 或 `--credentials <yaml>`；输出默认写到 `tmp/clawhunt-22980-trials/`）。判分命令：`python harbor/tests/verifier/run_verifier.py --submission <trial>/app --out <trial>/verifier_result.json --reward-dir <trial>/reward`。
- 本机无 Docker，试做未在 Harbor 容器内运行；沙箱与判分在同一 Windows/Python 3.14 环境完成。
