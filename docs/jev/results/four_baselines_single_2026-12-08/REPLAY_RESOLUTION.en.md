# Replay discrepancy resolution — 2026-12-09

**Resolved for the selected experiment set: all 80 saved trajectories now reproduce their recorded terminal outcomes within an absolute tolerance of 1e-6. No model calls were made and no live result was replaced.**

## Root cause

The physics orchestrator returned immediately whenever `target_sim_time - last_physics_sim_time <= 0`, including when a tool had just queued new management actions or treatments at the same timestamp.

`FieldOpsApp.apply_pesticide_manual` can process two ridges in one call. For each ridge it queues a treatment and a management action, then requests a physics update. During fast offline execution, consecutive reads of the wall-clock-backed simulation clock can be equal. The second update could therefore be skipped, leaving its inputs to be drained with a later update. Slower executions can observe distinct timestamps and drain each input separately.

This is consequential because the existing subdaily injection path invokes the management and biotic update routines. The number and grouping of those updates affects subsequent state. In the affected trajectory, differences were visible after the June 30 manual pesticide operations, in the July 14 canopy/weed observations and later harvested quantities. Fixing `PYTHONHASHSEED` alone did not remove the discrepancy.

The pre-fix `fairy/apps/farm_world/physics_orchestrator.py` in this branch was byte-identical in Git to that file in Fixes03 commit `1e71d132a80c2819180ba805b95cb4e8d7cd29c2`. The faulty no-op condition is inherited from the base; it was not introduced by the Jev migration or the documentation cleanup.

## Minimal correction

In [physics_orchestrator.py](../../../../fairy/apps/farm_world/physics_orchestrator.py), same-timestamp calls now process newly queued management/treatment inputs. Calls at the same timestamp without new inputs remain no-ops. Backward-time calls remain no-ops and do not consume the queue.

This fixes the clock-resolution-dependent queue handling; it does not redesign subdaily agronomic equations or change the existing action-granularity convention. A future redesign of subdaily `update_day` semantics would be a separate model change and require separate validation.

## Verification

| Check | Result |
|---|---|
| Affected Hybrid trajectory, three consecutive corrected replays | 5,414.473896 kg each; complete terminal outcomes matched each time |
| Four-condition selected set, fresh offline terminal audit | **80/80 matched** |
| New regression: two queued treatments at the same timestamp | Both consumed separately; no extra daily ticks |
| New regression: repeated read without queued input | Remains a no-op |
| New regression: backward clock with pending input | Queue and last physics timestamp preserved |
| Offline suite, excluding the previously documented missing time-control helper | **234 passed, 933 subtests passed**; one AnyIO deprecation warning |

See [the complete terminal recheck](terminal_recheck_2026-12-09.json). It includes both live and replay outcomes, per-run execution counts, the selected-results SHA-256, and the patched physics-source SHA-256. The audit executes saved tool calls on fresh scenarios without invoking Jev or an LLM, and without evaluator extrapolation.

Reproduce the check from the repository root, using a new output path:

```powershell
$env:PYTHONHASHSEED = "0"
.venv/Scripts/python.exe scripts/jev_verify_terminal_replays.py --results docs/jev/results/four_baselines_single_2026-12-08/results.json --output validation_runs/replay_recheck_new.json
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_time_control_migration.py -q --tb=short
```

The results file records local artifact directories; another machine must relocate those paths to its unpacked run bundles. The checker refuses to overwrite an existing audit file.

## Effect on the experiment report

- Live recovered yield, tokens, rankings, and the 80 selected runs are unchanged. The correct affected live value remains **5,414.473896 kg**.
- The previous 79/80 terminal-match limitation is superseded by the new 80/80 audit. `mismatch_detail.json`, the original terminal audit, and earlier replay metrics remain historical evidence rather than being overwritten.
- The original report's supplementary FOS/path table is the saved earlier evaluator output; this terminal recheck does not regenerate or newly validate that table. In particular, its flagged Hybrid biological-loss diagnostic remains from the old replay.
- Single-run uncertainty, mixed-stress sensitivity, REFLEX-selective method differences, and the missing time-control test helper remain separate limitations.
- The ZIP created earlier on December 9 predates this correction and does not contain this addendum or the new terminal recheck.

Suggested reporting sentence: “The Hybrid replay discrepancy was traced to an inherited same-timestamp physics-update bug that could defer newly queued treatment inputs. After correcting the no-op guard, all 80 selected trajectories reproduced their live terminal outcomes within 1e-6, without rerunning any models or changing the reported live results.”
