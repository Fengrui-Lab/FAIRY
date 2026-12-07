import json,sys,csv,math
from pathlib import Path
from types import SimpleNamespace
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from scripts import rebatch_fos_from_traces as rb
from fairy.controllers.engine import Engine
from scripts.jev_baseline_suite import write
source=root/'validation_runs/jev_cn_single_v1'
out=root/'validation_runs/jev_cn_single_v1/replay_analysis'
paths=[next(sorted(cell.glob('attempt-*'))[-1].glob('*.run_report.json')) for arm in ['jev_only','reflex_selective','our_hybrid'] for cell in sorted((source/arm).glob('*/r1'))]
assert len(paths)==60
assert all(json.loads((p.parent/'execution.json').read_text())['state']=='finished' for p in paths)
original=rb._replay_fairy_run_bundle
terminal=[]
def equal(a,b):
 if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
 if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
 if isinstance(a,(int,float)) and isinstance(b,(int,float)):return math.isclose(a,b,rel_tol=0,abs_tol=1e-6)
 return a==b
def replay(bundle):
 scenario,env,info=original(bundle)
 outcome=Engine.outcome_summary(SimpleNamespace(scenario=scenario))
 tractor=next(a for a in scenario.apps if a.__class__.__name__=='TractorApp')
 bin_kg=tractor._grain_bin_kg
 inventory=outcome['inventory'];recovery=outcome['yield_recovery']
 stores=[s['content'] for s in bundle['workflow'].values() if s.get('tool_name')=='FarmWorldApp__store_grain' and isinstance(s.get('content'),dict) and s['content'].get('status')=='ok']
 wet=[s for s in stores if s.get('storage_grain_moisture_pct') is not None and s.get('max_storage_moisture_pct') is not None and s['storage_grain_moisture_pct']>s['max_storage_moisture_pct']]
 terminal.append({'cell':current,'scenario':bundle['scenario_id'],'outcome_equal':equal(outcome,bundle['run_report']['outcome']),'grain_bin_kg':bin_kg,'trailer_grain_kg':inventory.get('harvest_grain_kg'),'warehouse_grain_kg':inventory.get('warehouse_grain_kg'),'complete_harvest_and_storage':recovery['harvested_ridges']==recovery['ridges'] and bin_kg==0 and inventory.get('harvest_grain_kg')==0,'wet_storage_events':wet,'replay_info':info})
 return scenario,env,info
rb._replay_fairy_run_bundle=replay
rows=[]
for i,p in enumerate(paths):
 current=str(p.parent.relative_to(source))
 row=rb.replay_one_cell(p.parent,out,True,180,oracle_baseline_dir=root/'validation_runs/jev_fixes03_audit/oracle_baselines',output_rel=Path(current))
 rows.append(row)
 write(out/'rows.json',rows);write(out/'terminal_audit.json',terminal)
 print(i+1,row.get('status'),current,flush=True)
with (out/'summary_v2.csv').open('w',newline='',encoding='utf-8-sig') as f:
 keys=list(dict.fromkeys(k for r in rows for k in r))
 w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
print('Audit complete:',len(rows),'matching outcomes:',sum(x['outcome_equal'] for x in terminal),flush=True)
