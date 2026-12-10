"""Re-execute a fixed FAIRY action sequence with edited parameters in an isolated process."""
from __future__ import annotations

import copy
import json
import math
from datetime import datetime
from pathlib import Path
import sys
from types import SimpleNamespace

if __package__:
    from .data_paths import ARCHIVE_ROOT
else:
    from data_paths import ARCHIVE_ROOT

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fairy.controllers.engine import Engine
from fairy.scenarios.fos.evaluation import evaluate_fos
from fairy.scenarios.workflow_validation import evaluate_workflows, workflow_from_event_log
from fairy.time_manager import TimeManager
from fairy.types import EventLog
from scripts import rebatch_fos_from_traces as replay


class SimulationClock(TimeManager):
    """Only recorded inter-call delays and actual simulated operations advance this clock."""
    def real_time_passed(self):
        return 0.0


def matches(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(matches(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(matches(x, y) for x, y in zip(a, b))
    if type(a) in (int, float) and type(b) in (int, float):
        return math.isclose(a, b, abs_tol=1e-6, rel_tol=0)
    return type(a) == type(b) and a == b


def simulate(record, workflow, modifications, base_durations=None):
    sources = record["sources"]
    report = json.loads((ARCHIVE_ROOT / sources["report"]).read_text())
    scenario = replay._instantiate_scenario_for_replay(
        record["scenario_id"], report["start_time"], report["seed"], report.get("scenario_kwargs"), report.get("init_kwargs")
    )
    clock = SimulationClock()
    clock.reset(report["start_time"])
    apps = {app.name: app for app in scenario.apps}
    for app in scenario.apps:
        app.register_time_manager(clock)
    steps = copy.deepcopy(workflow)
    events = []
    durations = {}
    offset = 0.0
    for step in replay._iter_fairy_tool_steps(steps):
        step_id = step["name"]
        tool = step["tool_name"]
        app_name, method_name = replay._tool_name_parts(tool)
        app = apps.get(app_name)
        method = getattr(app, method_name, None)
        was_error = step.get("op_type") == "TOOL_ERROR"
        if "time_before" not in step or "time_after" not in step:
            raise ValueError("Parameter replay requires exact pre/post simulation timestamps.")
        original_pre, original_post = step["time_before"], step["time_after"]
        pre = original_pre + offset
        clock.reset(pre)
        args = step["tool_args"]
        args.update(modifications.get(step_id, {}))
        parse_error = was_error and replay._tool_error_happened_before_execution(step)
        if parse_error:
            # No action ran during the original malformed request. Its parse error
            # is independent of world state and its arguments cannot be modified.
            output = step["content"]
        elif not callable(method):
            if not was_error:
                raise ValueError(f"Missing replay tool: {tool}")
            output = {"error": f"Unknown tool: {tool}"}
        else:
            try:
                output = method(**args)
            except Exception as exc:
                output = {"error": f"{type(exc).__name__}: {exc}"}
        elapsed = clock.time() - pre
        durations[step_id] = elapsed
        if base_durations is not None:
            offset += elapsed - base_durations[step_id]
        # Preserve the recorded scheduling overhead as well as inter-call gaps.
        post = original_post + offset
        clock.reset(post)
        error = parse_error or isinstance(output, dict) and "error" in output
        if base_durations is None and was_error != error:
            raise ValueError(f"Unedited execution diverged at {step_id} ({tool}).")
        step.update(time_before=pre, time_after=post,
                    time=datetime.fromtimestamp(post, tz=replay._CST).strftime("%Y-%m-%d %H:%M:%S"),
                    content=output, op_type="TOOL_ERROR" if error else "TOOL")
        if error:
            step["error_stage"] = "tool_args_parse" if parse_error else "tool_call"
        else:
            step.pop("error_stage", None)
        events.append(replay._build_completed_event_from_workflow_step(
            step, app or replay._synthetic_replay_app(app_name), method_name,
            args, pre, output, output if error else None,
            method=method or replay._named_replay_noop(method_name),
        ))
    terminal = Engine.outcome_summary(SimpleNamespace(scenario=scenario))
    if base_durations is None and not matches(terminal, report["outcome"]):
        raise ValueError("Unedited terminal state differs from the archived run; this edit cannot be scored.")
    env = SimpleNamespace(event_log=EventLog.from_list_view(events), dump_dir=None)
    fos = evaluate_fos(scenario, env, replay._gates_for_scenario(scenario),
                       extrapolate_to_maturity=True, oracle_baseline_dir=(ARCHIVE_ROOT / sources["oracle_baseline"]).parent)
    oracle = json.loads((ARCHIVE_ROOT / sources["oracle_definition"]).read_text())
    calibrated = evaluate_workflows(oracle, workflow_from_event_log(events))
    breakdown = fos.outcome_breakdown
    if breakdown.recovered_yield_loss is None:
        raise ValueError("This run lacks an Oracle recovered-yield denominator.")
    metrics = {"ktc(%)": float(replay._pct(calibrated["ktc_raw"])),
               "recovered_yield_loss(%)": float(replay._pct(breakdown.recovered_yield_loss)),
               "agent_recovered_yield_kg": round(breakdown.agent_recovered_yield_kg, 2),
               "oracle_recovered_yield_kg": round(breakdown.oracle_recovered_yield_kg, 2)}
    if base_durations is None:
        for key in ("ktc(%)", "recovered_yield_loss(%)"):
            if metrics[key] != record["metrics"].get(key):
                raise ValueError(f"Unedited {key} = {metrics[key]} does not reproduce the archived score {record['metrics'].get(key)}.")
    return steps, durations, metrics, terminal


def replay_variant(record, modifications):
    workflow = json.loads((ARCHIVE_ROOT / record["sources"]["workflow"]).read_text())
    _, durations, baseline_scores, _ = simulate(record, workflow, {})
    updated, _, metrics, terminal = simulate(record, workflow, modifications, durations)
    return {"workflow": updated, "metrics": metrics, "baseline_metrics": baseline_scores, "outcome": terminal}


if __name__ == "__main__":
    from contextlib import redirect_stdout
    import logging
    logging.disable(logging.INFO)
    job = json.load(sys.stdin)
    if Path(job["archive_root"]) != ARCHIVE_ROOT:
        raise ValueError("The active data pack changed. Restart the server before editing.")
    # Library diagnostics must never mix with the machine-readable response.
    with redirect_stdout(sys.stderr):
        result = replay_variant(job["record"], job["modifications"])
    json.dump(result, sys.stdout, ensure_ascii=False, allow_nan=False)
