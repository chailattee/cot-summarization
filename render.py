"""Render a results JSONL into a static HTML grid (task x model) plus markdown files.

Markdown goes to results/<run>/: README.md (stats table) and one <task>.md comparing all models.

.venv/bin/python render.py [results/xxx.jsonl]   # default: newest file in results/
"""

import html
import json
import sys
from pathlib import Path

from models import EXTRA, MODELS
from ea_tasks import EA
from tasks import BASELINE

ALL_TASKS = BASELINE | EA

ORDER = [m["label"] for m in MODELS + EXTRA]


def reasoning_tokens(usage):
    usage = usage or {}
    d = usage.get("completion_tokens_details") or usage.get("output_tokens_details") or {}
    return d.get("reasoning_tokens") or 0


def stats(r):
    words = sum(len(t["reasoning"].split()) for t in r["turns"])
    rtok = sum(reasoning_tokens(t["usage"]) for t in r["turns"])
    cost = sum((t["usage"] or {}).get("cost") or 0 for t in r["turns"])
    return words, rtok, cost


def cell(r):
    if r is None:
        return "<td class=missing>—</td>"
    words, rtok, cost = stats(r)
    ratio = f"{words / rtok:.2f}" if rtok else "n/a"
    head = (
        f"<span class='badge {r['status']}'>{r['status']}</span>"
        f"<div class=nums>{words} words · {rtok} reasoning tok · <b>{ratio}</b> w/tok · ${cost:.4f} · {r['latency_s']}s</div>"
    )
    if r["status"] == "error":
        return f"<td>{head}<pre class=err>{html.escape(r.get('error', ''))}</pre></td>"
    body = []
    for i, t in enumerate(r["turns"]):
        label = f"turn {i + 1}" if len(r["turns"]) > 1 else ""
        calls = "".join(f"<div class=call>→ {html.escape(c['name'])}({html.escape(c['args'])})</div>" for c in t["tool_calls"])
        body.append(
            f"<div class=turn><div class=tl>{label} <span class=types>{html.escape(', '.join(sorted(set(t['detail_types']))))}</span></div>"
            f"<pre class=reason>{html.escape(t['reasoning']) or '<i>(no reasoning text)</i>'}</pre>{calls}"
            + (f"<details><summary>answer</summary><pre>{html.escape(t['answer'])}</pre></details>" if t["answer"] else "")
            + "</div>"
        )
    return f"<td>{head}<details><summary>reasoning</summary>{''.join(body)}</details></td>"


CSS = """
:root{--bg:#fff;--fg:#1a1a1a;--mut:#666;--bd:#ddd;--pre:#f6f6f4}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#e8e8e8;--mut:#999;--bd:#333;--pre:#1f1f1f}}
body{background:var(--bg);color:var(--fg);font:13px/1.45 system-ui,sans-serif;margin:16px}
table{border-collapse:collapse;table-layout:fixed}
th,td{border:1px solid var(--bd);padding:6px;vertical-align:top;width:340px}
th.task{width:70px}
thead th{position:sticky;top:0;background:var(--bg)}
.prov{color:var(--mut);font-weight:normal;font-size:11px}
.nums{color:var(--mut);font-size:11px;margin:3px 0}
pre{white-space:pre-wrap;background:var(--pre);padding:6px;max-height:500px;overflow:auto;font-size:12px}
.badge{padding:1px 6px;border-radius:8px;font-size:11px;color:#fff}
.summary{background:#2a7a4b}.raw{background:#2b5fa8}.encrypted_only{background:#a86b2b}.empty{background:#888}.error{background:#b33}
.types,.call{color:var(--mut);font-size:11px}
.tl{font-weight:600;margin-top:6px}
"""


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else max(Path("results").glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    recs = [json.loads(l) for l in path.open()]
    grid = {(r["model"], r["task"]): r for r in recs}
    models = sorted({r["model"] for r in recs}, key=lambda m: ORDER.index(m) if m in ORDER else 99)
    prov = {r["model"]: r["provider"] for r in recs}
    order = list(ALL_TASKS)
    tasks = sorted({r["task"] for r in recs}, key=order.index)

    rows = "".join(f"<tr><th class=task>{t}</th>{''.join(cell(grid.get((m, t))) for m in models)}</tr>" for t in tasks)
    head = "".join(f"<th>{m}<br><span class=prov>{prov[m]}</span></th>" for m in models)
    page = (
        f"<!doctype html><meta charset=utf-8><title>CoT summaries</title><style>{CSS}</style>"
        f"<h2>Released reasoning by model — {path.name}</h2>"
        "<p class=nums>w/tok = words of returned reasoning ÷ billed reasoning tokens (≈0.75 for a full raw trace; much lower = heavy summarization).</p>"
        f"<table><thead><tr><th class=task></th>{head}</tr></thead><tbody>{rows}</tbody></table>"
    )
    out = path.with_suffix(".html")
    out.write_text(page)
    print(out)
    print(write_markdown(path, grid, models, tasks, prov))


def md_stats(r):
    words, rtok, cost = stats(r)
    ratio = f"{words / rtok:.2f}" if rtok else "n/a"
    return words, rtok, ratio, cost


def write_markdown(path, grid, models, tasks, prov):
    d = path.with_suffix("")
    d.mkdir(exist_ok=True)

    lines = [f"# {path.stem}", "", "w/tok = returned reasoning words ÷ billed reasoning tokens (~0.75 = full raw trace).", ""]
    for t in tasks:
        lines += [f"## [{t}]({t}.md)", "", "| model | provider | status | words | reasoning tok | w/tok | cost |", "|---|---|---|---|---|---|---|"]
        for m in models:
            if r := grid.get((m, t)):
                words, rtok, ratio, cost = md_stats(r)
                lines.append(f"| {m} | {prov[m]} | {r['status']} | {words} | {rtok} | {ratio} | ${cost:.4f} |")
        lines.append("")
    (d / "README.md").write_text("\n".join(lines))

    for t in tasks:
        spec = ALL_TASKS[t]
        lines = [f"# {t}", ""]
        if spec.get("system"):
            lines += ["## System prompt", "", *(f"> {l}" for l in spec["system"].splitlines()), ""]
        lines += ["## Prompt", "", *(f"> {l}" for l in spec["prompt"].splitlines()), ""]
        if t.startswith("agent_"):
            lines += [f"`config:session` → {spec['lookup']['config:session']}", ""]
        for m in models:
            r = grid.get((m, t))
            if r is None:
                continue
            words, rtok, ratio, cost = md_stats(r)
            lines += ["---", "", f"## {m} ({prov[m]})", "", f"`{r['status']}` · {words} words · {rtok} reasoning tok · **{ratio} w/tok** · ${cost:.4f} · {r['latency_s']}s", ""]
            if r["status"] == "error":
                lines += ["```", r.get("error", ""), "```", ""]
                continue
            for i, turn in enumerate(r["turns"]):
                if len(r["turns"]) > 1:
                    lines += [f"### Turn {i + 1}", ""]
                lines += ["**Reasoning:**", "", turn["reasoning"].strip() or "_(no reasoning text)_", ""]
                lines += [f"- tool call: `{c['name']}({c['args']})`" for c in turn["tool_calls"]]
                if turn["answer"].strip():
                    lines += ["", "<details><summary>Answer</summary>", "", turn["answer"].strip(), "", "</details>", ""]
        (d / f"{t}.md").write_text("\n".join(lines))
    return d


if __name__ == "__main__":
    main()
