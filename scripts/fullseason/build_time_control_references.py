"""Export a new, immutable reference bundle for the formal 140 scenarios.

Uses the existing oracle executor, baseline builder and workflow format. It does
not change replay or scoring. Set PYTHONHASHSEED=0 for reproducible comparisons.
Existing output directories are refused; use a new version for each build.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.build_oracle_baselines import (
    _baseline_to_dict, _build_one_baseline, _formal_fullseason_scenarios,
    _selected_l2_l1_scenarios, _workflow_error_returns,
)
from fairy.controllers.engine import Engine
from fairy.scenarios.registry import get_scenario_class
from fairy.scenarios.workflow_validation import (
    _make_serializable, workflow_from_oracle_events,
)
from fairy.time_manager import TimeManager


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def comparable(value):
    """Exclude run identifiers and wall-clock build metadata, not farm state."""
    ignored = {"op_id", "action_id", "mission_id", "inspection_id",
               "built_at", "build_duration_s"}
    if isinstance(value, dict):
        return {k: comparable(v) for k, v in value.items() if k not in ignored}
    if isinstance(value, list):
        return [comparable(v) for v in value]
    return value


def baseline_comparable(value):
    value = comparable(value)
    if isinstance(value.get("donothing"), dict):
        value["donothing"].pop("duration_s", None)
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--compare-to", type=Path)
    parser.add_argument("--allow-legacy-commit", action="store_true")
    args = parser.parse_args()
    if os.environ.get("PYTHONHASHSEED") != "0":
        parser.error("Run with PYTHONHASHSEED=0")
    ids = sorted(set(_formal_fullseason_scenarios() + _selected_l2_l1_scenarios()))
    if len(ids) != 140:
        parser.error(f"Expected the approved 140-scenario scope, got {len(ids)}")
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for directory in ("baselines", "workflows", "execution_workflows", "terminal_states"):
        (out / directory).mkdir()
    sources = sorted(set(ROOT.glob("fairy/**/*.py")) | set(ROOT.glob("scripts/**/*.py")))
    manifests = sorted((ROOT / "scripts/fullseason").glob("*scenario_ids.txt"))
    manifest = {
        "reference_version": args.version, "status": "building",
        "built_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "scenario_ids": ids,
        "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sources + manifests},
        "simulation_clock": "wall-time contribution frozen; explicit offsets unchanged",
        "workflow_time_basis": "existing workflow_from_oracle_events; scorer reconstructs advance_time",
        "baseline_options": {"max_days": 180, "include_donothing": True},
        "comparison_source": str(args.compare_to.resolve()) if args.compare_to else None,
        "legacy_commit_nodes": 0, "failures": [], "comparison_differences": [],
    }
    write_json(out / "manifest.json", manifest)
    with patch.object(TimeManager, "real_time_passed", return_value=0.0):
        for index, sid in enumerate(ids, 1):
            try:
                scenario = get_scenario_class(sid)()
                engine = Engine(None, scenario)
                execution = engine.run_scenario_oracle()
                errors = _workflow_error_returns(execution)
                if errors:
                    raise RuntimeError(f"Oracle returned errors: {errors}")
                workflow = workflow_from_oracle_events(scenario)
                legacy = sum(s["tool_name"].endswith("__commit_daily_physics")
                             for s in workflow.values())
                manifest["legacy_commit_nodes"] += legacy
                if legacy and not args.allow_legacy_commit:
                    raise RuntimeError("Oracle still uses commit_daily_physics")
                state = _make_serializable({
                    "simulation_timestamp": engine.time_manager.time(),
                    "apps": {app.name: app.get_state() for app in scenario.apps},
                })
                baseline = _baseline_to_dict(_build_one_baseline(sid, 180, include_donothing=True))
                if (baseline.get("tool_errors")
                        or baseline.get("donothing", {}).get("error")
                        or baseline.get("extrapolation", {}).get("error")):
                    raise RuntimeError("Baseline contains oracle or do-nothing errors")
                for directory, data in (("workflows", workflow),
                                        ("execution_workflows", execution.to_dict()),
                                        ("terminal_states", state), ("baselines", baseline)):
                    write_json(out / directory / f"{sid}.json", data)
                if args.compare_to:
                    for directory, data, normalize in (("terminal_states", state, comparable),
                                                       ("baselines", baseline, baseline_comparable)):
                        old = json.loads((args.compare_to / directory / f"{sid}.json").read_text())
                        if normalize(old) != normalize(data):
                            manifest["comparison_differences"].append({"scenario_id": sid, "artifact": directory})
            except Exception as exc:
                manifest["failures"].append({"scenario_id": sid, "error": repr(exc)})
            if index % 10 == 0 or index == len(ids):
                write_json(out / "manifest.json", manifest)
                print(f"{index}/{len(ids)} failures={len(manifest['failures'])} differences={len(manifest['comparison_differences'])}", flush=True)
    manifest["status"] = "complete" if not manifest["failures"] and not manifest["comparison_differences"] else "failed"
    manifest["artifact_sha256"] = {
        str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.glob("*/*.json"))
    }
    write_json(out / "manifest.json", manifest)
    return 0 if manifest["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
