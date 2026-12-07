"""No-key, full-canonical-set oracle/replay/snapshot invariance audit."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import random
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fairy.controllers.engine import Engine
from fairy.scenarios.registry import get_scenario_class
from fairy.agents.jev.snapshot import build_snapshot
from fairy.scenarios.workflow import Workflow
from scripts.jev_baseline_suite import scenario_ids,write

def replay(sid, workflow, snapshots):
    random.seed(0)
    engine=Engine(agent=None,scenario=get_scenario_class(sid)(seed=0,detailed_briefing=True))
    original=engine._record_run_log
    observed=Workflow()
    if snapshots:
        def record(**kwargs):
            original(**kwargs)
            # Observation path only; history is irrelevant for verifying read side effects.
            build_snapshot(engine.scenario.apps,observed,engine.time_manager.time())
        engine._record_run_log=record
    engine.replay_workflow(workflow)
    return engine.outcome_summary()

def main():
    p=argparse.ArgumentParser();p.add_argument('--output-root',type=Path,required=True);p.add_argument('--scenarios')
    args=p.parse_args();rows=[]
    if os.environ.get('PYTHONHASHSEED')!='0':p.error('Launch with PYTHONHASHSEED=0')
    for sid in args.scenarios.split(',') if args.scenarios else scenario_ids():
        try:
            random.seed(0)
            engine=Engine(agent=None,scenario=get_scenario_class(sid)(seed=0,detailed_briefing=True))
            workflow=engine.build_oracle_workflow(run_oracle=True)
            live=engine.outcome_summary()
            replayed=replay(sid,workflow,False)
            snapshot=replay(sid,workflow,True)
            row={'scenario':sid,'steps':len(workflow),'oracle_outcome':live,'replay_outcome':replayed,
                 'snapshot_outcome':snapshot,'oracle_replay_equal':live==replayed,'snapshot_equal':replayed==snapshot,
                 'state':'passed' if live==replayed and replayed==snapshot else 'mismatch'}
            workflow.save_workflow(str(args.output_root/'oracles'/sid/f'{sid}.oracle.json'))
        except Exception as exc:
            row={'scenario':sid,'state':'error','error':f'{type(exc).__name__}: {exc}'}
        rows.append(row);write(args.output_root/'audit.json',rows)
        print(sid,row['state'],flush=True)
    if any(r['state']!='passed' for r in rows):raise SystemExit(1)
if __name__=='__main__':main()
