"""Freeze four DeepSeek/Jev baselines; no API calls unless --run is explicit."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SETTINGS = {
    "llm_only": ["--controller", "farm_baseline_react", "--provider", "deepseek"],
    "jev_only": ["--controller", "farm_jev", "--provider", "typesafe"],
    "reflex_selective": ["--controller", "farm_jev", "--provider", "typesafe", "--hybrid-mode", "reflex_selective"],
    "our_hybrid": ["--controller", "farm_jev", "--provider", "typesafe", "--hybrid-mode", "full", "--fallback-memory", "lean", "--plan-note", "true", "--budget-note", "true"],
}

def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)

def code_digest():
    files = subprocess.check_output(["git", "ls-files", "fairy", "scripts", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().splitlines()
    return digest({name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files if (ROOT/name).is_file()})

def scenario_ids():
    return [s.strip() for s in (ROOT/"scripts/fullseason/l3_mini_20_scenario_ids.txt").read_text().splitlines() if s.strip() and not s.startswith("#")]

def prepare(args):
    from fairy.scenarios.registry import get_scenario_class
    from fairy.controllers.engine import Engine
    from fairy.agents.agent.toolset_builder import build_toolset
    from fairy.agents.jev.menu import build_tool_menus
    from fairy.controllers.agent_builder import FARM_AGENT_HIDDEN_TOOL_NAMES
    ids = args.scenarios.split(",") if args.scenarios else scenario_ids()
    unknown = set(ids) - set(scenario_ids())
    if unknown or len(ids) != len(set(ids)):
        raise ValueError(f"Unknown or duplicate scenario: {sorted(unknown)}")
    scenarios = []
    for sid in ids:
        kwargs = {"detailed_briefing": True, "structured_briefing": None, "seed": args.seed}
        scenario = get_scenario_class(sid)(**kwargs)
        scenario.setup()
        engine = Engine(agent=None, scenario=scenario)
        task = str(engine._resolve_agent_task())
        if not task.strip():
            raise ValueError(f"Empty task: {sid}")
        _, _, tools = build_toolset(list(scenario.apps), excluded_tool_names=FARM_AGENT_HIDDEN_TOOL_NAMES)
        farm = next(a for a in scenario.apps if a.__class__.__name__ == "FarmWorldApp")
        menus = build_tool_menus(tools, task_text=task, num_ridges=farm.num_ridges)
        scenarios.append({"id": sid, "kwargs": {**kwargs, "agent_task_override": task},
                          "task_sha256": digest(task), "menu_tools": len(menus),
                          "tools_without_jev_menu": sorted(set(tools)-set(menus))})
    oracle_paths = {sid: args.oracle_baselines / f"{sid}.json" for sid in ids}
    missing_oracles = [sid for sid, path in oracle_paths.items() if not path.exists()]
    if missing_oracles:
        raise ValueError(f"Build oracle baselines first: {missing_oracles}")
    oracle_values = {sid: json.loads(path.read_text(encoding="utf8")) for sid, path in oracle_paths.items()}
    manifest = {"schema": 1,
        "oracle_baselines": {sid: {"sha256": digest(value), "recovered_yield_kg_total": value["recovered_yield_kg_total"]} for sid, value in oracle_values.items()}, "code_sha256": code_digest(),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
        "scenario_source": "Fixes03 canonical l3_mini_20; no separate clean-up revision supplied",
        "task_source": "current scenario briefing, original language, identical across arms",
        "llm_model": args.model, "jev_model": args.jev_model, "jev_region": os.environ.get("TYPESAFE_REGION", "CN").strip(), "thinking": "disabled",
        "max_output_tokens": 8192, "parallel_tool_calls": False, "temperature": 0.1,
        "max_tool_calls": 300, "timeout_seconds": 3600, "request_timeout_seconds": 120,
        "done_check": True, "fallback_confidence": 0.4, "a2a": False, "library": False,
        "repeats": args.repeats, "seed": args.seed, "settings": SETTINGS, "scenarios": scenarios}
    manifest["config_sha256"] = digest(manifest)
    path = args.output_root / "manifest.json"
    if path.exists() and json.loads(path.read_text(encoding="utf8")) != manifest:
        raise ValueError("Manifest already exists with different code/configuration; use a new output root")
    # Validate the complete manifest before touching any existing task artifacts.
    for scenario in scenarios:
        task_path = args.output_root / "tasks" / f"{scenario['id']}.txt"
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text(scenario["kwargs"]["agent_task_override"], encoding="utf8")
    write(path, manifest)
    print(f"Prepared {len(scenarios)} scenarios x 4 arms x {args.repeats} repeats; no keys used", flush=True)
    return manifest

def command(manifest, scenario, setting, cell):
    m = manifest
    cmd = [sys.executable, "-m", "fairy.cli", "-s", scenario["id"], "--agent",
        "--model", m["llm_model"] if setting == "llm_only" else m["jev_model"],
        "--max-tool-calls", str(m["max_tool_calls"]), "--timeout-seconds", str(m["timeout_seconds"]),
        "--max-output-tokens", str(m["max_output_tokens"]), "--temperature", str(m["temperature"]),
        "--parallel-tool-calls", "false", "--a2a", "false", "--done-check", "true",
        "--agent-llm-call-retries", "2", "--output-dir", str(cell),
        "--scenario-kwargs", json.dumps(scenario["kwargs"], ensure_ascii=False), *m["settings"][setting]]
    if setting in ("our_hybrid", "reflex_selective"):
        cmd += ["--fallback-provider", "deepseek", "--fallback-model", m["llm_model"],
                "--fallback-confidence", str(m["fallback_confidence"])]
    return cmd

def completed(cell, fingerprint):
    status = cell / "execution.json"
    if not status.exists():
        return False
    data = json.loads(status.read_text())
    # Completed includes a recorded algorithmic failure/timeout, never silently rerun those.
    return data.get("fingerprint") == fingerprint and data.get("state") in ("finished", "failed", "timeout")

def run_cell(root, m, scenario, setting, repeat):
    parent = root/setting/scenario["id"]/f"r{repeat}"
    fingerprint = digest([m["config_sha256"], scenario["id"], setting, repeat])
    attempts = sorted(parent.glob("attempt-*"))
    if attempts and completed(attempts[-1], fingerprint):
        print(f"resume {setting}/{scenario['id']}/r{repeat}", flush=True)
        return
    cell = parent / f"attempt-{len(attempts)+1:03d}"
    cell.mkdir(parents=True)
    write(cell/"execution.json", {"state": "running", "fingerprint": fingerprint})
    env = {**os.environ, "PYTHONHASHSEED": str(m["seed"]), "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": str(ROOT), "TYPESAFE_REGION": m.get("jev_region", "CN"), "FAIRY_LLM_REQUEST_TIMEOUT_S": str(m["request_timeout_seconds"])}
    start = time.monotonic()
    state, code = "failed", None
    # Each run gets its own cwd: CLI's legacy export cleanup must not race other cells.
    with (cell/"stdout.log").open("w",encoding="utf8") as out, (cell/"stderr.log").open("w",encoding="utf8") as err:
        try:
            result = subprocess.run(command(m, scenario, setting, cell.resolve()), cwd=cell, env=env,
                                    stdout=out, stderr=err, timeout=m["timeout_seconds"]+30)
            code = result.returncode
            state = "finished" if code == 0 and (cell/f"{scenario['id']}.run_report.json").exists() else "failed"
        except subprocess.TimeoutExpired:
            state = "timeout"
    write(cell/"execution.json", {"state": state, "returncode": code, "fingerprint": fingerprint,
                                  "wall_seconds": time.monotonic()-start})
    print(f"{state} {setting}/{scenario['id']}/r{repeat}", flush=True)

def summarize(root, m):
    rows = []
    for setting in m["settings"]:
        for scenario in m["scenarios"]:
            for repeat in range(1,m["repeats"]+1):
                attempts = sorted((root/setting/scenario["id"]/f"r{repeat}").glob("attempt-*"))
                cell = attempts[-1] if attempts else None
                execution = json.loads((cell/"execution.json").read_text()) if cell and (cell/"execution.json").exists() else {}
                reports = list(cell.glob("*.run_report.json")) if cell else []
                report = json.loads(reports[0].read_text(encoding="utf8")) if reports else {}
                inventory = report.get("outcome",{}).get("inventory",{})
                recovery = report.get("outcome",{}).get("yield_recovery",{})
                metrics = report.get("metrics",{})
                tokens = metrics.get("token_usage", {})
                telemetry = report.get("controller_telemetry",{})
                error = report.get("error") or {}
                error_type = error.get("type", "")
                infrastructure_error = any(word in error_type for word in ("API", "Authentication", "Connection", "RateLimit"))
                complete_usage = bool(report) and report.get("usage_complete", True) and telemetry.get("usage_complete", True)
                row = {"setting":setting,"scenario":scenario["id"],"repeat":repeat,
                    "execution":execution.get("state","pending"),"stop_reason":report.get("stopped_reason"),
                    "infrastructure_error":infrastructure_error,"error_type":error_type,
                    "warehouse_grain_kg":inventory.get("warehouse_grain_kg"),
                    "recovered_yield_kg":recovery.get("recovered_yield_kg_total"),
                    "harvested_ridges":recovery.get("harvested_ridges"),"ridges":recovery.get("ridges"),
                    "usage_complete":complete_usage,"total_tokens":tokens.get("total_tokens") if complete_usage else None,
                    "jev_input_tokens":telemetry.get("jev_input_tokens"),
                    "llm_input_tokens":telemetry.get("llm_tokens",{}).get("prompt_tokens"),
                    "llm_cached_tokens":telemetry.get("llm_tokens",{}).get("cached_tokens"),
                    "llm_output_tokens":telemetry.get("llm_tokens",{}).get("completion_tokens"),
                    "tool_calls":metrics.get("tool_call_count"),"wall_seconds":execution.get("wall_seconds"),
                    "artifact_dir":str(cell) if cell else None}
                if setting == "llm_only" and complete_usage:
                    row.update(llm_input_tokens=tokens.get("prompt_tokens"),llm_cached_tokens=tokens.get("cached_tokens"),
                               llm_output_tokens=tokens.get("completion_tokens"))
                if infrastructure_error:
                    row["warehouse_grain_kg"] = None
                    row["recovered_yield_kg"] = None
                oracle_kg = m.get("oracle_baselines",{}).get(scenario["id"],{}).get("recovered_yield_kg_total")
                row["oracle_recovered_yield_kg"] = oracle_kg
                row["recovered_yield_loss_pct"] = 100 * (1-row["recovered_yield_kg"]/oracle_kg) if oracle_kg and row["recovered_yield_kg"] is not None else None
                row["decision_sources"] = json.dumps(telemetry.get("decision_sources",{}),sort_keys=True)
                if not complete_usage:
                    for key in ("jev_input_tokens","llm_input_tokens","llm_cached_tokens","llm_output_tokens"):
                        row[key] = None
                row["all_ridges_harvested"] = bool(recovery.get("ridges")) and recovery.get("harvested_ridges")==recovery.get("ridges")
                rows.append(row)
    write(root/"results.json",rows)
    with (root/"results.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines=["# Four-baseline execution status", "", "No imputed values: pending/missing metrics remain blank.", "", "| Arm | Recorded / planned | All ridges harvested |", "|---|---|---|"]
    for setting in m["settings"]:
        group=[r for r in rows if r["setting"]==setting]
        lines.append(f"| {setting} | {sum(r['execution'] not in ('pending','running') for r in group)}/{len(group)} | {sum(r['all_ridges_harvested'] for r in group)} |")
    from statistics import mean
    lines += ["", "Available-case means (inspect coverage before comparing; failures are retained):", "", "| Arm | Yield observations | Mean recovered kg | Mean loss % | Token observations | Mean tokens |", "|---|---|---|---|---|---|"]
    for setting in m["settings"]:
        group=[r for r in rows if r["setting"]==setting]
        valid_y=[r for r in group if r["recovered_yield_kg"] is not None]
        valid_t=[r for r in group if r["total_tokens"] is not None]
        def avg(group,key):
            values=[r[key] for r in group if r[key] is not None]
            return f"{mean(values):.3f}" if values else "pending"
        lines.append(f"| {setting} | {len(valid_y)}/{len(group)} | {avg(valid_y,'recovered_yield_kg')} | {avg(valid_y,'recovered_yield_loss_pct')} | {len(valid_t)}/{len(group)} | {avg(valid_t,'total_tokens')} |")
    write(root/"aggregates.json", {"planned":len(rows),"recorded":sum(r['execution'] not in ('pending','running') for r in rows)})
    (root/"SUMMARY.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-root",type=Path,required=True)
    p.add_argument("--prepare",action="store_true");p.add_argument("--run",action="store_true")
    p.add_argument("--summarize",action="store_true");p.add_argument("--scenarios")
    p.add_argument("--oracle-baselines",type=Path,default=ROOT/"validation_runs/jev_fixes03_audit/oracle_baselines")
    p.add_argument("--model",default="deepseek-chat");p.add_argument("--jev-model",default="jev-latest")
    p.add_argument("--repeats",type=int,default=1);p.add_argument("--seed",type=int,default=0)
    p.add_argument("--workers",type=int,default=1)
    p.add_argument("--settings", help="Run only these comma-separated arms; retain all arms in the manifest and summary")
    args=p.parse_args();args.output_root=args.output_root.resolve()
    if args.repeats<1 or args.workers<1:p.error("repeats/workers must be positive")
    m=prepare(args) if args.prepare else json.loads((args.output_root/"manifest.json").read_text(encoding="utf8"))
    if digest({k:v for k,v in m.items() if k!="config_sha256"}) != m["config_sha256"]:
        p.error("Manifest hash mismatch")
    if args.run:
        if code_digest()!=m["code_sha256"]:p.error("Code changed since prepare; create a new manifest/output root")
        selected = args.settings.split(",") if args.settings else list(m["settings"])
        if not selected or set(selected)-set(m["settings"]):p.error("Unknown setting")
        if len(selected) != len(set(selected)):p.error("Duplicate settings would run the same cell concurrently")
        required = set()
        if any(b != "jev_only" for b in selected): required.add("DEEPSEEK_API_KEY")
        if any(b != "llm_only" for b in selected): required.add("TYPESAFE_API_KEY")
        missing=[k for k in sorted(required) if not os.environ.get(k)]
        if missing:p.error("Missing environment variables: "+", ".join(missing))
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs=[pool.submit(run_cell,args.output_root,m,s,b,r) for s in m["scenarios"] for r in range(1,m["repeats"]+1) for b in selected]
            for job in jobs:job.result()
    rows=summarize(args.output_root,m)
    if args.run and any(r["execution"] in ("failed","timeout") for r in rows if r["setting"] in selected):raise SystemExit(1)

if __name__=="__main__":main()
