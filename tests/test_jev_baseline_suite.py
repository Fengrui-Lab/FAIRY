"""Behavioral regressions for the four-arm protocol, no network."""
import json
from types import SimpleNamespace
import pytest
from tests.test_jev_agent import _ScriptedJev, _ScriptedLLM, TOOL_QUESTION_ID, _run
from tests.test_jev_better_hybrid import _run as run_hybrid, UNSURE
from fairy.agents.jev.jev_agent import PLAN_ARG
from scripts.jev_baseline_suite import completed, digest, command, summarize, write


def test_selective_low_confidence_can_replace_tool():
    helper=_ScriptedLLM([("WeatherApp__get_forecast",{"days":3})])
    agent,workflow,_=_run([
        {TOOL_QUESTION_ID:"WeatherApp__get_current_weather","_confidence":0.1},
        {TOOL_QUESTION_ID:"done"}],fallback=helper,hybrid_mode="reflex_selective")
    assert [s.tool_name for s in workflow.dag.values() if s.op_type=='TOOL']==['WeatherApp__get_forecast']
    assert len(helper.tools[0])>1
    assert agent.telemetry['decision_sources']['llm']==1


def test_selective_high_confidence_arguments_require_generation():
    helper=_ScriptedLLM([("WeatherApp__get_forecast",{"days":4})])
    agent,workflow,jev=_run([
        {TOOL_QUESTION_ID:"WeatherApp__get_forecast"},
        {TOOL_QUESTION_ID:"done"}],fallback=helper,hybrid_mode="reflex_selective")
    assert agent.telemetry['llm_fallback_triggers']['generation_required']==1
    assert all(list(q)==[TOOL_QUESTION_ID] for _,q in jev.requests)
    assert next(s for s in workflow.dag.values() if s.op_type=='TOOL').tool_args=={'days':4}


def test_selective_high_confidence_no_arguments_executes_without_llm():
    helper=_ScriptedLLM([])
    agent,workflow,_=_run([{TOOL_QUESTION_ID:"WeatherApp__get_current_weather"},{TOOL_QUESTION_ID:"done"}],
                           fallback=helper,hybrid_mode='reflex_selective')
    assert not helper.calls
    assert any(s.tool_name=='WeatherApp__get_current_weather' for s in workflow.dag.values())


def test_expired_plan_does_not_survive_eight_actions():
    agent,_,_=run_hybrid([UNSURE,{TOOL_QUESTION_ID:'done'}],
                         [('WeatherApp__get_forecast',{'days':2,PLAN_ARG:'Wait then inspect'})],plan_note=True)
    agent._action_count=agent._plan_action+8
    assert 'plan_from_advisor' not in agent._state()
    agent._store_plan('fresh')
    agent._store_plan('')
    assert agent._plan is None


def test_missing_usage_is_unknown():
    agent,_,_=run_hybrid([{TOOL_QUESTION_ID:'done'}],[])
    agent.llm.system_one=lambda *_:SimpleNamespace(choices={'q':SimpleNamespace(choice='x',confidence=1.,probabilities={'x':1.})},usage=None)
    agent._ask('test',{}, {'q':{'criteria':{'x':'x'}}})
    assert agent.messages.runtime_metrics[-1]['usage_complete'] is False
    assert agent._usage_complete is False


def test_report_alone_never_counts_as_completed(tmp_path):
    (tmp_path/'example.run_report.json').write_text('{}')
    assert not completed(tmp_path,'a')
    write(tmp_path/'execution.json',{'state':'running','fingerprint':'a'})
    assert not completed(tmp_path,'a')
    write(tmp_path/'execution.json',{'state':'failed','fingerprint':'a'})
    assert completed(tmp_path,'a')  # do not hide algorithmic failures by rerunning
    assert not completed(tmp_path,'b')


def test_tokens_are_read_from_nested_report_and_missing_remains_blank(tmp_path):
    cell=tmp_path/'llm_only'/'s'/'r1'/'attempt-001';cell.mkdir(parents=True)
    write(cell/'execution.json',{'state':'finished'})
    write(cell/'s.run_report.json',{'metrics':{'token_usage':{'total_tokens':12,'prompt_tokens':10,'completion_tokens':2},'usage_complete':True}})
    m={'settings':{'llm_only':[]},'scenarios':[{'id':'s'}],'repeats':2}
    rows=summarize(tmp_path,m)
    assert rows[0]['total_tokens']==12
    assert rows[1]['total_tokens'] is None and rows[1]['execution']=='pending'


def test_typesafe_sdk_receives_timeout(monkeypatch):
    import typesafe_sdk
    from fairy.agents.llm.typesafe_client import TypeSafeJevClient
    captured={}
    monkeypatch.setattr(typesafe_sdk,'TypeSafeClient',lambda **kw:captured.update(kw))
    TypeSafeJevClient('jev-latest',0.1,timeout=17)
    assert captured['timeout']==17
    assert captured['headers']=={'X-Region':'CN'}

@pytest.mark.parametrize('setting',['llm_only','jev_only','reflex_selective','our_hybrid'])
def test_four_cli_arms_produce_reports_without_network(tmp_path,monkeypatch,setting):
    import sys
    from fairy import cli
    from fairy.agents.llm.base_llm import BaseLLM
    from scripts.jev_baseline_suite import SETTINGS
    def build(config):
        if config['provider']=='typesafe':
            return _ScriptedJev([{TOOL_QUESTION_ID:'WeatherApp__get_current_weather'},{TOOL_QUESTION_ID:'done'}])
        client = _ScriptedLLM([('WeatherApp__get_current_weather',{}),None])
        client.provider = 'deepseek'
        original = client.chat_completion
        def reply(*args, **kwargs):
            result = original(*args, **kwargs)
            result.choices[0].message.role = 'assistant'
            result.usage.total_tokens = 1020
            for i, call in enumerate(result.choices[0].message.tool_calls):
                call.id = f'test-{i}'
                call.type = 'function'
            return result
        client.chat_completion = reply
        return client
    monkeypatch.setattr(BaseLLM,'llm_builder',build)
    monkeypatch.chdir(tmp_path)
    m={'llm_model':'fake-deepseek','jev_model':'fake-jev','max_tool_calls':10,'timeout_seconds':20,
       'max_output_tokens':8192,'temperature':0.1,'fallback_confidence':0.4,'settings':SETTINGS}
    s={'id':'scenario_farm_world_field_prep','kwargs':{'agent_task_override':'Check current weather.'}}
    monkeypatch.setattr(sys,'argv',command(m,s,setting,tmp_path)[2:])
    cli.main()
    report=json.loads(next(tmp_path.glob('*.run_report.json')).read_text())
    assert report['status']=='completed'
    assert report['a2a']['enabled'] is False
    assert report['metrics']['tool_call_count']==1


def test_missing_plain_llm_usage_flag():
    from fairy.agents.agent.messages import Messages
    messages=Messages()
    messages.llm_response(SimpleNamespace(choices=[SimpleNamespace(message={})],usage=None),0)
    assert messages.runtime_metrics[-1]['usage_complete'] is False


def test_chinese_canonical_task_uses_same_completion_rules():
    from fairy.agents.jev.done_check import done_problems
    facts={'ridges':[{'ridge_id':0,'planted':True,'harvested':False}], 'inventory':{'harvest_grain_kg':2},'steps':[]}
    problems=done_problems('完成收获并入库',facts,{})
    assert len(problems)==2


def test_region_denial_is_not_zero_yield(tmp_path):
    cell=tmp_path/'jev_only'/'s'/'r1'/'attempt-001'
    write(cell/'execution.json',{'state':'failed'})
    write(cell/'s.run_report.json',{'error':{'type':'TypeSafeAPIError','message':'451 region unavailable'},
        'usage_complete':False,'outcome':{'yield_recovery':{'recovered_yield_kg_total':0}},
        'metrics':{'token_usage':{'total_tokens':0}}})
    rows=summarize(tmp_path,{'settings':{'jev_only':[]},'scenarios':[{'id':'s'}],'repeats':1})
    assert rows[0]['infrastructure_error'] is True
    assert rows[0]['recovered_yield_kg'] is None and rows[0]['total_tokens'] is None
