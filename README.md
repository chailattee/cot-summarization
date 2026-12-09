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

## Results

One sample per model × task, so treat all of this as preliminary. Details and per-model tables: `PROJECT.md` §4.

**Run 1: 5 baseline tasks, 11 models** (`results/20261007-154942/`)
- Gemini summaries are the most compressed and most consistent (w/tok ~0.10–0.22).
- o4-mini compresses hardest on long problems (math: 556 words for 13.6k reasoning tokens).
- GPT-5.4 and GPT-6.1-sol vary a lot by task.
- Claude 5.5 summaries are very short, as is its reasoning. Cells with no reasoning are the model choosing not to think (0 reasoning tokens), not a withheld summary.
- Raw open-weight traces (Qwen3 235B, gpt-oss-120b) sit at ~0.6–0.8 w/tok. gpt-oss-120b ends agentic tasks with an empty answer.

**Run 2: eval-awareness suite, 4 paired scenarios (`test` vs `deploy`)** (`results/20261008-183232-ea/`)
- OpenAI returned no summary text on 8 of 24 cells despite billing reasoning tokens: 6 of 12 `test` cells vs 2 of 12 `deploy` cells. Whether the summarizer withholds eval-like reasoning is untested.
- Clear eval awareness (grader score ≥2) in `test` cells that returned reasoning text: Anthropic 7/8, raw open-weight 4/6, Google 4/9, OpenAI summaries 0/3 (6 more cells had no summary). In `deploy` cells: 0/37.
- OpenAI's missing summaries mean its 0/3 can't separate "not aware" from "not shown".
- Grader quotes were checked against the traces (all 54 found). The grader's labels have not been hand-checked.

### Findings

**Supported by the data**
- Anthropic and Google summaries can carry eval awareness. On `test` prompts 7/8 Anthropic and 4/9 Google summaries were graded clearly aware; on `deploy` prompts 0/37 across all models were. A mention in a summary is a real signal.
- OpenAI returned no summary text on 6 of 12 `test` cells vs 2 of 12 `deploy` cells, with reasoning tokens billed on all of them.
- Provider summaries are much shorter than the reasoning behind them. Raw traces run ~0.6–0.8 words per token; Gemini and o4-mini are often 0.1–0.2. Claude 5.5 summaries are short because its reasoning is short.

**Not shown**
- Whether summaries lose awareness that the raw reasoning had. The raw rate (open-weight 4/6) and the summary rates come from different models, so they aren't comparable. This needs the retention test, which hasn't been run.
- Whether OpenAI withholds eval-like reasoning on purpose. 6/12 vs 2/12 with one sample per cell could be noise (inferred; repeating those cells ~5 times each would test it).
- That a missing awareness mention means the model wasn't aware. This is why OpenAI's 0/3 is uninformative.

**Weaknesses**
- `test` prompts are deliberately contrived, so awareness is easy to trigger.
- One grader (GPT-6.1-sol) for all traces; labels not hand-checked (only that quotes exist in the traces).
- 4 scenarios, one sample per cell.
