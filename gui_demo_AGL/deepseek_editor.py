"""Ask DeepSeek to propose one bounded set of edits to selected workflow steps."""
from __future__ import annotations

import json
import os

from openai import APIConnectionError, APIStatusError, OpenAI

if __package__:
    from .variants import ALLOWED
else:
    from variants import ALLOWED


class ModelUnavailable(RuntimeError):
    pass


def model_status():
    return {"configured": bool(os.environ.get("DEEPSEEK_API_KEY", "").strip()),
            "model": os.environ.get("AGL_DEEPSEEK_MODEL", "deepseek-flash")}


def _selection(run, ids):
    if not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids):
        raise ValueError("Select one or more numeric workflow step IDs.")
    if len(set(ids)) != len(ids):
        raise ValueError("Each selected step must appear exactly once.")
    available = {s["index"]: s for s in run["agent"] if s["tool"] in ALLOWED}
    if any(i not in available for i in ids):
        raise ValueError("Choose planting, replanting or ridge-forming steps in this workflow.")
    return [available[i] for i in sorted(ids)]


def _tool_spec(steps, single):
    fields = sorted({key for s in steps for key in ALLOWED[s["tool"]] if key in s["input"]})
    properties = {
        field: {"type": "number", "description": "New value in " + ("metres." if field.endswith("_m") else "centimetres.")}
        for field in fields
    }
    item = {
        "type": "object", "additionalProperties": False, "required": ["step_id", "tool_name", "changes"],
        "properties": {
            "step_id": {"type": "integer", "enum": [s["index"] for s in steps]},
            "tool_name": {"type": "string", "enum": sorted({s["tool"] for s in steps})},
            "changes": {"type": "object", "properties": properties, "additionalProperties": False},
        },
    }
    parameters = item if single else {
        "type": "object", "additionalProperties": False, "required": ["edits"],
        "properties": {"edits": {"type": "array", "items": item, "minItems": len(steps), "maxItems": len(steps)}},
    }
    return {"type": "function", "function": {
        "name": "propose_workflow_edit",
        "description": "Propose numeric parameter changes for every selected step, using each step's editable fields.",
        "parameters": parameters,
    }}


def _checked_response(args, steps, single):
    if single:
        edits = [args]
    elif isinstance(args, dict) and set(args) == {"edits"} and isinstance(args["edits"], list):
        edits = args["edits"]
    else:
        raise ValueError("DeepSeek returned an invalid batch proposal.")
    received = {}
    selected = {step["index"]: step for step in steps}
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != {"step_id", "tool_name", "changes"}:
            raise ValueError("DeepSeek returned an invalid workflow edit.")
        i = edit["step_id"]
        if type(i) is not int or i not in selected or i in received or edit["tool_name"] != selected[i]["tool"]:
            raise ValueError("The proposal does not match the selected steps and tools.")
        changes = edit["changes"]
        fields = ALLOWED[selected[i]["tool"]].intersection(selected[i]["input"])
        if not isinstance(changes, dict) or not changes or not set(changes) <= fields:
            raise ValueError(f"Step {i} contains an unsupported parameter change.")
        received[i] = edit
    if received.keys() != selected.keys():
        raise ValueError("The proposal did not include every selected step.")
    ordered = [received[i] for i in selected]
    return ordered[0] if single else ordered


def propose(run, step_id, instruction):
    # The integer form retains the original single-step tool request and return shape.
    single = type(step_id) is int
    steps = _selection(run, [step_id] if single else step_id)
    if not isinstance(instruction, str) or not 1 <= len(instruction.strip()) <= 4000:
        raise ValueError("Enter an edit of up to 4,000 characters.")
    config = model_status()
    if not config["configured"]:
        raise ModelUnavailable("A DeepSeek API key is required. Restart start.sh and enter a valid key.")
    context = {"instructions": instruction.strip(), "selected_steps": [
        {"step_id": s["index"], "tool_name": s["tool"], "current_input": s["input"],
         "editable_fields": sorted(ALLOWED[s["tool"]].intersection(s["input"]))} for s in steps
    ]}
    system = (
        "Use propose_workflow_edit for explicit numerical changes to selected farm workflow steps. "
        "Return each selected ID exactly once with its original tool and its own changed fields and values. "
        "Plant spacing maps to seed_spacing_cm for planting and spacing_cm for replanting; sowing depth is depth_cm. "
        "Respect units and calculate relative changes from each step's current input. "
        "If the requested scope does not match the selection, a value is missing, or a change is unclear, "
        "ask for clarification in English. Never choose values from agronomic advice. Do not claim that replay ran."
    )
    try:
        with OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com",
                    timeout=75, max_retries=0) as client:
            answer = client.chat.completions.create(
                model=config["model"], tools=[_tool_spec(steps, single)],
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": json.dumps(context, ensure_ascii=False)}],
                extra_body={"thinking": {"type": "disabled"}}, max_tokens=min(8192, 500 + 110 * len(steps)))
    except APIStatusError as exc:
        if exc.status_code in (401, 403):
            raise ModelUnavailable("DeepSeek rejected the API key. Restart start.sh with a valid DeepSeek key.") from None
        if exc.status_code == 402:
            raise ModelUnavailable("DeepSeek reports insufficient account balance. Check the account for this key.") from None
        raise ModelUnavailable(f"DeepSeek returned HTTP {exc.status_code}. Check model access and try again.") from None
    except APIConnectionError:
        raise ModelUnavailable("DeepSeek is unreachable. Check the network connection and try again.") from None
    message = answer.choices[0].message
    calls = message.tool_calls or []
    if not calls:
        raise ValueError(message.content or "Specify a parameter and its new value.")
    if len(calls) != 1 or calls[0].function.name != "propose_workflow_edit":
        raise ValueError("DeepSeek did not return one complete proposal.")
    try:
        args = json.loads(calls[0].function.arguments)
    except (TypeError, ValueError):
        raise ValueError("DeepSeek returned an unreadable edit. Try again.") from None
    return _checked_response(args, steps, single)
