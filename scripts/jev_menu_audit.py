"""Run the existing oracle-following fake Jev over a prepared manifest, without keys."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.jev_baseline_suite import write

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite-root',type=Path,required=True);p.add_argument('--audit-root',type=Path,required=True)
    args=p.parse_args();suite=args.suite_root.resolve();audit=args.audit_root.resolve()
    m=json.loads((suite/'manifest.json').read_text(encoding='utf8'))
    def run(s):
        sid=s['id'];cell=audit/'menu_checks'/sid;cell.mkdir(parents=True,exist_ok=True)
        env={**os.environ,'PYTHONPATH':str(ROOT),'PYTHONHASHSEED':'0','PYTHONIOENCODING':'utf-8'}
        with (cell/'stdout.log').open('w',encoding='utf8') as out,(cell/'stderr.log').open('w',encoding='utf8') as err:
            try:
                r=subprocess.run([sys.executable,str(ROOT/'scripts/jev_offline_check.py'),'-s',sid,
                    '--oracle-dir',str(audit/'oracles'),'--output-dir',str(cell),'--tasks-dir',str(suite/'tasks')],
                    env=env,cwd=cell,stdout=out,stderr=err,timeout=180)
                code=r.returncode
            except subprocess.TimeoutExpired:code='timeout'
        result=json.loads((cell/'offline_check.json').read_text()) if (cell/'offline_check.json').exists() else {}
        row={'scenario':sid,'returncode':code,**result}
        print(sid,code,len(result.get('missing_values',[])),flush=True)
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,m['scenarios']))
    write(audit/'menu_audit.json',rows)
    if any(r['returncode']!=0 for r in rows):raise SystemExit(1)
if __name__=='__main__':main()
