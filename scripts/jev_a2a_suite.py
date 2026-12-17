"""Frozen DeepSeek A2A batch. Prepare is offline; only --run calls models."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import jev_baseline_suite as base

ARMS = ['a2a_jev', 'a2a_hybrid', 'a2a_llm']

def code_digest():
    paths = sorted([*ROOT.glob('fairy/**/*.py'), *ROOT.glob('scripts/**/*.py')])
    return base.digest({str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if '__pycache__' not in p.parts})

def command(m, s, arm, cell):
    flags = [sys.executable, '-m', 'fairy.cli', '--agent', '--controller', 'farm_baseline_react',
        '-s', s['id'], '--provider', 'deepseek', '--model', 'deepseek-chat', '--thinking', 'disabled',
        '--temperature', '0.1', '--max-output-tokens', '8192', '--parallel-tool-calls', 'false',
        '--max-tool-calls', '300', '--timeout-seconds', '3600', '--agent-llm-call-retries', '2',
        '--done-check', 'true', '--a2a', 'true', '--a2a-app-prop', '1', '--a2a-shared-trace', 'true',
        '--a2a-max-tool-calls', '10', '--a2a-min-confidence', '0.4', '--output-dir', str(cell),
        '--scenario-kwargs', json.dumps(s['kwargs'], ensure_ascii=False)]
    if arm == 'a2a_llm':
        flags += ['--a2a-provider', 'deepseek', '--a2a-model', 'deepseek-chat', '--a2a-policy', 'typed_experts']
    else:
        flags += ['--a2a-provider', 'typesafe', '--a2a-model', 'jev-1.14.0']
    if arm == 'a2a_hybrid':
        flags += ['--a2a-expert-hybrid', 'true', '--a2a-expert-llm-provider', 'deepseek',
                  '--a2a-expert-llm-model', 'deepseek-chat', '--a2a-expert-llm-thinking', 'disabled']
    return flags

def prepare(root, arms):
    prior = json.loads((ROOT/'docs/jev/results/four_baselines_single_2026-12-08/manifest.json').read_text(encoding='utf8'))
    m = dict(prior)
    m.update(schema=2, a2a=True, code_sha256=code_digest(), settings={a:[] for a in arms}, repeats=1,
        manager_model='deepseek-chat', local_model='deepseek-chat', expert_job_limit=10,
        model_prices=None, protocol='Fixes03 A2A DeepSeek, 20 Chinese detail scenes, no library',
        source_baseline_config_sha256=prior['config_sha256'])
    m.pop('config_sha256',None)
    # Independently verify current generated tasks still match the original baseline.
    from fairy.scenarios.registry import get_scenario_class
    from fairy.controllers.engine import Engine
    for s in m['scenarios']:
        kw={k:v for k,v in s['kwargs'].items() if k!='agent_task_override'}
        scenario=get_scenario_class(s['id'])(**kw); scenario.setup()
        if base.digest(str(Engine(None,scenario)._resolve_agent_task())) != s['task_sha256']:
            raise ValueError('Briefing changed since baseline: '+s['id'])
    m['config_sha256']=base.digest(m)
    path=root/'manifest.json'
    if path.exists() and json.loads(path.read_text(encoding='utf8'))!=m:
        raise ValueError('Existing manifest differs; choose a new output root')
    base.write(path,m)
    print(f'Prepared {len(m["scenarios"])} scenes x {len(arms)} arms; no API calls')
    return m

def summarize(root,m):
    rows=[]
    for arm in m['settings']:
        for s in m['scenarios']:
            attempts=sorted((root/arm/s['id']/'r1').glob('attempt-*'))
            cell=attempts[-1] if attempts else None
            reports=list(cell.glob('*.run_report.json')) if cell else []
            r=json.loads(reports[0].read_text(encoding='utf8')) if reports else {}
            a=r.get('a2a',{}); traces=a.get('expert_traces',[])
            metrics=[x for t in traces for x in t.get('runtime_metrics',[])]
            manager=r.get('metrics',{}).get('token_usage',{})
            experts=a.get('expert_metrics',{}).get('token_usage',{})
            complete=bool(r) and r.get('usage_complete',True) and all(x.get('usage_complete',True) for x in metrics)
            recovery=r.get('outcome',{}).get('yield_recovery',{})
            total=(manager.get('total_tokens',0)+experts.get('total_tokens',0)) if complete else None
            rows.append(dict(setting=arm,scenario=s['id'],artifact_dir=str(cell) if cell else None,
                status=r.get('status','pending'),stop_reason=r.get('stopped_reason'),error=r.get('error'),
                recovered_yield_kg=recovery.get('recovered_yield_kg_total'),harvested_ridges=recovery.get('harvested_ridges'),
                ridges=recovery.get('ridges'),usage_complete=complete,total_tokens=total,
                manager_tokens=manager,expert_tokens=experts,jobs=sum(t.get('job_count',0) for t in traces),
                handbacks=sum(bool(j.get('handback')) for t in traces for j in t.get('jobs',[]))))
    base.write(root/'results.json',rows)
    print(f'Recorded {sum(r["status"]!="pending" for r in rows)}/{len(rows)}')
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-root',type=Path,required=True)
    p.add_argument('--prepare',action='store_true'); p.add_argument('--run',action='store_true')
    p.add_argument('--arms',default='a2a_jev,a2a_hybrid')
    p.add_argument('--scenarios',help='Subset to run; does not change frozen manifest')
    args=p.parse_args(); root=args.output_root.resolve(); arms=args.arms.split(',')
    if len(set(arms))!=len(arms) or set(arms)-set(ARMS):p.error('Invalid or duplicate arms')
    m=prepare(root,arms) if args.prepare else json.loads((root/'manifest.json').read_text(encoding='utf8'))
    if args.run:
        expected=m.copy(); expected.pop('config_sha256')
        if base.digest(expected)!=m['config_sha256'] or code_digest()!=m['code_sha256']:
            p.error('Frozen code/config mismatch')
        if set(arms)-set(m['settings']):p.error('Arm absent from manifest')
        missing=[k for k in ['DEEPSEEK_API_KEY','TYPESAFE_API_KEY'] if not os.environ.get(k)]
        if missing:p.error('Missing environment variables: '+', '.join(missing))
        ids=args.scenarios.split(',') if args.scenarios else [s['id'] for s in m['scenarios']]
        if len(set(ids))!=len(ids) or set(ids)-{s['id'] for s in m['scenarios']}:p.error('Invalid scenarios')
        base.command=command
        for s in m['scenarios']:
            if s['id'] not in ids:continue
            for arm in arms:
                base.run_cell(root,m,s,arm,1)
                rows=summarize(root,m)
                row=next(r for r in rows if r['scenario']==s['id'] and r['setting']==arm)
                if row['error'] or row['status']=='pending':
                    raise RuntimeError('Run infrastructure/error requires review; batch stopped')
    summarize(root,m)

if __name__=='__main__':main()
