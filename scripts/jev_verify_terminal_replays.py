"""Verify selected saved trajectories offline; never run a model or replace live results."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fairy.controllers.engine import Engine
from scripts import rebatch_fos_from_traces as rb


def equal(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    if isinstance(a, (float, int)) and isinstance(b, (float, int)):
        return math.isclose(a, b, rel_tol=0, abs_tol=1e-6)
    return a == b


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists; choose a new audit path')
    rows = json.loads(args.results.read_text(encoding='utf8'))
    records = []
    for i, row in enumerate(rows, 1):
        bundle = rb._load_fairy_run_bundle(Path(row['artifact_dir']))
        if bundle is None:
            raise ValueError(f"Missing bundle: {row['artifact_dir']}")
        scenario, _, info = rb._replay_fairy_run_bundle(bundle)
        outcome = Engine.outcome_summary(SimpleNamespace(scenario=scenario))
        records.append(dict(setting=row['setting'], scenario=row['scenario'],
                            artifact_dir=row['artifact_dir'],
                            outcome_equal=equal(outcome, bundle['run_report']['outcome']),
                            live_outcome=bundle['run_report']['outcome'], replay_outcome=outcome,
                            replay_info={k:v for k,v in info.items() if k not in ('scenario_kwargs','init_kwargs')}))
        if i % 10 == 0:
            print(f'{i}/{len(rows)} replayed; {sum(r["outcome_equal"] for r in records)} matched', flush=True)
    payload = dict(tolerance=1e-6, runs=len(records), matches=sum(r['outcome_equal'] for r in records),
                   results_sha256=hashlib.sha256(args.results.read_bytes()).hexdigest(),
                   physics_source_sha256=hashlib.sha256((ROOT/'fairy/apps/farm_world/physics_orchestrator.py').read_bytes()).hexdigest(),
                   records=records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Saved {args.output}: {payload['matches']}/{payload['runs']} matched")
    if payload['matches'] != payload['runs']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
