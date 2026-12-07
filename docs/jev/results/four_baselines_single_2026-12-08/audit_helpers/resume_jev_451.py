import json,sys,threading
from pathlib import Path
from scripts import jev_baseline_suite as suite
original_completed=suite.completed
original_run=suite.run_cell
blocked=threading.Event()
def completed(cell,fingerprint):
 if original_completed(cell,fingerprint):
  state=json.loads((cell/'execution.json').read_text())
  reports=list(cell.glob('*.run_report.json'))
  if state['state']=='failed' and reports:
   r=json.loads(reports[0].read_text(encoding='utf8'))
   if '451' in str(r.get('error')) and r['metrics']['tool_call_count']==0:return False
  return True
 return False
def run(*args):
 if blocked.is_set():return
 original_run(*args)
 root,m,scenario,setting,repeat=args
 cells=sorted((root/setting/scenario['id']/f'r{repeat}').glob('attempt-*'))
 reports=list(cells[-1].glob('*.run_report.json'))
 if reports and '451' in str(json.loads(reports[0].read_text(encoding='utf8')).get('error')):
  blocked.set();print('Circuit breaker: new 451; no more queued requests.',flush=True)
suite.completed=completed;suite.run_cell=run
suite.main()
