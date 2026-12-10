"""Immutable AGL workflow edits; only committed versions are visible to readers."""
from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from uuid import uuid4

if __package__:
    from .data_paths import ARCHIVE_ROOT
    from .run_data import get_run_record
else:
    from data_paths import ARCHIVE_ROOT
    from run_data import get_run_record

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STORE = HERE / "local-state" / "variants"
ALLOWED = {
    "TractorApp__form_ridges": {"ridge_width_m"},
    "TractorApp__plant_seeds": {"seed_spacing_cm", "depth_cm"},
    "TractorApp__replant_seeds": {"spacing_cm", "depth_cm"},
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _digest(blob):
    return hashlib.sha256(blob).hexdigest()


def _source_hashes(row):
    names = ("workflow", "report", "oracle_definition", "oracle_baseline", "metrics")
    if any(key not in row["sources"] for key in names):
        raise ValueError("This run lacks an archived workflow, report, Oracle or score required for editing.")
    hashes = {key: _digest((ARCHIVE_ROOT / row["sources"][key]).read_bytes()) for key in names}
    if hashes["workflow"] != row["workflow_sha256"]:
        raise ValueError("The archived workflow has changed since this run was indexed.")
    return hashes


def _version_dir(run_id, variant_id):
    if not isinstance(variant_id, str) or not re.fullmatch("[a-f0-9]{32}", variant_id):
        raise KeyError("Unknown workflow version")
    directory = STORE / run_id / variant_id
    if not directory.is_dir():
        raise KeyError("Unknown workflow version")
    return directory


def _with_edits(record):
    """Expose old single-step versions through the same read API as new batches."""
    if "edits" not in record and "step_id" in record:
        record["edits"] = [{key: record[key] for key in ("step_id", "tool_name", "before", "changes")}]
    return record


def list_variants(run_id):
    row = get_run_record(run_id)
    directory = STORE / row["id"]
    if not directory.is_dir():
        return []
    files = (d / "status.json" for d in directory.iterdir() if re.fullmatch("[a-f0-9]{32}", d.name))
    return sorted((_with_edits(_read(path)) for path in files), key=lambda row: row["created_at"])


def get_variant(run_id, variant_id):
    record = get_run_record(run_id)
    directory = _version_dir(record["id"], variant_id)
    status = _with_edits(_read(directory / "status.json"))
    patch = _with_edits(_read(directory / "patch.json"))
    if patch["source_sha256"] != _source_hashes(record):
        raise ValueError("This workflow version refers to a different source revision.")
    # One full native workflow step per line; input order and original IDs are preserved.
    workflow = {}
    with (directory / "replay.jsonl").open(encoding="utf-8") as f:
        for line in f:
            step = json.loads(line)
            workflow[step["name"]] = step
    return {**status, "workflow": workflow, "patch": patch}


def _check_edit(workflow, edit):
    if not isinstance(edit, dict) or set(edit) != {"step_id", "tool_name", "changes"}:
        raise ValueError("Each edit requires a step ID, tool name and changes.")
    step_id, tool_name, changes = edit["step_id"], edit["tool_name"], edit["changes"]
    if type(step_id) is not int or step_id < 0:
        raise ValueError("Use a numeric step ID from the current workflow.")
    step_key = f"step{step_id}"
    step = workflow.get(step_key)
    if not step or step.get("tool_name") != tool_name:
        raise ValueError("The tool name and step ID do not match the selected workflow.")
    if not isinstance(tool_name, str) or tool_name not in ALLOWED or not isinstance(changes, dict) or not changes:
        raise ValueError("Choose a planting, replanting or ridge-forming parameter to edit.")
    if step.get("error_stage") == "tool_args_parse":
        raise ValueError("This step has no parsed argument object to edit.")
    before = {}
    for key, value in changes.items():
        if key not in ALLOWED[tool_name] or key not in (step.get("tool_args") or {}):
            raise ValueError("Choose an editable agronomic parameter present on this step.")
        try:
            valid = type(value) in (int, float) and math.isfinite(value) and value > 0
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError("Agronomic parameter values must be finite positive numbers.")
        if key == "depth_cm" and not 3 <= value <= 5:
            raise ValueError("The planting tool accepts sowing depth from 3 to 5 cm.")
        before[key] = step["tool_args"][key]
    return {"step_id": step_id, "tool_name": tool_name, "before": before, "changes": dict(changes)}


def _edit_context(run_id, edits, parent_id):
    if not isinstance(edits, list) or not edits:
        raise ValueError("Select at least one workflow step.")
    row = get_run_record(run_id)
    hashes = _source_hashes(row)
    parent = get_variant(run_id, parent_id) if parent_id is not None else None
    workflow = parent["workflow"] if parent else _read(ARCHIVE_ROOT / row["sources"]["workflow"])
    checked = [_check_edit(workflow, edit) for edit in edits]
    ids = {edit["step_id"] for edit in checked}
    if len(ids) != len(checked):
        raise ValueError("Each selected step must appear exactly once.")
    checked.sort(key=lambda edit: edit["step_id"])
    overrides = parent["patch"]["effective_changes"] if parent else {}
    for edit in checked:
        overrides.setdefault(f"step{edit['step_id']}", {}).update(edit["changes"])
    return row, hashes, checked, overrides


def validate_edits(run_id, edits, parent_id=None):
    return _edit_context(run_id, edits, parent_id)[2]


def validate_edit(run_id, step_id, tool_name, changes, parent_id=None):
    edit = {"step_id": step_id, "tool_name": tool_name, "changes": changes}
    return validate_edits(run_id, [edit], parent_id)[0]


def create_variant(run_id, step_id=None, tool_name=None, changes=None, parent_id=None, *, edits=None):
    if edits is None:
        edits = [{"step_id": step_id, "tool_name": tool_name, "changes": changes}]
    elif any(value is not None for value in (step_id, tool_name, changes)):
        raise ValueError("Specify a batch of edits or one step.")
    row, hashes, checked, overrides = _edit_context(run_id, edits, parent_id)
    # Preserve the revision fingerprint for equivalent historical single-step edits.
    proposal = checked[0] if len(checked) == 1 else {"edits": checked}
    directory = STORE / row["id"]
    directory.mkdir(parents=True, exist_ok=True)
    worker = HERE / "variant_worker.py"
    # Engine calls such as robot inspections allocate fresh opaque IDs. Retries
    # identify the requested revision by its inputs, independent of those IDs.
    git = shutil.which("git")
    rev = None
    if git:
        rev = subprocess.run([git, "-C", str(ROOT), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=False).stdout.strip()
    patch = {**proposal, "run_id":run_id, "parent_id":parent_id, "source_sha256":hashes,
             "effective_changes":overrides, "replay_method":"fixed-actions/recorded-overhead/v1",
             "engine_commit": rev or None, "worker_sha256": _digest(worker.read_bytes())}
    signature = json.dumps(patch, sort_keys=True, allow_nan=False)
    variant_id = _digest(signature.encode())[:32]
    final_dir = directory / variant_id
    # A single run lock covers the replay and atomic publication. A concurrent
    # retry reuses the first result without running the simulator a second time.
    with (directory / ".publish.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if final_dir.is_dir():
            return _with_edits(_read(final_dir / "status.json"))
        # The replay process needs the local simulator and indexes only.
        env = {k: v for k, v in os.environ.items()
               if k in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR", "DYLD_LIBRARY_PATH", "LD_LIBRARY_PATH")}
        env.update(PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
        try:
            output = subprocess.run(
                [sys.executable, "-B", str(worker)], cwd=directory, env=env,
                input=_json({"record": row, "modifications": overrides, "archive_root": str(ARCHIVE_ROOT)}),
                capture_output=True,
                text=True, encoding="utf-8", timeout=180,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("Simulation did not complete within the replay time limit.") from None
        if output.returncode:
            detail = output.stderr.strip().splitlines()[-1:] or ["Replay worker failed."]
            raise ValueError(detail[0].removeprefix("ValueError: ")[:500])
        result = json.loads(output.stdout)
        if hashes != _source_hashes(row):
            raise ValueError("The source revision changed during replay.")
        replay_text = "".join(_json(step) + "\n" for step in result["workflow"].values())
        report = {k: result[k] for k in ("outcome", "metrics", "baseline_metrics")}
        status = {"id":variant_id, "run_id":run_id, "parent_id":parent_id, "status":"complete",
                  "created_at":datetime.now(timezone.utc).isoformat(), **proposal, "edits":checked,
                  "metrics":result["metrics"], "baseline_verified":True}
        staging = directory / (".stage-" + uuid4().hex)
        staging.mkdir(mode=0o700)
        for name, body in (("patch.json", _json(patch)), ("replay.jsonl", replay_text),
                           ("metrics.json", _json(report)), ("status.json", _json(status))):
            with (staging / name).open("x", encoding="utf-8") as stream:
                stream.write(body)
        staging.rename(final_dir)
        return status
