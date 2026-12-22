# evidence/ — 原始输出索引

本目录保存 Cinder #22980 题包的全部可复核证据。所有文件由仓库内脚本在本机真实运行产生（Windows 11 x64 / Python 3.14.0；本机无 Docker，`run_verifier.py` 与 `harbor/tests/test.sh` 调用同一入口）。

| 文件 | 内容 | 产生方式 |
| --- | --- | --- |
| `tests.txt` | 参考解 pytest（42 passed）+ verifier 参考/基线摘要 + 缺陷矩阵 + 包级自检（`python -m pytest -q`） | `python scripts/run_local_check.py --write-evidence`；`python -m pytest -q` 追加 |
| `verifier_reference.json` / `.txt` | 参考解完整判分：**100.00/100，resolved=true，reward=1**（隐藏 29/29、公开+报告 27/27、缺陷 3/3、7 维明细） | `run_verifier.py --submission <reference>` |
| `verifier_baseline.json` / `.txt` | 未修改基线：**67.34/100，resolved=false，reward=0**（隐藏 13/29、公开+报告 24/27、BC-1/BC-3 fail） | `run_verifier.py --submission <baseline>` |
| `reward_reference/reward.txt` / `reward_baseline/reward.txt` | `1` / `0` | verifier `--reward-dir` |
| `mutants.txt` / `mutants.json` | 3 个注入缺陷的校准矩阵：公开+报告均 27/27；回归测试分别捕获 1/3/5 项（→ 捕获 3/3）；隐藏分别 28/26/24 通过 | `scripts/run_local_check.py` |
| `identify.txt` | 内容指纹与分组摘要（`content_fingerprint_sha256` 等） | `python identify.py` |
| `identify_check.txt` | 与同目录 30 个历史交付逐文件比对：无实质性重复（仅 1 个 boilerplate `pytest.ini` 相同） | `python identify.py --check` |
| `model_trial/` | 主试做（DeepSeek V4.1 Flash Agent，28 步，96.00）原始记录：提示、完整 transcript、补丁/改动文件、判分 JSON 与摘要、provenance；`runs/agent-run1/` 为第二次 agent 试做（40 步，94.00）；`runs/flash-base/` 为非 agent 变体对照 | 本地 agent 运行器（同 `MODEL_TRIAL.md` 协议）；`MODEL_TRIAL.md` 为摘要 |
| `MANIFEST.sha256` | 本目录全部文件的 SHA-256 | `python scripts/make_sha256sums.py` |

根目录 `SHA256SUMS` 封存 `evidence/` 之外的全部交付文件（含 `harbor/` 题包、文档、脚本、测试）。

## 关键结果一览

| 对象 | 隐藏 29 | 公开+报告 27 | 回归测试 | 缺陷捕获 | Rubric | Blocking | reward |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 未修改基线 | 13/29 | 24/27 | 不存在 | 0/3 | 67.34 | BC-1 ❌ / BC-3 ❌ | 0 |
| 参考解 | 29/29 | 27/27 | 15 项通过（16 断言点） | 3/3 | 100.00 | 全过 | 1 |
| 强模型试做 | 见 `model_trial/` | 见 `model_trial/` | 见 `model_trial/` | 见 `model_trial/` | 见 `model_trial/verifier_result.json` | 见 `model_trial/verifier_result.json` | 见 `model_trial/verifier_result.json` |

## 复跑

```bash
python scripts/run_local_check.py --write-evidence    # 重跑参考/基线/缺陷矩阵并刷新本目录
python -m pytest -q                                   # 包级自检
python -m pytest tests/test_public.py tests/test_reported.py tests/test_regression.py -q  # 在参考工作区
```
