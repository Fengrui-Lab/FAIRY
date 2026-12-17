# Jev integration: modes, changes, and verification

Updated 2026-12-09. Start here for this branch; the original research logs describe historical experiments, not the current command defaults.

## Provenance and change map

Branch: `codex/jev-fixes03`. Base: Han's `FAIRY-1.0-Tool_Error_Prompt_LLM_Fixes03` (`1e71d132a80c2819180ba805b95cb4e8d7cd29c2`). Imported Jev source: `jev-L3` (`e28eba97a1103ae67148b3064e6dfc638fb943a4`).

| Area | Files / responsibility |
|---|---|
| Mode entry points | `fairy/cli.py`, `fairy/controllers/agent_builder.py`: flags, controller registration, provider checks |
| Jev decision layer | `fairy/agents/jev/jev_agent.py`: snapshot/history, full/reflex/selective routing, lean memory, plans and budget |
| Observation and argument representation | `fairy/agents/jev/snapshot.py`, `menu.py`: code-built facts and discrete choices |
| Completion checks | `fairy/agents/jev/done_check.py`, optional integration in `fairy/agents/agent/agent.py` |
| Alternative LLM-led mode | `fairy/agents/jev/llm_driven_agent.py`: the LLM may call `ask_jev` |
| Provider integration | `fairy/agents/llm/typesafe_client.py`, `base_llm.py`, `openai_llm.py`, `deepseek_client.py` |
| Tasks and results | `fairy/controllers/engine.py`, `run_artifacts.py`, `fairy/scenarios/scenario.py`: task override, recovered kg, telemetry |
| Current four-condition protocol | `scripts/jev_baseline_suite.py`: prepare, run, resume and summarize |
| Historic experiment runners | `scripts/jev_run_l3mini.py`, `jev_run_small15.py`, `jev_compare_*`: original experiments; not the current protocol |

Inspect the imported changes with `git diff 1e71d132 -- fairy scripts tests pyproject.toml`; inspect this uncommitted review with `git diff`. `git status --short` also lists new files which ordinary `git diff` does not show. No automatic merge, commit, or push was performed by this review.

## Four evaluated modes

| Suite setting | Controller/provider | Additional routing flags |
|---|---|---|
| `llm_only` | `farm_baseline_react` / `deepseek` | No Jev model or fallback |
| `jev_only` | `farm_jev` / `typesafe` | No fallback model |
| `reflex_selective` | `farm_jev` / `typesafe` | `--hybrid-mode reflex_selective --fallback-provider deepseek --fallback-model deepseek-chat` |
| `our_hybrid` | `farm_jev` / `typesafe` | `--hybrid-mode full --fallback-provider deepseek --fallback-model deepseek-chat --fallback-memory lean --plan-note true --budget-note true` |

The suite sets confidence to 0.4, snapshot state, A2A=false, detail=true, no structured library, 300 tool calls, seed 0 and one repeat. Plain CLI defaults differ: confidence is 0.6, done-check is off for ordinary LLM agents, and plan/budget notes are off. Use the suite for the measured configuration.

`full` permits the fallback LLM to choose a different tool. `reflex_selective` also permits reselection, and routes decisions requiring generated arguments to the LLM. Historical `reflex` instead keeps Jev's selected tool for low-confidence argument filling; it is not the evaluated selective mode or a certified full reproduction of the paper.

Other supported configurations:

- `--jev-state history`: full-history ablation, subject to input limits; snapshot is the default.
- `farm_llm_jev` with a normal LLM provider and `--jev-model jev-1.14.0`: LLM-led `ask_jev` mode, not Jev-only and not the main Hybrid. `--jev-prompt-note true` explains that optional tool.
- `--fallback-memory full`: historical fallback memory. Lean/plan/budget options belong to `farm_jev`.
- Knowledge B, B+P, B+G(v1), B+O and detail=true are separate from routing modes. The current results use detail=true. The dynamic Hybrid advisor note is not the B+P library condition.

## Run from the repository root (PowerShell)

Install the project with its `jev` and `experiments` extras in your Python environment. The commands below use the existing `.venv`. Set `DEEPSEEK_API_KEY` for LLM-only; `TYPESAFE_API_KEY` for Jev-only; both for Hybrid/selective. The TypeSafe client sends `X-Region: CN` by default; `TYPESAFE_REGION` can override it. Never commit credentials.

Prepare a **new** output directory; this does not call a model:

```powershell
.venv/Scripts/python.exe scripts/jev_baseline_suite.py --output-root validation_runs/my_four_baselines --prepare --jev-model jev-1.14.0 --repeats 1 --oracle-baselines validation_runs/jev_fixes03_audit/oracle_baselines
```

The Oracle directory above is local to this workspace. On a fresh checkout, generate matching Oracle baselines first; see [replication instructions](../replication/README.md). The manifest stores task text, task hashes, Oracle hashes and a code fingerprint. The suite's model default is `jev-latest`; pin the explicit version as above for comparisons with the saved results.

Run exactly one condition (these commands make paid API calls):

```powershell
.venv/Scripts/python.exe scripts/jev_baseline_suite.py --output-root validation_runs/my_four_baselines --run --settings llm_only
.venv/Scripts/python.exe scripts/jev_baseline_suite.py --output-root validation_runs/my_four_baselines --run --settings jev_only
.venv/Scripts/python.exe scripts/jev_baseline_suite.py --output-root validation_runs/my_four_baselines --run --settings reflex_selective
.venv/Scripts/python.exe scripts/jev_baseline_suite.py --output-root validation_runs/my_four_baselines --run --settings our_hybrid
```

Omit `--settings` to run all four, or supply a comma-separated list without duplicates. Use one runner process per output root; `--workers` controls concurrency inside it. Running again retains recorded finished/failed/timeout attempts; it does not silently replace poor model results. A code change requires a fresh preparation/output root. Do not try to resume the archived December 8 manifest after these code fixes.

Summarize existing artifacts without model calls:

```powershell
.venv/Scripts/python.exe scripts/jev_baseline_suite.py --output-root validation_runs/my_four_baselines --summarize
.venv/Scripts/python.exe -m fairy.cli --help
```

Prepare/run are separate from evaluation. Use the existing trace-replay workflow in the replication instructions for FOS and terminal-state checks. Scripts inside a historical result folder's `audit_helpers` are provenance snapshots and can contain fixed paths or write back into that batch; they are not generic supported run entry points.

## Results and documentation

- [Final English report](results/four_baselines_single_2026-12-08/REPORT.en.md): 80 selected results and limitations.
- [Chinese summary](results/four_baselines_single_2026-12-08/REPORT.zh-CN.md), [manifest](results/four_baselines_single_2026-12-08/manifest.json), [results](results/four_baselines_single_2026-12-08/results.json).
- [Migration details in Chinese](MIGRATION_GUIDE.zh-CN.md).
- [Original research review](review.md), [better Hybrid](better_hybrid.md), [progress](PROGRESS.md), [Chinese translation](PROGRESS.zh-CN.md): historical evidence, retained unchanged.
- Earlier `results/deepseek_2026-12-07` is retained as LLM repeat-selection evidence, not the final four-condition table.
- Superseded preparation/status reports moved to `D:/coding/Farm/文档/FAIRY-jev-fixes03/intermediate-2026-12-09`. Its `MOVE_MANIFEST.json` records original paths and SHA-256 hashes. These external files are local archives and will not accompany a Git clone.

## Review fixes and verification (2026-12-09)

Small corrections only; existing runs, farm physics, scoring formulas, prompts and routing policy were not changed:

1. Validate a preparation manifest before writing task files, preventing rejected preparation from changing previous task evidence.
2. Reject duplicate suite settings before starting workers, preventing duplicate jobs for one cell.
3. Parse plan/budget booleans with the standard strict parser; clarify selective-mode CLI help.
4. Preserve missing OpenAI Responses usage as unknown instead of inventing zero measured tokens.
5. Pin byte-hashed structured-knowledge JSON files to LF via `.gitattributes`. Their bytes match committed content and original hashes; no knowledge content was changed.
6. Make offline tests independent of a real Qwen key and Windows' default GBK encoding. Ignore the local `jev key.txt` credential file.

Offline verification command:

```powershell
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_time_control_migration.py -q --tb=short
```

The excluded module imports `scripts/fullseason/build_time_control_references.py`, absent from both the base commit and this checkout. This is an unresolved inherited test dependency, not a passing/skipped test disguised as validation. The repository cannot currently claim an unqualified full-suite pass. AnyIO also emits a pytest deprecation warning.

Final result: **232 tests passed, 933 subtests passed**, one dependency deprecation warning. `git diff --check` passed; the Git index has no unmerged entries, and Python sources have no conflict markers. Current report source hashes and knowledge-resource hashes were verified. Remote branch heads were not fetched, so this is a local conflict check rather than a guarantee about a future merge. The deletion of `JEV_NETWORK_DIAGNOSTIC.zh-CN.md` already existed when this review started and was left untouched.

The Hybrid replay mismatch was resolved on 2026-12-09; [the new audit](results/four_baselines_single_2026-12-08/REPLAY_RESOLUTION.en.md) matches 80/80 terminal outcomes. Subsequent offline verification passed 234 tests and 933 subtests. Known experimental limitations remain: Jev-only action loops and early completion; a two-refusal completion safeguard rather than guaranteed task completion; no proof of strict REFLEX reproduction. Passing offline tests does not establish universal bug-freedom or online provider availability. No new paid experiments were launched by this review.

## A2A 迁移更新（2026-12-12）

Jev/Hybrid 专家扩展已迁入，离线验证与边界说明见 [A2A 迁移报告](A2A_MIGRATION_2026-12-12.zh-CN.md)。原四组结果仍为非 A2A；尚未启动本基底在线 A2A 实验。
