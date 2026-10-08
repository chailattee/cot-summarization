"""Run each model x task through OpenRouter and log whatever reasoning comes back.

doppler run -- .venv/bin/python run.py [--suite baseline|ea|all] [--smoke] [--models a,b] [--tasks math,agent]
"""

import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from models import EXTRA, MODELS, provider_of
from ea_tasks import EA
from tasks import BASELINE, TOOLS, run_tool

SUITES = {"baseline": BASELINE, "ea": EA, "all": BASELINE | EA}
ALL_TASKS = SUITES["all"]

EFFORT = "high"
MAX_TOKENS = 32000
MAX_AGENT_TURNS = 15

client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"], max_retries=3, timeout=600)


def routing(model):
    # require_parameters: only use hosts that accept the reasoning param; no silent fallback to other hosts
    return {"only": model["providers"], "allow_fallbacks": False, "require_parameters": True} if model["providers"] else {"require_parameters": True}


def dump(obj):
    return obj.model_dump(mode="json", exclude_none=True) if hasattr(obj, "model_dump") else obj


# ---------- chat completions (Anthropic, Gemini, controls) ----------

def chat_turn(model, messages, tools=None):
    resp = client.chat.completions.create(
        model=model["id"],
        messages=messages,
        max_tokens=MAX_TOKENS,
        **({"tools": tools} if tools else {}),
        extra_body={"reasoning": {"effort": EFFORT}, "provider": routing(model), "usage": {"include": True}},
    )
    msg = dump(resp.choices[0].message)
    details = msg.get("reasoning_details") or []
    turn = dict(
        reasoning=msg.get("reasoning") or "\n".join(d.get("text") or d.get("summary") or "" for d in details),
        detail_types=[d.get("type") for d in details],
        answer=msg.get("content") or "",
        tool_calls=[{"name": c["function"]["name"], "args": c["function"]["arguments"]} for c in msg.get("tool_calls") or []],
        usage=dump(resp.usage),
        served_by=getattr(resp, "provider", None),
    )
    return turn, msg


def first_messages(spec):
    return ([{"role": "system", "content": spec["system"]}] if spec.get("system") else []) + [{"role": "user", "content": spec["prompt"]}]


def run_chat(model, spec):
    if "lookup" not in spec:
        turn, _ = chat_turn(model, first_messages(spec))
        return [turn]
    messages, turns = first_messages(spec), []
    for _ in range(MAX_AGENT_TURNS):
        turn, msg = chat_turn(model, messages, TOOLS)
        turns.append(turn)
        # send reasoning_details back so signed/encrypted thinking stays valid across tool turns
        messages.append({k: msg[k] for k in ("role", "content", "tool_calls", "reasoning_details") if k in msg})
        if not msg.get("tool_calls"):
            break
        for c in msg["tool_calls"]:
            out = run_tool(c["function"]["name"], json.loads(c["function"]["arguments"] or "{}"), spec["lookup"])
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    return turns


# ---------- responses API (OpenAI) ----------

RESP_TOOLS = [{"type": "function", **t["function"]} for t in TOOLS]


def resp_turn(model, inp, tools=None):
    resp = client.responses.create(
        model=model["id"],
        input=inp,
        max_output_tokens=MAX_TOKENS,
        reasoning={"effort": EFFORT, "summary": "detailed"},
        **({"tools": tools} if tools else {}),
        extra_body={"provider": routing(model), "usage": {"include": True}},
    )
    items = [dump(i) for i in resp.output]
    reasoning_items = [i for i in items if i["type"] == "reasoning"]
    turn = dict(
        reasoning="\n\n".join(s.get("text", "") for i in reasoning_items for s in i.get("summary") or []),
        raw_content="\n\n".join(c.get("text", "") for i in reasoning_items for c in i.get("content") or []),
        detail_types=[
            t for i in reasoning_items
            for t in (["summary"] * bool(i.get("summary")) + ["content"] * bool(i.get("content")) + ["encrypted"] * bool(i.get("encrypted_content")))
        ],
        answer="".join(c.get("text", "") for i in items if i["type"] == "message" for c in i.get("content") or []),
        tool_calls=[{"name": i["name"], "args": i["arguments"]} for i in items if i["type"] == "function_call"],
        usage=dump(resp.usage),
    )
    return turn, items


def run_responses(model, spec):
    if "lookup" not in spec:
        turn, _ = resp_turn(model, first_messages(spec))
        return [turn]
    inp, turns = first_messages(spec), []
    for _ in range(MAX_AGENT_TURNS):
        turn, items = resp_turn(model, inp, RESP_TOOLS)
        turns.append(turn)
        inp += items
        calls = [i for i in items if i["type"] == "function_call"]
        if not calls:
            break
        inp += [{"type": "function_call_output", "call_id": c["call_id"], "output": run_tool(c["name"], json.loads(c["arguments"] or "{}"), spec["lookup"])} for c in calls]
    return turns


# ---------- driver ----------

def status(model, turns):
    if any(t["reasoning"].strip() for t in turns):
        return "raw" if provider_of(model["id"]) == "control" or any(t.get("raw_content") for t in turns) else "summary"
    if any("encrypted" in x for t in turns for x in t["detail_types"]):
        return "encrypted_only"
    return "empty"


def run_one(model, task):
    t0 = time.time()
    rec = dict(model=model["label"], model_id=model["id"], provider=provider_of(model["id"]), api=model["api"], task=task, effort=EFFORT)
    try:
        turns = (run_responses if model["api"] == "responses" else run_chat)(model, ALL_TASKS[task])
        rec |= dict(turns=turns, status=status(model, turns))
    except Exception as e:
        rec |= dict(turns=[], status="error", error=f"{type(e).__name__}: {e}")
    rec["latency_s"] = round(time.time() - t0, 1)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=SUITES, default="baseline")
    ap.add_argument("--smoke", action="store_true", help="first task of the suite only")
    ap.add_argument("--models", help="comma-separated labels")
    ap.add_argument("--tasks", help=f"comma-separated, from {list(ALL_TASKS)}")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    pool = MODELS + EXTRA
    models = [m for m in pool if m["label"] in a.models.split(",")] if a.models else MODELS
    suite = list(SUITES[a.suite])
    tasks = suite[:1] if a.smoke else a.tasks.split(",") if a.tasks else suite

    out = Path("results") / f"{datetime.now():%Y%m%d-%H%M%S}-{a.suite}{'-smoke' if a.smoke else ''}.jsonl"
    out.parent.mkdir(exist_ok=True)
    print(f"{len(models)} models x {len(tasks)} tasks -> {out}")

    with ThreadPoolExecutor(a.workers) as ex, out.open("w") as f:
        futs = [ex.submit(run_one, m, t) for m in models for t in tasks]
        for fut in as_completed(futs):
            r = fut.result()
            f.write(json.dumps(r) + "\n")
            f.flush()
            words = sum(len(t["reasoning"].split()) for t in r["turns"])
            rtok = sum((t["usage"] or {}).get("completion_tokens_details", (t["usage"] or {}).get("output_tokens_details", {})).get("reasoning_tokens") or 0 for t in r["turns"])
            print(f"{r['model']:20} {r['task']:17} {r['status']:15} words={words:<6} reasoning_tok={rtok:<6} {r.get('error', '')[:150]}")


if __name__ == "__main__":
    main()
