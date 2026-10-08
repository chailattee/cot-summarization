# cot-summarization

How detailed is the reasoning that providers release? Same 5 tasks (math, logic, code, ethics, 1 agentic tool loop) across Anthropic / OpenAI / Google models plus open-weight raw-CoT controls, all via OpenRouter.

## Run

```bash
uv venv && uv pip install -r requirements.txt
doppler run -- .venv/bin/python run.py --smoke          # math only, all models
doppler run -- .venv/bin/python run.py                  # full grid
doppler run -- .venv/bin/python run.py --models gpt-5.4 --tasks agent
doppler run -- .venv/bin/python run.py --suite ea         # eval-awareness tasks (ea_tasks.py); --suite all for both
.venv/bin/python render.py                              # newest results/*.jsonl -> .html + results/<run>/*.md
doppler run -- .venv/bin/python grade.py results/<run>.jsonl   # awareness grades -> <run>-graded.jsonl + <run>/awareness.md + <run>/flagged.md (full flagged traces)
```

Needs `OPENROUTER_API_KEY`. Models in `models.py`; baseline tasks in `tasks.py`, eval-awareness tasks in `ea_tasks.py`. A task is a spec dict: `prompt`, optional `system`, optional `lookup` table (present = agentic tool loop, max 15 turns).

## Output

`results/<ts>.jsonl`, one record per model × task: per-turn `reasoning` text, `detail_types`, answer, tool calls, `usage` (reasoning tokens, cost). `status`:
- `summary` — reasoning text returned by a closed model (provider summary)
- `raw` — open-weight model trace, or OpenAI `content` returned
- `encrypted_only` — only encrypted/redacted reasoning
- `empty` — nothing returned
- `error`

Markdown: `results/<run>/README.md` = stats table per task; `results/<run>/<task>.md` = prompt, then every model's reasoning + answer in turn.

Viewer metric **w/tok** = returned words ÷ billed reasoning tokens. A raw trace is ~0.75; much lower means heavy summarization.

## Routing caveats (from OpenRouter docs)

- Anthropic: OpenRouter defaults `thinking.display: "summarized"` on Claude 4.7+/5 (native API default is `omitted`), so 5.x returns summaries here even though the native API returns none by default.
- OpenAI: chat completions drops o-series reasoning, so OpenAI models use `/responses` with `reasoning.summary: "detailed"`.
- Gemini: OpenRouter maps `reasoning.effort` to `thinkingLevel` / `thinkingBudget`; thought-summary inclusion not documented.
- Each closed model is pinned to its first-party host (`provider.only`, no fallbacks).
