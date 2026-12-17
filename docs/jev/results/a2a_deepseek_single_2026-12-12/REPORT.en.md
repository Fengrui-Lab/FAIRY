# DeepSeek A2A on FAIRY Fixes03
**12 December 2026 · 20 L3-mini scenarios · One run per method per scenario**

**A2A Jev experts harvested all 20 scenarios. Hybrid experts used 22.9% fewer tokens and eliminated hand-backs, but had lower mean yield and one zero-harvest run.**

## Setup

- **Manager:** `deepseek-chat`, thinking disabled, for both methods.
- **Jev experts:** one Jev expert per app; uncertain or stuck jobs return to the manager.
- **Hybrid experts:** Jev handles routine actions; a local `deepseek-chat` takes over when needed and writes next steps. Memory and plans reset for each job.
- **Shared protocol:** `jev-1.14.0` (CN), original Chinese detailed briefings, no structured library, seed 0, temperature 0.1, 8,192 output tokens, 300 global tool-call budget, 10 calls per expert job, 3,600-second timeout.

## Results

| Metric | A2A Jev experts | A2A Hybrid experts |
|---|---:|---:|
| Full harvest | **20/20** | 19/20 |
| Mean recovered grain | **7,447.81 kg** | 7,097.77 kg |
| Mean grain loss | **6.22%** | 10.52% |
| Median grain loss | **5.87%** | 6.44% |
| Mean total tokens | 5.61M | **4.33M** |
| Mean runtime | 3.36 min | **3.08 min** |
| Mean delegated jobs/run | 107.3 | **83.0** |
| Jobs handed back to manager | 213/2,146 (9.9%) | **0/1,659** |

Hybrid's mean yield was 4.7% lower. Its zero-harvest case was **dryer capacity / batch harvest and storage** (`scenario_full_season_hb_dryer_capacity_batch_harvest_storage`: 0/64 ridges, 0 kg). This result was retained without rerunning.

## Relation to the earlier four baselines

| Method | Architecture | Mean recovered grain |
|---|---|---:|
| LLM-only | Single agent | 7,170.89 kg |
| Jev-only | Single agent | 0.00 kg |
| REFLEX selective | Single agent | 7,111.78 kg |
| Hybrid | Single agent | 7,457.68 kg |
| A2A Jev experts | Manager + app experts | 7,447.81 kg |
| A2A Hybrid experts | Manager + app experts | 7,097.77 kg |

The task texts match the earlier baseline manifest. A2A Jev's mean yield was close to the earlier single-agent Hybrid. These are single-run observations, not evidence of statistical superiority.

## Validation and interpretation

**40/40 runs recorded; 40/40 terminal replays matched within 1e-6; no API error events; no repeated attempts.** Full harvest means every ridge was harvested, not that every storage or task requirement was satisfied. All runs returned `agent_finished`, including the zero-harvest case.

Grain loss is calculated per scenario against the frozen baseline oracle, then averaged. Tokens include the manager and all experts; they are not monetary cost. A full pure-LLM-expert control was not run.

Manos's historical results used gpt-6-luna, English tasks and an older environment. His 19-scenario set excludes the mixed-stress scenario included here, so those figures are not a matched comparison.

**Evidence:** [configuration](manifest.json), [per-scenario results](results.json), [statistics](statistics.json), [batch replay checks](batch_replay_checks.json), [pilot replay checks](smoke_replay.json).

## Supplement: results after excluding unsuccessful runs

This **post-hoc, per-method sensitivity analysis** excludes runs with zero/missing/non-finite recovered yield, abnormal or unsuccessful termination (including errors, timeouts and budget exhaustion), or incomplete harvest. A retained run must finish normally, recover positive grain and harvest every ridge. Tool warnings alone are not exclusion criteria; full harvest does not certify every storage requirement. Original results above remain the primary results.

| Method | Retained / planned | Excluded | Mean recovered grain | Mean grain loss | Mean total tokens |
|---|---:|---:|---:|---:|---:|
| LLM-only | 19/20 | 1 | 7,548.30 kg | 5.55% | 4.75M |
| Jev-only | 0/20 | 20 | N/A | N/A | N/A |
| REFLEX selective | 18/20 | 2 | 7,449.04 kg | 6.00% | 4.97M |
| Single-agent Hybrid | 20/20 | 0 | 7,457.68 kg | 6.37% | 3.15M |
| A2A Jev experts | 20/20 | 0 | 7,447.81 kg | 6.22% | 5.61M |
| A2A Hybrid experts | 19/20 | 1 | 7,471.33 kg | 5.81% | 4.46M |

**Interpretation:** the retained scenario sets differ between methods, so this table is not a matched-scenario comparison and can favor methods whose difficult failures were removed. Jev-only retains no runs; its filtered averages are undefined, not zero. Consequently, there is no non-empty scenario set passing these criteria across all six methods. Token means use only retained runs with complete, positive token usage.

Exclusion decisions and exact aggregates are saved in [filtered results audit](filtered_results_audit.json). No raw runs were deleted or rerun.
