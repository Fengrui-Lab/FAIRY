"""Serve FAIRY's local agronomic workspace and its run-scoped editing API."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import secrets
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
import uvicorn

import deepseek_editor
import knowledge
import run_data
import variants

from data_paths import DATA as ASSETS
STATIC = HERE / "static"
# Lifetimes are process-local. Completed workflow versions live on disk.
proposals: dict[str, dict] = {}
replay_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agl-replay")


class WorkspaceStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def error(message, status):
    return JSONResponse({"error": str(message)}, status_code=status)


async def handle_error(request, exc):
    if isinstance(exc, KeyError):
        return error("The requested run, version or source was not found.", 404)
    if isinstance(exc, deepseek_editor.ModelUnavailable):
        return error(str(exc), 503)
    return error(str(exc), 422)


async def payload(request):
    origin = request.headers.get("origin")
    if origin and (urlsplit(origin).netloc != request.headers.get("host") or urlsplit(origin).scheme not in ("http","https")):
        raise ValueError("Open the editor from this local workspace.")
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise ValueError("Send an application/json request.")
    raw = bytearray()
    async for part in request.stream():
        if len(raw) + len(part) > 16384:
            raise ValueError("The edit request is too long.")
        raw.extend(part)
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, ValueError):
        raise ValueError("Invalid JSON request.") from None
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value


def run_version(run_id, version):
    if not version:
        return run_data.get_run(run_id)
    item = variants.get_variant(run_id, version)
    return run_data.project_variant(run_id, item["workflow"], item["metrics"], version)


def workspace_data(run_id, version):
    run = run_version(run_id, version)
    library = knowledge.get_library(run["scenario_id"])
    neighbor = next(iter(library["neighbors"]), None)
    peer = run_data.get_oracle(neighbor["scenario_id"]) if neighbor else []
    return {"run": run, "library": library, "peer": peer, "versions": variants.list_variants(run_id)}


async def catalog(request):
    rows = await run_in_threadpool(run_data.list_runs)
    return JSONResponse({"runs": [{k: r[k] for k in ("id","scenario_id","title")} for r in rows],
                         "deepseek": deepseek_editor.model_status()})


async def workspace(request):
    body = await run_in_threadpool(workspace_data, request.path_params["run_id"], request.query_params.get("version"))
    return JSONResponse(body, headers={"Cache-Control": "no-store"})


async def oracle(request):
    sid = request.path_params["scenario_id"]
    return JSONResponse(await run_in_threadpool(run_data.get_oracle, sid))


async def raw_oracle(request):
    path = await run_in_threadpool(run_data.oracle_path, request.path_params["scenario_id"])
    return FileResponse(path, media_type="application/json")


async def document(request):
    path = knowledge.document_path(request.path_params["source_id"])
    return FileResponse(path, media_type="application/pdf")


async def proposal(request):
    args = await payload(request)
    run_id = request.path_params["run_id"]
    parent = args.get("parent_id") or None
    if parent is not None and not isinstance(parent, str):
        raise ValueError("Invalid parent version.")
    if ("step_ids" in args) == ("step_id" in args):
        raise ValueError("Provide the selected steps exactly once.")
    legacy = "step_id" in args
    selected = args.get("step_id") if legacy else args.get("step_ids")
    if legacy and type(selected) is not int or not legacy and not isinstance(selected, list):
        raise ValueError("Provide a numeric step ID or a list of selected step IDs.")
    run = await run_in_threadpool(run_version, run_id, parent)
    proposed = await run_in_threadpool(deepseek_editor.propose, run, selected, args.get("instruction"))
    edits = [proposed] if legacy else proposed
    checked = await run_in_threadpool(variants.validate_edits, run_id, edits, parent_id=parent)
    now = time.monotonic()
    for token, item in list(proposals.items()):
        if item["state"] != "replaying" and now - item["created"] > 3600:
            proposals.pop(token, None)
    token = secrets.token_urlsafe(24)
    proposals[token] = {"run_id": run_id, "parent": parent, "edits": edits, "created": now, "state": "proposed"}
    result = {"proposal_id": token, "edits": checked}
    if len(edits) == 1:
        result["arguments"] = edits[0]
    return JSONResponse(result)


def find_proposal(request):
    item = proposals.get(request.path_params["token"])
    if not item or item["run_id"] != request.path_params["run_id"]:
        raise KeyError("Missing proposal")
    return item


async def run_replay(item):
    def execute():
        return variants.create_variant(item["run_id"], edits=item["edits"], parent_id=item["parent"])
    try:
        result = await asyncio.get_running_loop().run_in_executor(replay_pool, execute)
        item.update(state="complete", version_id=result["id"])
    except (ValueError, RuntimeError, KeyError) as exc:
        item.update(state="failed", error=str(exc))
    except Exception:
        logging.exception("AGL replay failed")
        item.update(state="failed", error="Replay failed. See the local server log.")


async def job(request):
    item = find_proposal(request)
    if request.method == "POST":
        await payload(request)
        if item["state"] == "proposed":
            item["state"] = "replaying"
            item["task"] = asyncio.create_task(run_replay(item))
    return JSONResponse({k:item[k] for k in ("state","version_id","error") if k in item},
                        headers={"Cache-Control": "no-store"})


routes = [
    Route("/api/runs", catalog),
    Route("/api/runs/{run_id}", workspace),
    Route("/api/runs/{run_id}/proposals", proposal, methods=["POST"]),
    Route("/api/runs/{run_id}/proposals/{token}", job, methods=["GET", "POST"]),
    Route("/api/oracle/{scenario_id}", oracle),
    Route("/api/oracle/{scenario_id}/raw", raw_oracle),
    Route("/api/document/{source_id}", document),
    Mount("/assets/pics", StaticFiles(directory=ASSETS / "pics")),
    Mount("/assets/crop-stages", StaticFiles(directory=ASSETS / "crop-stages")),
    Mount("/assets/covers", StaticFiles(directory=ASSETS / "covers", check_dir=False)),
    Mount("/", WorkspaceStaticFiles(directory=STATIC, html=True)),
]
app = Starlette(routes=routes, exception_handlers={KeyError:handle_error, ValueError:handle_error,
                                                    deepseek_editor.ModelUnavailable:handle_error})
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1","localhost","[::1]","testserver"])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4178)
    port = parser.parse_args().port
    print(f"FAIRY Agronomic Workspace: http://127.0.0.1:{port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
