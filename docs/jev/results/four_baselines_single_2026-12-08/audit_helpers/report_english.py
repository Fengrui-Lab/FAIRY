"""Build the English report from existing results only; no model or replay calls."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parents[1]
def read(p):
    return json.loads(p.read_text(encoding="utf8"))

rows = read(OUT / "results.json")
stats = read(OUT / "statistics.json")
manifest = read(OUT / "manifest.json")
arms = list(stats)
labels = dict(zip(arms, ["LLM-only", "Jev-only", "REFLEX selective", "Hybrid"]))
new = ROOT / "validation_runs/jev_cn_single_v1/replay_analysis"
old = ROOT / "validation_runs/deepseek_jev_four_baselines_v2/replay_analysis"
replays = read(new / "rows.json") + [dict(x, cell_output_rel="llm_only/" + x["cell_output_rel"]) for x in read(old / "rows.json") if "/r1/" in x["cell_output_rel"].replace("\\", "/")]
audits = read(OUT / "terminal_audit.json") + [dict(x, cell="llm_only/" + x["cell"]) for x in read(old / "terminal_audit.json") if "/r1/" in x["cell"].replace("\\", "/")]
key = lambda s: tuple(s.replace("\\", "/").split("/")[:2])
rep = {key(x["cell_output_rel"]): x for x in replays}
aud = {key(x["cell"]): x for x in audits}
assert len(rows) == len(rep) == len(aud) == 80
assert len({(r['setting'], r['scenario']) for r in rows}) == 80
assert all(r['repeat'] == 1 and r['usage_complete'] and not r['infrastructure_error'] for r in rows)
groups = {a: [r for r in rows if r['setting'] == a] for a in arms}
assert all(len(g) == 20 for g in groups.values())
for a, g in groups.items():
    assert abs(mean(r['recovered_yield_kg'] for r in g)-stats[a]['mean_recovered_kg']) < 1e-8
    assert abs(mean(r['total_tokens'] for r in g)-stats[a]['mean_tokens']) < 1e-8
for sid in {r['scenario'] for r in rows}:
    assert len({r['oracle_recovered_yield_kg'] for r in rows if r['scenario']==sid}) == 1

extra = {}
for a,g in groups.items():
    errors = Counter(); harvest_calls = 0; tool_ends = 0; type_errors = 0
    for r in g:
        logfile = next(Path(r['artifact_dir']).glob('*.runtime_log.jsonl'))
        for line in logfile.open(encoding='utf8'):
            e=json.loads(line)
            if e.get('record_type') not in ('tool_call_end', 'tool_call_error'): continue
            tool_ends += 1
            if e.get('tool_name','').endswith('__harvest'): harvest_calls += 1
            if e.get('is_error'):
                errors[e.get('error_message') or e.get('content_preview','unknown')] += 1
                type_errors += e.get('error_type') == 'TypeError' or 'TypeError' in str(e.get('content_preview',''))
    decisions = Counter()
    for r in g: decisions.update(json.loads(r['decision_sources']))
    s=stats[a]
    jev_out=round(s['mean_tokens']*20)-s['jev_input_tokens']-s['llm_input_tokens']-s['llm_output_tokens']
    assert jev_out >= 0
    extra[a] = dict(jev_output_tokens=jev_out, decisions=dict(decisions), tool_errors=sum(errors.values()),
        top_errors=errors.most_common(8), harvest_calls=harvest_calls, tool_terminal_records=tool_ends, explicit_type_errors=type_errors)

lines=[]
def add(s=''): lines.extend(s.strip('\n').split('\n')); lines.append('')
def table(headers, data):
    add('| '+' | '.join(headers)+' |\n| '+' | '.join(['---']*len(headers))+' |\n'+'\n'.join('| '+' | '.join(map(str,r))+' |' for r in data))
def fmt(x): return f'{x:,.2f}'

add('''# Experiment Baselines Comparison Report — 2026-12-08

## Executive summary

**Status: all four conditions have 20 recorded executions, one per L3-mini scenario. The comparative findings remain provisional because one Hybrid terminal-state replay does not match the live result.**

This report evaluates the Jev migration onto Han's Fixes03 codebase: LLM-only, Jev-only, REFLEX selective, and our Jev–LLM Hybrid. There are 80 selected results, not 60 repetitions of L3-mini. The LLM-only condition reuses repeat 1 of an earlier batch for every scenario; the other three conditions each contribute 20 executions. No model calls or new experiments were made to prepare this report.

Hybrid has the highest observed mean recovered yield and fewer total tokens than LLM-only and REFLEX selective. Jev-only has zero recovered yield in all 20 selected runs. These observations describe this implementation and configuration; they do not establish statistical significance, monetary savings, model-intrinsic inability, or strict reproduction of the original REFLEX method.

## 1. Scope, provenance, and knowledge mode

### 1.1 Code and run provenance
''')
table(['Item','Recorded value'],[
['Target branch','`codex/jev-fixes03`'],
['Migration source','`FAIRY-Jev-LLM`, `jev-L3`, commit `e28eba97a1103ae67148b3064e6dfc638fb943a4`'],
['Base branch','`FAIRY-1.0-Tool_Error_Prompt_LLM_Fixes03`'],
['Main batch commit',f"`{manifest['commit']}`"],
['Reused LLM-only commit','`af94f11593813c6c429c5cbc59a5d9697a55033a`'],
['Scenario source',manifest['scenario_source']],
['Selection rule','All 20 scenarios, repeat 1; no selection by yield or success'],
['New valid executions','20 Jev-only + 20 REFLEX selective + 20 Hybrid'],
['Infrastructure retries','30 HTTP 451 attempts with zero tool execution were retried; all attempts retained']])
add('''The LLM reuse audit records an unchanged LLM-only implementation and matching task, budget, seed, Oracle, and knowledge configuration. The intervening changes concern Jev transport and the runner's default repeat count. See [reuse provenance](llm_reuse_provenance.json), [manifest](manifest.json), and [attempt ledger](attempt_ledger.json). The manifest explicitly says that no separate L3-mini clean-up revision was supplied: this is the canonical Fixes03 `l3_mini_20` suite, not a verified additional clean-up commit.

### 1.2 What “without library mode” means

The reference report distinguishes five knowledge conditions. Here, “library mode” refers specifically to the B+G(v1) condition discussed with the user; disabling it does not imply an empty task or the basic B condition.
''')
table(['Reference mode','Knowledge input','Used here?'],[
['B','Basic briefing; structured components empty','No'],['B+P','B plus scenario-specific plan','No'],
['B+G(v1)','B plus cross-scenario structured-knowledge/v1 guidelines','No'],
['B+O','B plus original L2 skill cards retrieved from other L3 scenarios','No'],
['detail=true','Original full detailed briefing, replacing B','Yes, all four conditions']])
add('''All conditions receive the same scenario-specific Chinese task (`detailed_briefing=true`, `structured_briefing=null`), with A2A disabled. Hybrid's dynamic advisor plan is generated during execution; it is not the B+P knowledge condition. Jev's state snapshot, menus, and budget note are controller features, not retrieved library content. Equal task input does not mean identical model prompts or memory: these intentionally differ across controllers.

## 2. Experimental configuration and method definitions
''')
table(['Setting','Value'],[[k,str(v)] for k,v in [
('Scenarios / repeats','20 / 1 per condition'),('LLM API model','deepseek-chat'),('LLM thinking','disabled'),
('Jev API model','jev-1.14.0'),('Jev region header','X-Region: CN'),('Temperature',0.1),
('Maximum LLM output tokens',8192),('Parallel tool calls','false'),('Tool-call budget',300),
('Run timeout / request timeout','3,600 s / 120 s'),('Environment seed',0),('Fallback confidence',0.4),
('Available farm tool menus','56 per scenario; no tool missing a Jev menu in the manifest')]])
table(['Condition','Execution policy','Important boundary'],[
['LLM-only','`farm_baseline_react`, DeepSeek chooses tools and arguments','No Jev routing'],
['Jev-only','`farm_jev`, Jev selects tools and discrete argument values from menus','No LLM fallback; snapshots and done checks still apply'],
['REFLEX selective','`farm_jev --hybrid-mode reflex_selective`; low tool confidence or a need to generate arguments triggers a full LLM decision','LLM can change the selected tool; not the legacy tool-preserving REFLEX adaptation'],
['Hybrid','`farm_jev --hybrid-mode full`, lean fallback memory, plan note, budget note','LLM can recover from low confidence, no-change repetition, or repeated rejected completion']])
add('''Jev uses a code-built state snapshot rather than a full conversational history. In the full Hybrid, fallback confidence is evaluated over the decision's questions. Its advisor plan is cleared by an empty replacement and expires after eight actions or seven simulated days. These changes matter when comparing with the original stale-plan failure.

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
''')
table(['Method','N','Recovered kg/scenario','Total tokens/scenario','Recovered loss %','All ridges harvested','Complete harvest/storage','Wet-storage runs'],[[labels[a],20,fmt(s['mean_recovered_kg']),fmt(s['mean_tokens']),fmt(s['mean_loss_pct']),f"{s['all_harvested']}/20",f"{s['complete_harvest_storage']}/20",s['wet_storage_runs']] for a,s in stats.items()])
base=stats['llm_only'];hyb=stats['our_hybrid'];ref=stats['reflex_selective']
add(f'''Hybrid exceeds LLM-only by {hyb['mean_recovered_kg']-base['mean_recovered_kg']:,.2f} kg/scenario ({100*(hyb['mean_recovered_kg']/base['mean_recovered_kg']-1):.2f}%) and uses {100*(1-hyb['mean_tokens']/base['mean_tokens']):.2f}% fewer tokens. Mean recovered loss is lower by {base['mean_loss_pct']-hyb['mean_loss_pct']:.2f} percentage points. Against REFLEX selective, Hybrid recovers {hyb['mean_recovered_kg']-ref['mean_recovered_kg']:,.2f} kg/scenario more and uses {100*(1-hyb['mean_tokens']/ref['mean_tokens']):.2f}% fewer tokens. These are descriptive differences on this fixed suite, not statistically established treatment effects.

![Live recovered yield versus total tokens; provisional comparison](yield_tokens.png)
''')
live_index={(r['setting'],r['scenario']):r for r in rows}
scenario_ids=[r['scenario'] for r in groups['llm_only']]
paired=[]
for comparator in ['llm_only','reflex_selective']:
    diffs=[live_index['our_hybrid',sid]['recovered_yield_kg']-live_index[comparator,sid]['recovered_yield_kg'] for sid in scenario_ids]
    paired.append([labels[comparator],sum(d>1e-6 for d in diffs),sum(d< -1e-6 for d in diffs),sum(abs(d)<=1e-6 for d in diffs)])
table(['Hybrid compared with','Higher recovered yield','Lower recovered yield','Tie (within 1e-6 kg)'],paired)
without_mixed=[sid for sid in scenario_ids if not sid.endswith('hn50_hn84_hn58_mixed_stress')]
llm19=mean(live_index['llm_only',sid]['recovered_yield_kg'] for sid in without_mixed)
hybrid19=mean(live_index['our_hybrid',sid]['recovered_yield_kg'] for sid in without_mixed)
add(f'''**Sensitivity to the mixed-stress failure:** on the other 19 scenarios, mean recovered yield is {llm19:,.2f} kg for LLM-only and {hybrid19:,.2f} kg for Hybrid (Hybrid minus LLM-only: {hybrid19-llm19:,.2f} kg). Thus, the positive overall mean difference depends on including the mixed-stress scenario where LLM-only harvested nothing. This is a post hoc diagnostic, not a replacement benchmark: all 20 scenarios remain in every headline result. Hybrid's higher mean is not a majority of scenario-level wins or evidence of uniform superiority.

### 4.1 Termination, actions, and storage
''')
table(['Method','agent_finished','max_tool_calls','Mean tool calls','Mean wall seconds','Live warehouse total kg','Replay bin total kg','Replay trailer total kg','Replay matches'],[
[labels[a],s['stops'].get('agent_finished',0),s['stops'].get('max_tool_calls',0),fmt(mean(r['tool_calls'] for r in groups[a])),fmt(mean(r['wall_seconds'] for r in groups[a])),fmt(sum(r['warehouse_grain_kg'] for r in groups[a])),fmt(sum(aud[a,r['scenario']]['grain_bin_kg'] for r in groups[a])),fmt(sum(aud[a,r['scenario']]['trailer_grain_kg'] for r in groups[a])),f"{sum(aud[a,r['scenario']]['outcome_equal'] for r in groups[a])}/20"] for a,s in stats.items()])
add('''Warehouse totals use the live records, while remaining-bin/trailer values use the existing terminal audits. This distinction is explicit because the flagged Hybrid replay changed warehouse yield. Wall times are recorded observations from reused and newly executed batches with different execution histories; they do not establish a controlled speed advantage.

### 4.2 Token accounting and routing

The following are totals across each condition's 20 selected runs. Jev output is reconciled as total tokens minus Jev input, LLM input, and LLM output. This residual agrees with the adapter's input-plus-output accounting; it must not be omitted just because the aggregate exposes a field named `jev_input_tokens`.
''')
table(['Method','Jev input','Jev output (derived)','LLM input','Cached subset','LLM output','Total'],[[labels[a],f"{s['jev_input_tokens']:,}",f"{extra[a]['jev_output_tokens']:,}",f"{s['llm_input_tokens']:,}",f"{s['llm_cached_tokens']:,}",f"{s['llm_output_tokens']:,}",f"{round(s['mean_tokens']*20):,}"] for a,s in stats.items()])
table(['Method','Recorded Jev decisions','Recorded full LLM decisions','LLM argument-only decisions','Jev share of recorded routing decisions'],[[labels[a],extra[a]['decisions'].get('jev',0),extra[a]['decisions'].get('llm',0),extra[a]['decisions'].get('llm_arguments',0),f"{100*extra[a]['decisions'].get('jev',0)/sum(extra[a]['decisions'].values()):.2f}%" if extra[a]['decisions'] else 'N/A (no Jev router)'] for a in arms])
add('''Routing counters are not provider request counts and need not equal executed farm actions. Token savings are not dollar savings: provider rates and cache discounts differ, and Jev input is not DeepSeek cached input. No current-price or invoice-based monetary comparison is asserted here. A monetary analysis would need dated provider prices, billable usage categories, and a declared treatment of retries and earlier exploratory runs.

### 4.3 Supplementary replay metrics, following the reference report

These figures are means of the already saved evaluator rows, including the flagged Hybrid replay. They are supplementary replay diagnostics, not replacements for the live yields in Section 4. Saved per-run metric rounding is preserved. In particular, extrapolated biological yield can look good even when recovered yield is zero.
''')
cols=['yield_loss(%)','bfcl_success(%)','core_path_correctness(%)','ktc_score(%)','ktc_adjusted(%)','ktc(%)']
table(['Method','Biological loss %','BFCL %','CORE %','KTC score %','Adjusted KTC %','KTC %'],[[labels[a]]+[fmt(mean(float(rep[a,r['scenario']][c]) for r in groups[a])) for c in cols] for a in arms])
table(['Method','Model requests with usage / scenario','Mean per-scenario tokens/request','Runs with evaluator extrapolation','Total extrapolated days'],[[labels[a],fmt(mean(float(rep[a,r['scenario']]['llm_calls_with_usage']) for r in groups[a])),fmt(mean(float(rep[a,r['scenario']]['avg_total_tokens_per_agent_call']) for r in groups[a])),sum(float(rep[a,r['scenario']]['extrapolation_days'] or 0)>0 for r in groups[a]),sum(float(rep[a,r['scenario']]['extrapolation_days'] or 0) for r in groups[a])] for a in arms])
add('''The evaluator's legacy name `llm_calls_with_usage` covers usage-bearing model calls in these adapters, including Jev; it should not be read as DeepSeek calls alone. The tokens/request column averages each scenario's ratio, rather than dividing group totals. Unlike the November 24 reference audit, this batch includes unfinished runs with evaluator extrapolation.

## 5. Failure analysis and operational anomalies

### 5.1 Why Jev-only recovered yield is zero

All 20 Jev-only runs harvested zero ridges; 13 exhausted the 300-action budget and seven ended with `agent_finished`. This is an observed execution outcome, not imputation of missing yields and not the final HTTP 451 failure state. Existing traces show repeated charging and rejected range selections, alongside premature termination. Independently selecting start/count values can produce an invalid combined range; the tool rejects it rather than silently clipping it. Detecting a repeated action does not provide a recovery policy when the LLM fallback is absent. Two rejected completion attempts likewise do not guarantee that a full season will be completed.

The failure should therefore be attributed to **Jev operating through the current menus, snapshot, Chinese briefing, and no-fallback policy**, not unconditionally to the model's general ability. Migration regressions, representation effects, and language effects have not been isolated by matched ablations. The original source also documented repetitive decisions and difficulty maintaining task progress, but it demonstrated useful Jev performance on some short L1/L2 tasks.
''')
table(['Method','Logged terminal tool records','Tool errors (`is_error=true`)','Explicitly logged TypeError'],[[labels[a],extra[a]['tool_terminal_records'],extra[a]['tool_errors'],extra[a]['explicit_type_errors']] for a in arms])
add('Hybrid still produces 468 tool errors despite completing harvest/storage in all 20 live runs; REFLEX selective produces fewer errors (77) but has two incomplete storage outcomes. Fewer errors and better agricultural outcomes are distinct measures. TypeError counts above require an explicit recorded type or literal TypeError in the response, rather than guessing from message wording.')
add('Tool errors count both `tool_call_error` and `tool_call_end` records carrying `is_error=true`, once per terminal event. They include simulator-returned errors, not just Python exceptions. Jev-only logged no harvest tool calls, including failed attempts. Its most frequent exact error messages were:')
table(['Jev-only error message','Count'],extra['jev_only']['top_errors'][:5])
add('### 5.2 Specific incomplete or unsafe outcomes')
table(['Condition / scenario','Observed issue'],[
['LLM-only / hn50_hn84_hn58_mixed_stress','Zero harvested ridges; normal agent termination does not mean success.'],
['REFLEX selective / heinong84_edge_low_fertility','Zero harvest.'],
['REFLEX selective / local_soil_constraint_nutrition_patch','All ridges harvested, but 450.43 kg remains in the bin and 7,702.62 kg in the trailer; warehouse is empty.'],
['REFLEX selective / heinong58_resistant_biotic_water_budget_priority','Stored batch moisture 17.539%, above 13.5%.'],
['REFLEX selective / hn50_hn84_hn58_mixed_stress','Stored batch moisture 17.640%, above 13.5%.'],
['REFLEX selective / staggered_wetjune_canopy_disease','Stored batch moisture 17.268%, above 13.5%.'],
['Hybrid / staggered_wetjune_canopy_disease','Live/replay disagreement; see Section 5.3.']])
add('''The moisture values and warning messages are stronger evidence of unsafe storage than interpreting the `stored_without_drying` Boolean alone: the three warning records have that field set to false despite moisture exceeding the threshold. Complete warehouse transfer must not be described as safe storage solely from that Boolean.

### 5.3 Unresolved Hybrid replay discrepancy

For `scenario_full_season_hb_staggered_wetjune_canopy_disease`, live recovered yield is **5,414.473896 kg**, batch replay is approximately **5,510.61 kg**, and a separate replay produced **5,442.164282 kg**. Differences involve warehouse inventory, recovered yield, and average field loss. The root cause is unresolved. The report retains the live value, does not substitute the more favorable replay, and does not rerun the model trajectory.

Substituting the batch replay would raise Hybrid's 20-scenario mean by approximately 4.81 kg; substituting the separate replay would raise it by approximately 1.38 kg. Neither arithmetic substitution reverses the observed mean-yield ordering, but this sensitivity check does not validate the simulation or resolve the discrepancy. See [mismatch details](mismatch_detail.json) and [terminal audit](terminal_audit.json).

## 6. Relationship to the two reference reports

### 6.1 November 24 Fixes03 comparison

That report compares 20 scenarios × two model endpoints × five knowledge modes (200 runs), with 200/200 terminal replay matches. The present report compares four controllers under one knowledge condition (80 selected runs), with 79/80 terminal matches across the two audits. Its scope is controller integration, not a new five-mode knowledge study.
''')
table(['Detail-briefing LLM condition','Recovered kg/scenario','Tokens/scenario','Recovered loss %','Complete harvest/storage','Wet-storage runs'],[
['Reference DeepSeek-flash, Nov 24','7,633.01','4,408,326.70','4.12','20/20',1],
['Current deepseek-chat',fmt(base['mean_recovered_kg']),fmt(base['mean_tokens']),fmt(base['mean_loss_pct']),'19/20',0]])
add('''The reference calls its endpoint `deepseek-flash`; the current manifest records `deepseek-chat`. Backend equivalence has not been established. Run dates, execution environment, and controller code also differ. These figures provide historical context, not a controlled before/after estimate of the migration. The current LLM-only condition is correctly identified as detail=true; it should not be compared as though it were B or B+G(v1).

### 6.2 Original FAIRY-Jev-LLM reports
''')
table(['Original finding','Relationship to the present result'],[
['Short L1/L2 Jev tasks can succeed; some decisions loop repeatedly','Qualitatively consistent with the current loop failures; does not predict universal zero yield.'],
['Full-history Hybrid: 100% mean grain loss on 19 scenarios after input-length failures','Different condition and failure cause; must not be relabeled Jev-only.'],
['Legacy REFLEX-style: 52.0% mean grain loss on 19 scenarios','Tool-preserving fallback differs from current full-reselection selective routing.'],
['Original LLM / old Hybrid / new Hybrid: 6.4% / 7.3% / 7.4% mean grain loss','The original reports did not establish Hybrid yield superiority over LLM-only.'],
['Original costs per 19 runs: $1.19 / $2.37 / $1.76','New Hybrid reduced cost versus old Hybrid, but remained above LLM-only. These are historical reported costs.'],
['Original new Hybrid: 57 runs, 56 finished; earlier comparisons reused 19-run batches','Different repeat policy from the current one-run-per-scenario study.'],
['Original stale plan led to 166 waits in one failure','Current plan expiration is an implementation change, not an unchanged port.']])
add('''Original L3 comparisons mostly used 19 scenarios, English task overrides, and gpt-6-luna. The original better-hybrid report also disclosed that earlier helper calls used Chat Completions with reasoning off while standalone LLM runs used Responses with medium reasoning. The current batch uses DeepSeek with thinking disabled and 20 Chinese detailed tasks. Historical Jev model labels should be taken from each experiment's own record; the early small-task report used `jev-latest = jev-1.13.0`, which does not establish one fixed version for all later original experiments.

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
''')
sids=[r['scenario'] for r in groups['llm_only']]
index={(r['setting'],r['scenario']):r for r in rows}
table(['Scenario','Oracle','LLM-only','J','R','H'],[[sid.removeprefix('scenario_full_season_'),fmt(index['llm_only',sid]['oracle_recovered_yield_kg'])]+[fmt(index[a,sid]['recovered_yield_kg']) for a in arms] for sid in sids])
add('### 8.2 Total tokens (input + output, both providers)')
table(['Scenario','LLM-only','J','R','H'],[[sid.removeprefix('scenario_full_season_')]+[f"{index[a,sid]['total_tokens']:,}" for a in arms] for sid in sids])
add('''## 9. Evidence and reproduction index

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
''')
report_text = '\n'.join(lines)
recheck = OUT / 'terminal_recheck_2026-12-09.json'
if recheck.exists():
    verified = read(recheck)
    if verified['matches'] == verified['runs'] == 80:
        report_text = report_text.replace('\n', '\n\n> **Update — 2026-12-09:** The replay discrepancy is resolved: a corrected same-timestamp physics guard gives **80/80 matching terminal outcomes**. Live yields and tokens are unchanged. [Resolution and new evidence](REPLAY_RESOLUTION.en.md). The December 8 text and supplementary replay metrics below are retained as the original snapshot; its unresolved-replay/79-of-80 statements are superseded by this update. Other experimental limitations still apply.\n', 1)
(OUT/'REPORT.en.md').write_text(report_text,encoding='utf8')
sources=[OUT/'results.json',OUT/'statistics.json',OUT/'manifest.json',OUT/'terminal_audit.json',new/'rows.json',old/'rows.json',old/'terminal_audit.json',ROOT.parent/'FAIRY-Jev-LLM/docs/jev/review.md',ROOT.parent/'FAIRY-Jev-LLM/docs/jev/better_hybrid.md',Path('D:/qq文件夹/丰瑞/11月/Experiment Baselines_Comparison Report-261124-EN.md')]
checks={'selected_runs':80,'scenarios_per_arm':20,'repeat':1,'unique_cells':80,'all_usage_complete':True,'same_oracle_per_scenario':True,'aggregate_means_reconciled':True,'terminal_matches':sum(x['outcome_equal'] for x in audits),'terminal_audits':len(audits),'extra':extra,'source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
(OUT/'REPORT.en.audit.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'report':str(OUT/'REPORT.en.md'),'words':len(' '.join(lines).split()),'checks':{k:v for k,v in checks.items() if k not in ['extra','source_sha256']},'diagnostics':extra},ensure_ascii=False))
