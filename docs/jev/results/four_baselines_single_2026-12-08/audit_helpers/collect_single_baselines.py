import json,csv,statistics,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from scripts.jev_baseline_suite import summarize
p=root/'validation_runs/jev_cn_single_v1'
m=json.loads((p/'manifest.json').read_text(encoding='utf8'))
new=summarize(p,m)
old=json.loads((root/'validation_runs/deepseek_jev_four_baselines_v2/results.json').read_text(encoding='utf8'))
rows=[dict(r,provenance='deepseek_jev_four_baselines_v2, repeat 1') for r in old if r['setting']=='llm_only' and r['repeat']==1]
rows += [dict(r,provenance='jev_cn_single_v1, repeat 1') for r in new if r['setting']!='llm_only']
assert len(rows)==80
out=p/'combined';out.mkdir(exist_ok=True)
(out/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
with (out/'results.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
lines=['# Four baselines: L3-mini 20, one run per scenario','','Knowledge mode: detail=true; B+G(v1) library disabled; A2A=false. LLM-only reuses repeat 1 without outcome-based selection.','','| Method | Recorded / 20 | Yield observations | Mean recovered kg | Token observations | Mean tokens | All ridges harvested |','|---|---:|---:|---:|---:|---:|---:|']
for arm in m['settings']:
 group=[r for r in rows if r['setting']==arm]
 ys=[r['recovered_yield_kg'] for r in group if r['recovered_yield_kg'] is not None]
 ts=[r['total_tokens'] for r in group if r['total_tokens'] is not None]
 y=f'{statistics.mean(ys):.2f}' if ys else 'pending';t=f'{statistics.mean(ts):,.0f}' if ts else 'pending'
 lines.append(f"| {arm} | {sum(r['execution'] not in ['pending','running'] for r in group)}/20 | {len(ys)} | {y} | {len(ts)} | {t} | {sum(r['all_ridges_harvested'] for r in group)} |")
(out/'SUMMARY.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
print('\n'.join(lines[-4:]))
