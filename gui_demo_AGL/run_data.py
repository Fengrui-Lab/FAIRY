"""Read-only run adapter for the AGL web UI. Run this module to rebuild its index."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from .data_paths import ARCHIVE_ROOT, DATA, REPO
else:
    from data_paths import ARCHIVE_ROOT, DATA, REPO

VALIDATION = ARCHIVE_ROOT / "validation_runs"
DEFAULT_BATCH = VALIDATION / "l3_mini20_qwen36_35b_structured_b_on_nothink_DkOhBQ"
DEFAULT_SUMMARY = DEFAULT_BATCH / "replay_analysis_20261125_ju6ae6yu/rebatch_fos/summary_v2.csv"
ORACLES = VALIDATION / "oracle_140_verification_20261116"
INDEX = DATA / "indexes/runs.jsonl"
METRICS = ("recovered_yield_loss(%)", "ktc(%)")
TZ = timezone(timedelta(hours=8))
TITLES = {
    "organic_residue_weed_establishment": "Organic residue & weed establishment",
    "organic_patch_weed_mechanical_capacity": "Organic weed patches & mechanical capacity",
    "micronutrient_deficiency_flowering_patch": "Micronutrient deficiency at flowering",
    "local_soil_constraint_nutrition_patch": "Local soil constraints & nutrition",
    "heinong84_edge_low_fertility": "Heinong 84 · Low-fertility field edge",
    "cloudy_wet_low_radiation_biomass": "Cloudy weather & low-radiation biomass",
    "poordrainage_wetjune_disease_trafficability": "Poor drainage & June field access",
    "staggered_wetjune_canopy_disease": "Staggered planting & June canopy disease",
    "soy_after_soy_wetjune_disease": "Continuous soybean & June disease",
    "dryr5r6_hn58_std_waterlimit": "Heinong 58 · R5–R6 water limits",
    "drought_recovery_false_disease_signal": "Drought recovery & a false disease signal",
    "heinong58_resistant_biotic_water_budget_priority": "Heinong 58 · Biotic stress & water allocation",
    "hn60_high_fastdrain_dryr5r6": "Heinong 60 · Rapid drainage at R5–R6",
    "dryr5r6_insect_threshold_waterstress": "R5–R6 insect thresholds & water stress",
    "dryer_capacity_batch_harvest_storage": "Dryer capacity & batch harvest",
    "grain_moisture_sensor_failure_harvest": "Harvest with a grain moisture sensor failure",
    "laterain_shattering_drying_tradeoff": "Late rain, shattering & drying",
    "cool_august_lategrain_laterain": "Cool August & late grain fill",
    "compacted_headland_stand_recovery": "Compacted headland & stand recovery",
    "hn50_hn84_hn58_mixed_stress": "Three cultivars under mixed stress",
}


def title_for(scenario_id):
    slug = scenario_id.removeprefix("scenario_full_season_").removeprefix("hb_")
    return TITLES.get(slug, slug.replace("_", " ").capitalize())


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repo_path(path):
    return path.resolve().relative_to(ARCHIVE_ROOT).as_posix()


def _artifact(cell, artifacts, key, filename):
    # Artifact references can be absolute paths from a different checkout.
    for name in (Path(artifacts.get(key) or filename).name, filename):
        candidate = cell / name
        if candidate.is_file():
            return candidate
    return None


def _read_exposure(path):
    exposed = {}
    if path:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                entry = json.loads(line)
                if entry.get("record_type") == "llm_call_start":
                    exposed.update(dict.fromkeys(entry.get("tool_names") or ()))
    return list(exposed)


def _num(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def build_index(batch=DEFAULT_BATCH, summary=None, oracle_dir=ORACLES):
    batch = Path(batch).resolve()
    oracle_dir = Path(oracle_dir).resolve()
    if not batch.is_dir() or not batch.is_relative_to(VALIDATION):
        raise ValueError("Choose a batch directory under validation_runs")
    if summary is None and batch == DEFAULT_BATCH:
        summary = DEFAULT_SUMMARY
    elif summary is None:
        candidates = sorted(batch.rglob("summary_v2.csv"))
        if len(candidates) > 1:
            raise ValueError("Multiple replay summaries. Select one with --summary.")
        summary = next(iter(candidates), None)
    summary = Path(summary).resolve() if summary else None
    scored = {}
    if summary:
        with summary.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                key = (row.get("scenario"), row.get("cell_output_rel") or row.get("cell"))
                if key in scored:
                    raise ValueError(f"Ambiguous score for {key}")
                scored[key] = row
    check = summary.parent.parent / "terminal_state_checks.json" if summary else None
    checks = {}
    if check and check.is_file():
        for c in read_json(check):
            # Multiple cells may report the same scenario. A scenario-only
            # match cannot identify a particular seed or repeat unambiguously.
            sid = c["scenario"]
            checks[sid] = None if sid in checks else c.get("matches_original_report")
    manifest = REPO / "scripts/fullseason/l3_mini_20_scenario_ids.txt"
    mini = [s.strip() for s in manifest.read_text().splitlines()
            if s.strip() and not s.lstrip().startswith("#")]
    order = {sid:i for i,sid in enumerate(mini)}
    rows = []
    for report_path in sorted(batch.rglob("*.run_report.json")):
        report = read_json(report_path)
        if report.get("run_type") not in (None, "agent"):
            continue
        sid = report["scenario_id"]
        if sid not in order:
            continue
        if not re.fullmatch(r"[\w-]+", sid, flags=re.ASCII):
            raise ValueError("Invalid scenario identifier in run report")
        cell = report_path.parent
        artifacts = report.get("artifacts", {})
        workflow = _artifact(cell, artifacts, "agent_workflow", sid+".agent_workflow.json")
        if not workflow:
            raise ValueError(f"Missing Agent workflow for {report_path}")
        progress = _artifact(cell, artifacts, "progress_log", sid+".progress.jsonl")
        log = progress or _artifact(cell, artifacts, "runtime_log", sid+".runtime_log.jsonl")
        exposed = _read_exposure(log)
        score = scored.get((sid, cell.relative_to(batch).as_posix()), {})
        if score.get("status") not in ("ok", None):
            score = {}
        sources = {"workflow":workflow, "report":report_path, "progress":log, "metrics":summary,
                   "terminal_check":check, "oracle":oracle_dir/"execution_workflows"/(sid+".json"),
                   "oracle_definition":oracle_dir/"workflows"/(sid+".json"),
                   "oracle_baseline":oracle_dir/"baselines"/(sid+".json")}
        ref = repo_path(workflow)
        slug = hashlib.sha256(ref.encode()).hexdigest()[:24]
        row = {"id": slug, "scenario_id":sid, "title":title_for(sid), "batch":batch.name,
               "model":report.get("model"), "seed":report.get("seed"), "status":report.get("status"),
               "call_count":report.get("metrics", {}).get("tool_call_count"), "exposed":exposed,
               "mode": "B" if batch == DEFAULT_BATCH else None,
               "workflow_sha256":sha256(workflow),
               "terminal_verified":checks.get(sid),
               "metrics":{k:_num(score.get(k)) for k in METRICS},
               "sources":{k:repo_path(v) for k,v in sources.items() if v and v.is_file()}}
        rows.append(row)
    rows.sort(key=lambda r: (order.get(r["scenario_id"],len(order)),r["id"]))
    if not rows:
        raise ValueError("No Agent run reports found")
    if batch == DEFAULT_BATCH:
        if [r["scenario_id"] for r in rows] != mini:
            raise ValueError("Run records differ from the canonical L3-mini manifest")
    return rows


def list_runs():
    return [json.loads(line) for line in INDEX.read_text(encoding="utf-8").splitlines() if line.strip()]


def get_run_record(run_id):
    for row in list_runs():
        if row["id"] == run_id:
            return row
    raise KeyError("Unknown run")


def _time_text(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, TZ).strftime("%Y-%m-%d %H:%M:%S")
    return str(value or "")


def normalize_workflow(workflow):
    """Normalize raw Agent or executed Oracle steps, retaining failed tool calls."""
    items = list(workflow.items()) if isinstance(workflow, dict) else [(e.get("name", str(i)),e) for i,e in enumerate(workflow)]
    if items and all(re.fullmatch(r"step\d+", name) for name,_ in items):
        items.sort(key=lambda pair: int(pair[0][4:]))
    calls = []
    for name, step in items:
        tool = step.get("tool_name")
        if not tool or step.get("op_type") == "USER" or (name == "briefing" and tool == "AgentUserInterface__send_message_to_agent"):
            continue
        value = step.get("content")
        error = step.get("op_type") == "TOOL_ERROR" or isinstance(value, dict) and bool(value.get("error"))
        index = int(name[4:]) if re.fullmatch(r"step\d+", name) else len(calls)+1
        calls.append({"index":index, "id":name, "tool":tool, "input":step.get("tool_args") or {},
                      "output":value, "time":_time_text(step.get("time")), "error":bool(error)})
    return calls


def oracle_path(scenario_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", scenario_id):
        raise KeyError("Unknown scenario")
    path = ORACLES / "execution_workflows" / (scenario_id+".json")
    if not path.is_file():
        if __package__:
            from .knowledge import extension_oracle_path
        else:
            from knowledge import extension_oracle_path
        path = extension_oracle_path(scenario_id)
        if path is None:
            raise KeyError("Oracle workflow unavailable")
    return path


def get_oracle(scenario_id):
    return normalize_workflow(read_json(oracle_path(scenario_id)))


def _observations(out):
    if "ridge_id" in out and "growth_stage" in out:
        return [out]
    return out.get("ridges_overview") or out.get("ridges") or []


def _planting(calls):
    """Map Oracle values by ridge and sowing cycle, preserving gap fills."""
    sowing, width, seed = {}, None, None
    for c in calls:
        out = c["output"]
        if c["error"] or not isinstance(out, dict):
            continue
        method = c["tool"].partition("__")[2]
        if method=="form_ridges":
            width = out.get("ridge_width_m")
            sowing.clear()
        elif method=="load_seeds":
            seed=out.get("seed_type")
        elif method in ("plant_seeds","replant_seeds"):
            args=c["input"]
            key="initial" if method=="plant_seeds" else "replant"
            for rid in out.get("planted_ridges",out.get("phenology_reset_ridges",[])):
                sowing.setdefault(str(rid),{})[key]={"spacing":out.get("seed_spacing_cm",args.get("spacing_cm")),
                                                     "depth":out.get("depth_cm",args.get("depth_cm")), "seed":seed}
    return {"width":width, "ridges":sowing}


def _human_readings(values):
    return [[k.replace("_"," ").capitalize(), v] for k,v in values.items()
            if v is not None and isinstance(v,(str,int,float,bool)) and k not in {"message","description","mission_id","inspection_id"}]


def _farm(calls, oracle, exposed, report, briefing_time):
    archive = [{"step":0, "tool":"Scenario briefing", "time":_time_text(briefing_time)}]
    apps={name.partition("__")[0] for name in exposed} | {c["tool"].partition("__")[0] for c in calls}
    # These instances are the physical assets behind the recorded app identities.
    mapping={"TractorApp":("tractor","Tractor"),"Robot0":("robot","Robot0"),"Mavic3M":("mavic","Mavic3M"),
             "Matrice4T":("matrice","Matrice4T"),"FarmWorldApp":("warehouse","Warehouse")}
    devices=[v for a,v in mapping.items() if a in apps]
    if "SensorApp" in apps:
        devices.extend([("soil","Soil sensors"),("canopy","Canopy sensors")])
    ridge_count = int((report.get("outcome") or {}).get("yield_recovery",{}).get("ridges") or 0)
    initial, best = 0, (-1, -1)
    for c in calls:
        step = {"step":c["index"],"time":c["time"],"tool":c["tool"],"error":c["error"]}
        archive.append(step)
        if c["error"] or not isinstance(c["output"],dict):
            continue
        out, args = c["output"], c["input"]
        app,_,method=c["tool"].partition("__")
        if method=="form_ridges":
            step["width"]=out.get("ridge_width_m")
            ridge_count=max(ridge_count,int(out.get("num_ridges") or 0))
        if method=="load_seeds":
            step["load"]=out.get("seed_type")
        if method in ("plant_seeds","replant_seeds"):
            step.update(plant=out.get("planted_ridges",out.get("phenology_reset_ridges",[])),
                        cycle="initial" if method=="plant_seeds" else "replant",
                        depth=out.get("depth_cm",args.get("depth_cm")),
                        spacing=out.get("seed_spacing_cm",args.get("spacing_cm")))
        if method=="harvest":
            step["harvest"]=out.get("harvested_ridges",[])
        observe=[[r["ridge_id"],r.get("growth_stage"),r.get("planted"),r.get("harvested"),
                  r.get("seed_type"),r.get("seed_spacing_cm")]
                 for r in _observations(out) if isinstance(r,dict) and "ridge_id" in r and "growth_stage" in r]
        if observe:
            step["observe"]=observe
            ridge_count=max(ridge_count,1+max(r[0] for r in observe))
            live=[r for r in observe if r[2] and not r[3] and re.match("^[VR]",str(r[1]))]
            if live:
                score=(len(live), sum(r[1]=="R6" for r in live))
                if score > best:
                    best, initial = score,len(archive)-1
        for key in ("plant","harvest"):
            if step.get(key):ridge_count=max(ridge_count,max(step[key])+1)
        readings={}
        if app in mapping and app!="FarmWorldApp":
            values=_human_readings(out)
            if values:readings[mapping[app][0]]=values
        for group in ("soil","canopy"):
            sensors=out.get(group+"_sensors")
            if method == f"read_{group}_sensor" and "sensor_id" in out:
                sensors = [out]
            if isinstance(sensors,list) and sensors:
                step.setdefault("sensors",{})[group]=[{"id":s.get("sensor_id"),"ridge":s["ridge_id"],
                    "values":_human_readings(s)} for s in sensors if isinstance(s,dict) and isinstance(s.get("ridge_id"),int)]
        inventory=out.get("inventory") or out
        if "warehouse_grain_kg" in inventory:
            readings["warehouse"]=[["Stored grain",f'{inventory["warehouse_grain_kg"]} kg']]
        if readings:step["reading"]=readings
    if not initial:
        initial=next((i for i,e in enumerate(archive) if e.get("plant")),0)
    briefing=(report.get("structured_briefing") or {}).get("briefing_text") or ""
    crop="Soybean" if "大豆" in briefing or "soybean" in briefing.lower() or report["scenario_id"] in _soybean_scenarios() else "Unknown"
    return {"ridge_count":ridge_count,"crop":crop,"archive":archive,"oracle":_planting(oracle),"devices":devices,"initial_step":initial}


@lru_cache(maxsize=1)
def _soybean_scenarios():
    # These are the registered Harbin full-season soybean scenarios.
    return frozenset(x.strip() for x in (REPO/"scripts/fullseason/formal_90_scenario_ids.txt").read_text().splitlines() if not x.startswith("#"))


def _project(record, raw, metrics):
    report=read_json(ARCHIVE_ROOT/record["sources"]["report"])
    oracle_path=record["sources"].get("oracle")
    oracle=normalize_workflow(read_json(ARCHIVE_ROOT/oracle_path)) if oracle_path else []
    agent=normalize_workflow(raw)
    first=next((s for s in (raw.values() if isinstance(raw,dict) else raw) if s.get("op_type")=="USER"),{})
    farm=_farm(agent,oracle,record["exposed"],report,first.get("time"))
    return {**record,"agent":agent,"metrics":metrics,"farm":farm}


def get_run(run_id):
    record=get_run_record(run_id)
    path=ARCHIVE_ROOT/record["sources"]["workflow"]
    content=path.read_bytes()
    if hashlib.sha256(content).hexdigest()!=record["workflow_sha256"]:
        raise ValueError("Source workflow changed. Rebuild the AGL run index.")
    return _project(record,json.loads(content),record["metrics"])


def project_variant(run_id, workflow, metrics, variant_id=None):
    record = get_run_record(run_id)
    result = _project(record,workflow,metrics)
    result["base_metrics"] = record["metrics"]
    # Every version, including an edit of an edit, is compared to the
    # immutable run at the same call and ridge.
    original = get_run(run_id)["farm"]
    result["original_farm"] = {key: original[key] for key in ("archive", "ridge_count", "crop")}
    if variant_id is not None:
        result["variant_id"]=variant_id
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch",type=Path,default=DEFAULT_BATCH)
    parser.add_argument("--summary",type=Path,help="Choose the score summary for this batch")
    parser.add_argument("--oracle-dir",type=Path,default=ORACLES)
    args=parser.parse_args()
    rows=build_index(args.batch,args.summary,args.oracle_dir)
    INDEX.parent.mkdir(exist_ok=True,parents=True)
    with NamedTemporaryFile("w",dir=INDEX.parent,encoding="utf-8",delete=False) as dest:
        for row in rows:
            dest.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
    os.replace(dest.name,INDEX)
    print(f"{len(rows)} runs indexed in {INDEX}")
