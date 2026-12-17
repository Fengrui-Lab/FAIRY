"""Protocol checks without network or model clients."""
from pathlib import Path
import json
import pytest
from scripts import jev_a2a_suite as suite

def test_deepseek_commands_align_all_three_roles():
    m={}; s={'id':'test','kwargs':{'detailed_briefing':True,'seed':0}}
    for arm in suite.ARMS:
        cmd=suite.command(m,s,arm,Path('output'))
        def value(flag):return cmd[cmd.index(flag)+1]
        assert value('--model')=='deepseek-chat'
        assert value('--thinking')=='disabled'
        assert value('--max-tool-calls')=='300'
        assert value('--a2a-max-tool-calls')=='10'
        assert value('--a2a-app-prop')=='1'
        if arm=='a2a_hybrid':
            assert value('--a2a-expert-llm-provider')=='deepseek'
            assert value('--a2a-expert-llm-model')=='deepseek-chat'
            assert value('--a2a-expert-llm-thinking')=='disabled'

def test_summary_adds_manager_and_experts_and_keeps_missing_usage(tmp_path):
    m={'settings':{'a2a_hybrid':[]},'scenarios':[{'id':'s'}]}
    cell=tmp_path/'a2a_hybrid/s/r1/attempt-001';cell.mkdir(parents=True)
    report={'status':'completed','metrics':{'token_usage':{'total_tokens':100}},
        'a2a':{'expert_metrics':{'token_usage':{'total_tokens':50}},'expert_traces':[{'runtime_metrics':[{'usage_complete':True}]}]}}
    path=cell/'s.run_report.json';path.write_text(json.dumps(report))
    assert suite.summarize(tmp_path,m)[0]['total_tokens']==150
    report['a2a']['expert_traces'][0]['runtime_metrics'][0]['usage_complete']=False
    path.write_text(json.dumps(report))
    assert suite.summarize(tmp_path,m)[0]['total_tokens'] is None
