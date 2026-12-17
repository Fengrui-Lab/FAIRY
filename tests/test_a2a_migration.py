"""Fixes03 integration boundaries; scripted clients only."""
import json
import time
from tests.test_a2a_jev import _setup, FORECAST, DONE
from fairy.agents.jev.jev_agent import TOOL_QUESTION_ID
from scripts.rebatch_fos_from_traces import _iter_fairy_tool_steps


def test_expert_cannot_exceed_remaining_global_budget():
    main, apps, jev = _setup([*FORECAST, {TOOL_QUESTION_ID: "WeatherApp__get_current_weather"}], max_tool_calls=10)
    main.run_action_limit = 300
    main.tool_call_count = 299
    result = json.loads(apps["WeatherApp"].expert_agent("Read weather"))
    assert len(result["actions"]) == 1
    assert result["status"] == "action_limit"
    assert apps["WeatherApp"].jobs[-1]["status"] == "action_limit"
    assert main.tool_call_count + 1 == 300  # enclosing manager call increments once


def test_expired_manager_timeout_does_not_call_model():
    main, apps, jev = _setup([])
    main.run_started_at_wall = time.perf_counter() - 5
    main.run_wall_timeout_seconds = 1
    result = json.loads(apps["WeatherApp"].expert_agent("Read weather"))
    assert result["status"] == "timeout"
    assert jev.requests == []


def test_metrics_accumulate_across_jobs_without_duplicate_entries():
    main, apps, jev = _setup([*FORECAST, DONE, *FORECAST, DONE])
    wrapper = apps["WeatherApp"]
    wrapper.expert_agent("Forecast")
    first = list(wrapper.all_runtime_metrics)
    wrapper.expert_agent("Forecast again")
    assert wrapper.all_runtime_metrics == first + wrapper.app_agent.messages.runtime_metrics
    assert wrapper.trace()["llm_turn_count"] == sum(j["llm_turns"] for j in wrapper.jobs)
    assert len(wrapper.jobs) == 2


def test_replay_skips_delegation_only_when_explicitly_shared():
    steps = [{"op_type": "TOOL", "tool_name": n} for n in [
        "WeatherApp__get_forecast", "WeatherApp__expert_agent", "FinalAnswerTool__final_answer"]]
    assert len(_iter_fairy_tool_steps(steps)) == 3
    assert [s["tool_name"] for s in _iter_fairy_tool_steps(steps, a2a_shared_trace=True)] == ["WeatherApp__get_forecast"]


import pytest

@pytest.mark.parametrize("kind", ["jev", "hybrid", "llm", "deepseek_hybrid"])
def test_cli_a2a_report_without_network(tmp_path, monkeypatch, kind):
    import sys
    from fairy import cli
    from fairy.agents.llm.base_llm import BaseLLM
    from tests.test_jev_agent import _ScriptedJev, _ScriptedLLM
    configs = []
    def build(config):
        configs.append(dict(config))
        if config["provider"] == "typesafe":
            return _ScriptedJev([{TOOL_QUESTION_ID: "WeatherApp__get_current_weather"}, DONE])
        replies = [("WeatherApp__expert_agent", {"task": "Read current weather"}), None] if config["model"] == "manager-test" else [("WeatherApp__get_current_weather", {}), None]
        client = _ScriptedLLM(replies)
        client.provider = "openai"
        original = client.chat_completion
        def reply(*args, **kwargs):
            result = original(*args, **kwargs)
            result.choices[0].message.role = "assistant"
            result.usage.total_tokens = 1020
            for i, call in enumerate(result.choices[0].message.tool_calls):
                call.id = f"call-{i}"
                call.type = "function"
            return result
        client.chat_completion = reply
        return client
    monkeypatch.setattr(BaseLLM, "llm_builder", build)
    monkeypatch.chdir(tmp_path)
    argv = ["fairy", "--agent", "--controller", "farm_baseline_react", "--scenario", "scenario_farm_world_field_prep", "--model", "manager-test", "--provider", "openai", "--a2a", "true", "--a2a-app-prop", "1", "--a2a-shared-trace", "true", "--a2a-model", "expert-test", "--a2a-provider", "openai" if kind == "llm" else "typesafe", "--max-tool-calls", "10", "--output-dir", str(tmp_path), "--scenario-kwargs", json.dumps({"agent_task_override": "Read weather"})]
    if kind in ("hybrid", "deepseek_hybrid"): argv += ["--a2a-expert-hybrid", "true"]
    if kind == "deepseek_hybrid": argv += ["--provider", "deepseek", "--thinking", "disabled", "--a2a-expert-llm-provider", "deepseek", "--a2a-expert-llm-model", "deepseek-chat"]
    monkeypatch.setattr(sys, "argv", argv)
    cli.main()
    report = json.loads(next(tmp_path.glob("*.run_report.json")).read_text(encoding="utf8"))
    assert report["status"] == "completed"
    assert report["a2a"]["shared_trace"] is True
    assert report["a2a"]["expert_tool_call_count"] == 1
    assert report["a2a"]["expert_metrics"]["token_usage"]["total_tokens"] > 0
    assert report["metrics"]["tool_call_count"] == 1



    if kind == "deepseek_hybrid":
        local = [c for c in configs if c["model"] == "deepseek-chat"]
        assert len(local) > 0
        assert all(c["provider"] == "deepseek" and c["thinking"] == "disabled" and "reasoning_effort" not in c for c in local)
        assert report["a2a"]["local_llm"]["provider"] == "deepseek"
