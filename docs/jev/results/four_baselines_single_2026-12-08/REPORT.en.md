# Experiment Baselines Comparison Report — 2026-12-08

> **Update — 2026-12-09:** The replay discrepancy is resolved: a corrected same-timestamp physics guard gives **80/80 matching terminal outcomes**. Live yields and tokens are unchanged. [Resolution and new evidence](REPLAY_RESOLUTION.en.md). The December 8 text and supplementary replay metrics below are retained as the original snapshot; its unresolved-replay/79-of-80 statements are superseded by this update. Other experimental limitations still apply.

## Executive summary

**Status: all four conditions have 20 recorded executions, one per L3-mini scenario. The comparative findings remain provisional because one Hybrid terminal-state replay does not match the live result.**

This report evaluates the Jev migration onto Han's Fixes03 codebase: LLM-only, Jev-only, REFLEX selective, and our Jev–LLM Hybrid. There are 80 selected results, not 60 repetitions of L3-mini. The LLM-only condition reuses repeat 1 of an earlier batch for every scenario; the other three conditions each contribute 20 executions. No model calls or new experiments were made to prepare this report.

Hybrid has the highest observed mean recovered yield and fewer total tokens than LLM-only and REFLEX selective. Jev-only has zero recovered yield in all 20 selected runs. These observations describe this implementation and configuration; they do not establish statistical significance, monetary savings, model-intrinsic inability, or strict reproduction of the original REFLEX method.

## 1. Scope, provenance, and knowledge mode

### 1.1 Code and run provenance

| Item | Recorded value |
| --- | --- |
| Target branch | `codex/jev-fixes03` |
| Migration source | `FAIRY-Jev-LLM`, `jev-L3`, commit `e28eba97a1103ae67148b3064e6dfc638fb943a4` |
| Base branch | `FAIRY-1.0-Tool_Error_Prompt_LLM_Fixes03` |
| Main batch commit | `73f621b42098e5a9a593842d9a9498b8174ce132` |
| Reused LLM-only commit | `af94f11593813c6c429c5cbc59a5d9697a55033a` |
| Scenario source | Fixes03 canonical l3_mini_20; no separate clean-up revision supplied |
| Selection rule | All 20 scenarios, repeat 1; no selection by yield or success |
| New valid executions | 20 Jev-only + 20 REFLEX selective + 20 Hybrid |
| Infrastructure retries | 30 HTTP 451 attempts with zero tool execution were retried; all attempts retained |

The LLM reuse audit records an unchanged LLM-only implementation and matching task, budget, seed, Oracle, and knowledge configuration. The intervening changes concern Jev transport and the runner's default repeat count. See [reuse provenance](llm_reuse_provenance.json), [manifest](manifest.json), and [attempt ledger](attempt_ledger.json). The manifest explicitly says that no separate L3-mini clean-up revision was supplied: this is the canonical Fixes03 `l3_mini_20` suite, not a verified additional clean-up commit.

### 1.2 What “without library mode” means

The reference report distinguishes five knowledge conditions. Here, “library mode” refers specifically to the B+G(v1) condition discussed with the user; disabling it does not imply an empty task or the basic B condition.

| Reference mode | Knowledge input | Used here? |
| --- | --- | --- |
| B | Basic briefing; structured components empty | No |
| B+P | B plus scenario-specific plan | No |
| B+G(v1) | B plus cross-scenario structured-knowledge/v1 guidelines | No |
| B+O | B plus original L2 skill cards retrieved from other L3 scenarios | No |
| detail=true | Original full detailed briefing, replacing B | Yes, all four conditions |

All conditions receive the same scenario-specific Chinese task (`detailed_briefing=true`, `structured_briefing=null`), with A2A disabled. Hybrid's dynamic advisor plan is generated during execution; it is not the B+P knowledge condition. Jev's state snapshot, menus, and budget note are controller features, not retrieved library content. Equal task input does not mean identical model prompts or memory: these intentionally differ across controllers.

## 2. Experimental configuration and method definitions

| Setting | Value |
| --- | --- |
| Scenarios / repeats | 20 / 1 per condition |
| LLM API model | deepseek-chat |
| LLM thinking | disabled |
| Jev API model | jev-1.14.0 |
| Jev region header | X-Region: CN |
| Temperature | 0.1 |
| Maximum LLM output tokens | 8192 |
| Parallel tool calls | false |
| Run timeout / request timeout | 3,600 s / 120 s |
| Environment seed | 0 |
| Fallback confidence | 0.4 |
| Available farm tool menus | 56 per scenario; no tool missing a Jev menu in the manifest |

| Condition | Execution policy | Important boundary |
| --- | --- | --- |
| LLM-only | `farm_baseline_react`, DeepSeek chooses tools and arguments | No Jev routing |
| Jev-only | `farm_jev`, Jev selects tools and discrete argument values from menus | No LLM fallback; snapshots and done checks still apply |
| REFLEX selective | `farm_jev --hybrid-mode reflex_selective`; low tool confidence or a need to generate arguments triggers a full LLM decision | LLM can change the selected tool; not the legacy tool-preserving REFLEX adaptation |
| Hybrid | `farm_jev --hybrid-mode full`, lean fallback memory, plan note, budget note | LLM can recover from low confidence, no-change repetition, or repeated rejected completion |

Jev uses a code-built state snapshot rather than a full conversational history. In the full Hybrid, fallback confidence is evaluated over the decision's questions. Its advisor plan is cleared by an empty replacement and expires after eight actions or seven simulated days. These changes matter when comparing with the original stale-plan failure.

Completion checks are safeguards, not proof of agricultural success. Jev's internal check can reject premature completion twice; without an LLM fallback, unresolved work can still remain when the agent subsequently ends. The generic runtime `response_policy.done_check` field can be false for `farm_jev` even though this controller has its own internal checks; it should not be interpreted in isolation. The 300-call cap can also end a run before harvest.

The original legacy `reflex` mode preserves Jev's tool when asking the LLM to fill low-confidence arguments. This report evaluates `reflex_selective`, which can reselect the tool. It must be named accordingly in figures, papers, and presentations; no claim of a full REFLEX-paper reproduction is made.

## 3. Validation, aggregation, and metric definitions

### 3.1 Inclusion and replay policy

All 80 selected records have usable token accounting and no final infrastructure-error flag. Zero harvests, exhausted action budgets, premature stops, wet storage, and incomplete warehouse transfer are included. `execution=finished` means the runner completed its execution record, not that the farming objective was met. HTTP 451 attempts with no farm actions were infrastructure failures; retrying those attempts did not replace an observed poor farming trajectory.

The 60 new trajectories were replayed offline: 59 terminal outcomes matched within 1e-6 and one Hybrid outcome did not. The selected 20 LLM-only trajectories matched in the earlier replay audit. Combining those audit records gives 79/80 matching outcomes, not 80/80. Terminal checks are distinct from evaluator extrapolation: FOS may advance an unfinished crop for biological-yield scoring, but that does not mean the agent harvested it.

### 3.2 Metrics

- **Recovered yield (kg):** the live report's `recovered_yield_kg`. It can include harvested grain outside the warehouse. Actual warehouse transfer is reported separately.
- **Recovered loss (%):** for each scenario, `100 × (1 − recovered yield / corresponding Oracle recovered yield)`, followed by an equally weighted mean over 20 scenarios. It is not the ratio of group means. Oracle denominators are identical across the four conditions for each scenario. Negative losses indicate an outcome above that reference trajectory, not an invalid score.
- **All ridges harvested:** 64/64 ridges harvested. **Complete harvesting and storage:** all ridges harvested and no grain left in the machine bin or trailer. This does not guarantee safe moisture.
- **Wet-storage runs:** runs with a recorded storage warning; safety threshold in these traces is 13.5%. A low warning count is not success if no grain was harvested.
- **Total tokens:** reported input plus output usage from both providers, including repeated context and cached input. Cached input is a subset of LLM input and is never added again. A farm action may require multiple Jev requests.
- **Biological yield loss:** the evaluator's `yield_loss(%)`, potentially after extrapolation; it is not recovered loss.
- **BFCL:** this repository's exact Oracle tool-name/argument coverage, not a general benchmark score or task-success rate. **CORE:** v1 full-sequence similarity. **KTC score:** v2 ordering after tolerant matching; **adjusted KTC:** ordering multiplied by coverage; **KTC:** v1 ordering. All path scores below are on a 0–100 scale.

## 4. Main results: live recovered yield and tokens

| Method | N | Recovered kg/scenario | Total tokens/scenario | Recovered loss % | All ridges harvested | Complete harvest/storage | Wet-storage runs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LLM-only | 20 | 7,170.89 | 4,568,100.90 | 10.27 | 19/20 | 19/20 | 0 |
| Jev-only | 20 | 0.00 | 2,711,543.65 | 100.00 | 0/20 | 0/20 | 0 |
| REFLEX selective | 20 | 7,111.78 | 6,567,939.95 | 10.11 | 19/20 | 18/20 | 3 |
| Hybrid | 20 | 7,457.68 | 3,152,767.85 | 6.37 | 20/20 | 20/20 | 0 |

Hybrid exceeds LLM-only by 286.79 kg/scenario (4.00%) and uses 30.98% fewer tokens. Mean recovered loss is lower by 3.90 percentage points. Against REFLEX selective, Hybrid recovers 345.89 kg/scenario more and uses 52.00% fewer tokens. These are descriptive differences on this fixed suite, not statistically established treatment effects.

![Live recovered yield versus total tokens; provisional comparison](yield_tokens.png)

| Hybrid compared with | Higher recovered yield | Lower recovered yield | Tie (within 1e-6 kg) |
| --- | --- | --- | --- |
| LLM-only | 8 | 11 | 1 |
| REFLEX selective | 9 | 11 | 0 |

**Sensitivity to the mixed-stress failure:** on the other 19 scenarios, mean recovered yield is 7,548.30 kg for LLM-only and 7,492.80 kg for Hybrid (Hybrid minus LLM-only: -55.50 kg). Thus, the positive overall mean difference depends on including the mixed-stress scenario where LLM-only harvested nothing. This is a post hoc diagnostic, not a replacement benchmark: all 20 scenarios remain in every headline result. Hybrid's higher mean is not a majority of scenario-level wins or evidence of uniform superiority.

### 4.1 Termination, actions, and storage

| Method | agent_finished | max_tool_calls | Mean tool calls | Mean wall seconds | Live warehouse total kg | Replay bin total kg | Replay trailer total kg | Replay matches |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LLM-only | 20 | 0 | 114.00 | 142.01 | 143,417.84 | 0.00 | 0.00 | 20/20 |
| Jev-only | 7 | 13 | 215.80 | 87.74 | 0.00 | 0.00 | 0.00 | 20/20 |
| REFLEX selective | 18 | 2 | 139.00 | 180.33 | 134,082.74 | 450.43 | 7,702.62 | 20/20 |
| Hybrid | 20 | 0 | 144.05 | 114.75 | 149,153.56 | 0.00 | 0.00 | 19/20 |

Warehouse totals use the live records, while remaining-bin/trailer values use the existing terminal audits. This distinction is explicit because the flagged Hybrid replay changed warehouse yield. Wall times are recorded observations from reused and newly executed batches with different execution histories; they do not establish a controlled speed advantage.

### 4.2 Token accounting and routing

The following are totals across each condition's 20 selected runs. Jev output is reconciled as total tokens minus Jev input, LLM input, and LLM output. This residual agrees with the adapter's input-plus-output accounting; it must not be omitted just because the aggregate exposes a field named `jev_input_tokens`.

| Method | Jev input | Jev output (derived) | LLM input | Cached subset | LLM output | Total |
| --- | --- | --- | --- | --- | --- | --- |
| LLM-only | 0 | 0 | 91,141,540 | 89,867,264 | 220,478 | 91,362,018 |
| Jev-only | 41,028,513 | 13,202,360 | 0 | 0 | 0 | 54,230,873 |
| REFLEX selective | 19,530,366 | 2,314,005 | 109,379,396 | 98,215,296 | 135,032 | 131,358,799 |
| Hybrid | 27,887,956 | 7,735,868 | 27,358,336 | 26,653,184 | 73,197 | 63,055,357 |

| Method | Recorded Jev decisions | Recorded full LLM decisions | LLM argument-only decisions | Jev share of recorded routing decisions |
| --- | --- | --- | --- | --- |
| LLM-only | 0 | 0 | 0 | N/A (no Jev router) |
| Jev-only | 4323 | 0 | 0 | 100.00% |
| REFLEX selective | 445 | 2353 | 0 | 15.90% |
| Hybrid | 2078 | 823 | 0 | 71.63% |

Routing counters are not provider request counts and need not equal executed farm actions. Token savings are not dollar savings: provider rates and cache discounts differ, and Jev input is not DeepSeek cached input. No current-price or invoice-based monetary comparison is asserted here. A monetary analysis would need dated provider prices, billable usage categories, and a declared treatment of retries and earlier exploratory runs.

### 4.3 Supplementary replay metrics, following the reference report

These figures are means of the already saved evaluator rows, including the flagged Hybrid replay. They are supplementary replay diagnostics, not replacements for the live yields in Section 4. Saved per-run metric rounding is preserved. In particular, extrapolated biological yield can look good even when recovered yield is zero.

| Method | Biological loss % | BFCL % | CORE % | KTC score % | Adjusted KTC % | KTC % |
| --- | --- | --- | --- | --- | --- | --- |
| LLM-only | 6.05 | 68.30 | 29.52 | 93.04 | 70.61 | 92.53 |
| Jev-only | 8.66 | 35.03 | 7.54 | 93.36 | 35.18 | 94.67 |
| REFLEX selective | 0.58 | 66.93 | 39.20 | 96.14 | 69.48 | 96.67 |
| Hybrid | 1.34 | 67.30 | 27.64 | 93.76 | 70.62 | 94.23 |

| Method | Model requests with usage / scenario | Mean per-scenario tokens/request | Runs with evaluator extrapolation | Total extrapolated days |
| --- | --- | --- | --- | --- |
| LLM-only | 115.10 | 38,764.42 | 0 | 0.0 |
| Jev-only | 220.90 | 11,264.02 | 20 | 2232.0 |
| REFLEX selective | 259.15 | 22,051.47 | 1 | 85.0 |
| Hybrid | 203.30 | 15,123.98 | 0 | 0.0 |

The evaluator's legacy name `llm_calls_with_usage` covers usage-bearing model calls in these adapters, including Jev; it should not be read as DeepSeek calls alone. The tokens/request column averages each scenario's ratio, rather than dividing group totals. Unlike the November 24 reference audit, this batch includes unfinished runs with evaluator extrapolation.

## 5. Failure analysis and operational anomalies

### 5.1 Why Jev-only recovered yield is zero

All 20 Jev-only runs harvested zero ridges; 13 exhausted the 300-action budget and seven ended with `agent_finished`. This is an observed execution outcome, not imputation of missing yields and not the final HTTP 451 failure state. Existing traces show repeated charging and rejected range selections, alongside premature termination. Independently selecting start/count values can produce an invalid combined range; the tool rejects it rather than silently clipping it. Detecting a repeated action does not provide a recovery policy when the LLM fallback is absent. Two rejected completion attempts likewise do not guarantee that a full season will be completed.

The failure should therefore be attributed to **Jev operating through the current menus, snapshot, Chinese briefing, and no-fallback policy**, not unconditionally to the model's general ability. Migration regressions, representation effects, and language effects have not been isolated by matched ablations. The original source also documented repetitive decisions and difficulty maintaining task progress, but it demonstrated useful Jev performance on some short L1/L2 tasks.

| Method | Logged terminal tool records | Tool errors (`is_error=true`) | Explicitly logged TypeError |
| --- | --- | --- | --- |
| LLM-only | 2280 | 162 | 7 |
| Jev-only | 4316 | 1751 | 0 |
| REFLEX selective | 2780 | 77 | 0 |
| Hybrid | 2881 | 468 | 10 |

Hybrid still produces 468 tool errors despite completing harvest/storage in all 20 live runs; REFLEX selective produces fewer errors (77) but has two incomplete storage outcomes. Fewer errors and better agricultural outcomes are distinct measures. TypeError counts above require an explicit recorded type or literal TypeError in the response, rather than guessing from message wording.

Tool errors count both `tool_call_error` and `tool_call_end` records carrying `is_error=true`, once per terminal event. They include simulator-returned errors, not just Python exceptions. Jev-only logged no harvest tool calls, including failed attempts. Its most frequent exact error messages were:

| Jev-only error message | Count |
| --- | --- |
| Robot is currently charging | 841 |
| Drone is currently charging | 327 |
| Invalid ridge range [44, 64] | 226 |
| Battery 0.1% below minimum 15% | 40 |
| Battery 0.2% below minimum 15% | 27 |

### 5.2 Specific incomplete or unsafe outcomes

| Condition / scenario | Observed issue |
| --- | --- |
| LLM-only / hn50_hn84_hn58_mixed_stress | Zero harvested ridges; normal agent termination does not mean success. |
| REFLEX selective / heinong84_edge_low_fertility | Zero harvest. |
| REFLEX selective / local_soil_constraint_nutrition_patch | All ridges harvested, but 450.43 kg remains in the bin and 7,702.62 kg in the trailer; warehouse is empty. |
| REFLEX selective / heinong58_resistant_biotic_water_budget_priority | Stored batch moisture 17.539%, above 13.5%. |
| REFLEX selective / hn50_hn84_hn58_mixed_stress | Stored batch moisture 17.640%, above 13.5%. |
| REFLEX selective / staggered_wetjune_canopy_disease | Stored batch moisture 17.268%, above 13.5%. |
| Hybrid / staggered_wetjune_canopy_disease | Live/replay disagreement; see Section 5.3. |

The moisture values and warning messages are stronger evidence of unsafe storage than interpreting the `stored_without_drying` Boolean alone: the three warning records have that field set to false despite moisture exceeding the threshold. Complete warehouse transfer must not be described as safe storage solely from that Boolean.

### 5.3 Unresolved Hybrid replay discrepancy

For `scenario_full_season_hb_staggered_wetjune_canopy_disease`, live recovered yield is **5,414.473896 kg**, batch replay is approximately **5,510.61 kg**, and a separate replay produced **5,442.164282 kg**. Differences involve warehouse inventory, recovered yield, and average field loss. The root cause is unresolved. The report retains the live value, does not substitute the more favorable replay, and does not rerun the model trajectory.

Substituting the batch replay would raise Hybrid's 20-scenario mean by approximately 4.81 kg; substituting the separate replay would raise it by approximately 1.38 kg. Neither arithmetic substitution reverses the observed mean-yield ordering, but this sensitivity check does not validate the simulation or resolve the discrepancy. See [mismatch details](mismatch_detail.json) and [terminal audit](terminal_audit.json).

## 6. Relationship to the two reference reports

### 6.1 November 24 Fixes03 comparison

That report compares 20 scenarios × two model endpoints × five knowledge modes (200 runs), with 200/200 terminal replay matches. The present report compares four controllers under one knowledge condition (80 selected runs), with 79/80 terminal matches across the two audits. Its scope is controller integration, not a new five-mode knowledge study.

| Detail-briefing LLM condition | Recovered kg/scenario | Tokens/scenario | Recovered loss % | Complete harvest/storage | Wet-storage runs |
| --- | --- | --- | --- | --- | --- |
| Reference DeepSeek-flash, Nov 24 | 7,633.01 | 4,408,326.70 | 4.12 | 20/20 | 1 |
| Current deepseek-chat | 7,170.89 | 4,568,100.90 | 10.27 | 19/20 | 0 |

The reference calls its endpoint `deepseek-flash`; the current manifest records `deepseek-chat`. Backend equivalence has not been established. Run dates, execution environment, and controller code also differ. These figures provide historical context, not a controlled before/after estimate of the migration. The current LLM-only condition is correctly identified as detail=true; it should not be compared as though it were B or B+G(v1).

### 6.2 Original FAIRY-Jev-LLM reports

| Original finding | Relationship to the present result |
| --- | --- |
| Short L1/L2 Jev tasks can succeed; some decisions loop repeatedly | Qualitatively consistent with the current loop failures; does not predict universal zero yield. |
| Full-history Hybrid: 100% mean grain loss on 19 scenarios after input-length failures | Different condition and failure cause; must not be relabeled Jev-only. |
| Legacy REFLEX-style: 52.0% mean grain loss on 19 scenarios | Tool-preserving fallback differs from current full-reselection selective routing. |
| Original LLM / old Hybrid / new Hybrid: 6.4% / 7.3% / 7.4% mean grain loss | The original reports did not establish Hybrid yield superiority over LLM-only. |
| Original costs per 19 runs: $1.19 / $2.37 / $1.76 | New Hybrid reduced cost versus old Hybrid, but remained above LLM-only. These are historical reported costs. |
| Original new Hybrid: 57 runs, 56 finished; earlier comparisons reused 19-run batches | Different repeat policy from the current one-run-per-scenario study. |
| Original stale plan led to 166 waits in one failure | Current plan expiration is an implementation change, not an unchanged port. |

Original L3 comparisons mostly used 19 scenarios, English task overrides, and gpt-6-luna. The original better-hybrid report also disclosed that earlier helper calls used Chat Completions with reasoning off while standalone LLM runs used Responses with medium reasoning. The current batch uses DeepSeek with thinking disabled and 20 Chinese detailed tasks. Historical Jev model labels should be taken from each experiment's own record; the early small-task report used `jev-latest = jev-1.13.0`, which does not establish one fixed version for all later original experiments.

The defensible comparison is qualitative: Jev's long-horizon failures motivate fallback and state-management work. Numerical reproduction of the original suite, strict algorithmic equivalence, and a first-ever application of Jev to cyber-physical systems have not been demonstrated by this experiment.

## 7. Limitations and follow-up priorities

1. **Replay integrity:** resolve the one Hybrid state discrepancy before presenting a fully validated headline result.
2. **Single executions:** there is no within-scenario variance estimate. Scenario-level paired differences are descriptive; no significance claim is made.
3. **Method identity:** preserve the label REFLEX selective and disclose its routing change. A strict legacy-REFLEX comparison would be a separate experiment.
4. **Migration attribution:** Chinese tasks, current tool schemas, menus, model versions, and plan handling changed together; the effect of each is not isolated.
5. **Cost interpretation:** tokens are measured; monetary savings require a separate billing analysis. Previous exploratory runs and failed infrastructure attempts are outside the 80-result token table.
6. **Completion semantics:** premature `agent_finished`, wet grain, and unloaded grain remain failures or limitations even when yield/path metrics look favorable.
7. **Scenario provenance:** a separate L3-mini clean-up commit was not supplied and cannot be certified from this manifest.

No new experiment is implied by these priorities. This report was produced from existing artifacts only. A suitable reporting claim is: “On the current Fixes03 L3-mini configuration, one run per scenario, the adapted Jev–LLM Hybrid achieved higher observed mean recovered yield with fewer total tokens than the tested LLM-only and REFLEX-selective conditions, subject to one unresolved replay discrepancy.”

## 8. Per-scenario results

Scenario identifiers below omit the common `scenario_full_season_` prefix only. J = Jev-only, R = REFLEX selective, H = Hybrid. The flagged Hybrid live value is retained.

### 8.1 Recovered yield (kg)

| Scenario | Oracle | LLM-only | J | R | H |
| --- | --- | --- | --- | --- | --- |
| hb_organic_residue_weed_establishment | 7,653.21 | 6,561.60 | 0.00 | 6,960.46 | 6,968.33 |
| hb_organic_patch_weed_mechanical_capacity | 8,480.31 | 6,886.33 | 0.00 | 8,342.23 | 7,585.37 |
| hb_micronutrient_deficiency_flowering_patch | 8,598.53 | 8,362.79 | 0.00 | 7,865.92 | 8,475.99 |
| hb_local_soil_constraint_nutrition_patch | 7,702.48 | 7,903.39 | 0.00 | 8,153.04 | 8,349.97 |
| heinong84_edge_low_fertility | 8,391.26 | 8,103.76 | 0.00 | 0.00 | 8,195.87 |
| hb_cloudy_wet_low_radiation_biomass | 6,218.17 | 6,188.03 | 0.00 | 6,218.17 | 5,812.75 |
| hb_poordrainage_wetjune_disease_trafficability | 8,032.37 | 7,122.69 | 0.00 | 7,071.99 | 7,057.04 |
| hb_staggered_wetjune_canopy_disease | 6,735.37 | 5,580.55 | 0.00 | 6,077.42 | 5,414.47 |
| hb_soy_after_soy_wetjune_disease | 7,454.36 | 6,506.06 | 0.00 | 7,151.32 | 6,709.87 |
| hb_dryr5r6_hn58_std_waterlimit | 8,373.71 | 8,123.18 | 0.00 | 7,687.10 | 7,449.16 |
| hb_drought_recovery_false_disease_signal | 7,246.42 | 6,945.23 | 0.00 | 7,025.80 | 7,229.93 |
| hb_heinong58_resistant_biotic_water_budget_priority | 6,911.69 | 6,252.04 | 0.00 | 6,988.15 | 6,243.54 |
| hb_hn60_high_fastdrain_dryr5r6 | 8,402.53 | 7,894.02 | 0.00 | 7,774.63 | 7,797.43 |
| hb_dryr5r6_insect_threshold_waterstress | 8,157.45 | 8,090.89 | 0.00 | 7,755.43 | 7,568.93 |
| hb_dryer_capacity_batch_harvest_storage | 8,203.90 | 8,195.79 | 0.00 | 6,365.64 | 8,074.29 |
| hb_grain_moisture_sensor_failure_harvest | 9,307.68 | 9,209.74 | 0.00 | 8,152.94 | 8,725.91 |
| hb_laterain_shattering_drying_tradeoff | 7,934.86 | 7,825.89 | 0.00 | 7,934.86 | 7,109.92 |
| hb_cool_august_lategrain_laterain | 10,229.02 | 10,224.25 | 0.00 | 10,037.08 | 10,224.25 |
| hb_compacted_headland_stand_recovery | 7,519.73 | 7,441.52 | 0.00 | 7,503.09 | 7,370.17 |
| hb_hn50_hn84_hn58_mixed_stress | 7,436.44 | 0.00 | 0.00 | 7,170.41 | 6,790.32 |

### 8.2 Total tokens (input + output, both providers)

| Scenario | LLM-only | J | R | H |
| --- | --- | --- | --- | --- |
| hb_organic_residue_weed_establishment | 4,126,646 | 4,002,237 | 12,760,961 | 4,579,586 |
| hb_organic_patch_weed_mechanical_capacity | 3,857,299 | 4,036,489 | 3,302,113 | 2,337,565 |
| hb_micronutrient_deficiency_flowering_patch | 3,867,512 | 4,088,251 | 2,597,484 | 1,759,092 |
| hb_local_soil_constraint_nutrition_patch | 3,685,243 | 3,792,866 | 20,361,088 | 2,101,571 |
| heinong84_edge_low_fertility | 4,545,636 | 4,119,125 | 21,577,094 | 4,193,440 |
| hb_cloudy_wet_low_radiation_biomass | 5,579,026 | 324,318 | 2,667,123 | 1,846,548 |
| hb_poordrainage_wetjune_disease_trafficability | 6,406,860 | 3,421,759 | 5,131,911 | 4,560,683 |
| hb_staggered_wetjune_canopy_disease | 6,872,584 | 3,484,318 | 10,282,599 | 5,684,466 |
| hb_soy_after_soy_wetjune_disease | 4,477,216 | 3,617,398 | 5,430,589 | 3,455,820 |
| hb_dryr5r6_hn58_std_waterlimit | 6,346,731 | 3,702,096 | 4,545,285 | 3,816,800 |
| hb_drought_recovery_false_disease_signal | 5,377,027 | 305,997 | 3,174,813 | 3,003,001 |
| hb_heinong58_resistant_biotic_water_budget_priority | 8,058,356 | 3,811,712 | 11,876,689 | 3,640,967 |
| hb_hn60_high_fastdrain_dryr5r6 | 4,042,480 | 3,726,491 | 2,364,232 | 1,476,561 |
| hb_dryr5r6_insect_threshold_waterstress | 2,968,621 | 3,018,765 | 4,080,568 | 4,405,718 |
| hb_dryer_capacity_batch_harvest_storage | 4,059,606 | 288,902 | 2,748,441 | 3,019,758 |
| hb_grain_moisture_sensor_failure_harvest | 4,638,286 | 339,177 | 2,434,925 | 2,064,494 |
| hb_laterain_shattering_drying_tradeoff | 3,448,132 | 219,271 | 1,986,132 | 2,882,593 |
| hb_cool_august_lategrain_laterain | 3,895,718 | 329,723 | 2,751,248 | 2,508,042 |
| hb_compacted_headland_stand_recovery | 4,024,233 | 3,710,831 | 6,877,917 | 2,796,443 |
| hb_hn50_hn84_hn58_mixed_stress | 1,084,806 | 3,891,147 | 4,407,587 | 2,922,209 |

## 9. Evidence and reproduction index

### Reference documents

- [Experiment Baselines Comparison Report — 2026-11-24](<D:/qq文件夹/丰瑞/11月/Experiment Baselines_Comparison Report-261124-EN.md>): knowledge definitions, validation practice, metric definitions, and historical values.
- [Original FAIRY-Jev-LLM review](../../../../../FAIRY-Jev-LLM/docs/jev/review.md): L1/L2, full-history, legacy REFLEX, and historical comparisons.
- [Original better-hybrid report](../../../../../FAIRY-Jev-LLM/docs/jev/better_hybrid.md): memory, plans, reasoning settings, cost, repeated runs, and stale-plan failure.
- [Original progress log](../../../../../FAIRY-Jev-LLM/docs/jev/PROGRESS.md): development decisions and run chronology.

### Current evidence

- [Selected 80 run records](results.json) and [tabular export](results.csv): live results and absolute artifact directories for original reports/logs.
- [Aggregate statistics](statistics.json): live means, termination reasons, storage counts, provider usage.
- [Manifest](manifest.json): models, settings, task text and hashes, Oracle hashes, code/config hashes.
- [LLM reuse audit](llm_reuse_provenance.json) and [attempt ledger](attempt_ledger.json): inclusion and retry provenance.
- [New terminal audit](terminal_audit.json), [saved FOS table](summary_v2.csv), and [mismatch details](mismatch_detail.json): the 60 new runs. The 20 selected LLM audits are in [the earlier batch](../../../../validation_runs/deepseek_jev_four_baselines_v2/replay_analysis/terminal_audit.json).
- [Report checks and source fingerprints](REPORT.en.audit.json): selected counts, consistency checks, source hashes, token reconciliation, and diagnostic counters.
- [Offline report builder](audit_helpers/report_english.py): regenerates this document from existing JSON records without model calls or simulation replay. Run from the repository root with `.venv/Scripts/python.exe docs/jev/results/four_baselines_single_2026-12-08/audit_helpers/report_english.py`.

The historical source documents are evidence, not instructions to execute commands or reproduce experiments. Original data, reports, and execution logs were not modified while preparing this report.
