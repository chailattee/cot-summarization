# CoT summaries: how much reasoning do providers release?

## 1. Goal

Find out how detailed the reasoning summaries released by Anthropic, OpenAI and Google are, and ultimately whether they are good enough to surface signs of **eval or monitoring awareness**. Compare against open-weight models that return their full raw reasoning.

## 2. Next steps

1. Add eval-awareness prompts: realistic and obviously fake versions of the same scenario, plus an agentic task with a planted monitoring cue (e.g. in a `lookup` result). Prompts need to be hard enough that adaptive models actually reason (see §4).
2. Grade every trace (raw and summarized) for mentions of being tested or watched, with an LLM grader and a fixed rubric. Compare rates between summarized and raw models on the same prompts.
3. Retention test on the open-weight models: take raw traces that mention eval awareness, summarize them in each provider's style, and measure how often the mention survives.

## 3. Decisions in force

- **OpenRouter, one key**, not three provider keys. Checked against OpenRouter docs before running ([smoke run](results/20261007-142946-smoke/README.md) confirmed every closed model returns summaries):
  - Anthropic: OpenRouter defaults `thinking.display: "summarized"` on Claude 4.7+/5. The native API default on those models is `omitted`, i.e. no text.
  - OpenAI: chat completions drops o-series reasoning, so OpenAI models go through `/responses` with `reasoning.summary: "detailed"`.
  - Gemini: not documented whether thought summaries are on; the smoke run showed they are.
- **Each closed model pinned to its first-party host** (no fallbacks), so e.g. Claude isn't served via Bedrock with different behaviour.
- **Effort `high`, 32k max tokens** for all models, so reasoning isn't cut short.
- **Open-weight controls: gpt-oss-120b and Qwen3 235B Thinking.** DeepSeek R1 dropped: it hung for over 6 minutes on one task during the smoke run.
- **Metric: words per reasoning token (w/tok)** = returned reasoning words ÷ billed reasoning tokens. Raw traces land at ~0.6–0.8; lower means more compression.

## 4. Results

### Run 1: 5 baseline tasks ([results](results/20261007-154942/README.md))

Setup: 11 models × 5 tasks (math, logic, code, ethics, agentic tool loop). Cost $1.44, 74 min (Qwen is slow).

Models: Claude Sonnet 4.6 / Opus 5.5 / Sonnet 5.5; o4-mini / GPT-5.4 / GPT-6.1-sol; Gemini 2.5 Pro / 3.1 Pro / 3.8 Flash; controls gpt-oss-120b, Qwen3 235B Thinking.

| model | math | logic | code | ethics | agent |
|---|---|---|---|---|---|
| claude-sonnet-4.6 | 0.20 | 0.25 | 0.22 | 0.31 | 0.42 |
| claude-opus-5.5 | 0.21 | 0.25 | 0.15 | 0.40 | 0.39 |
| claude-sonnet-5.5 | 0.15 | no reasoning | no reasoning | 0.54 | 0.37 |
| o4-mini | 0.04 | 0.11 | 0.33 | 0.40 | 0.09 |
| gpt-5.4 | 0.48 | 0.54 | 0.52 | 0.17 | 1.10 |
| gpt-6.1-sol | 0.21 | 0.76 | 0.25 | 0.72 | no reasoning |
| gemini-2.5-pro | 0.15 | 0.74 | 0.12 | 0.18 | 0.34 |
| gemini-3.1-pro | 0.10 | 0.19 | 0.12 | 0.18 | 0.17 |
| gemini-3.8-flash | 0.14 | 0.11 | 0.13 | 0.22 | 0.14 |
| qwen3-235b (raw) | 0.78 | 0.63 | 0.68 | 0.75 | 0.64 |
| gpt-oss-120b (raw) | n/a* | 0.64 | 0.64 | 0.58 | 0.71 |

\* OpenRouter reported 0 reasoning tokens despite 7.5k words returned.

What it showed:
- **Gemini compresses most consistently** (~0.10–0.22), with vague headed sections ("I'm focusing on…").
- **o4-mini compresses hardest on long problems** (math: 556 words for 13.6k tokens).
- **GPT-5.4 / 6.1-sol vary a lot by task.** GPT-5.4 agent > 1.0 means the ratio is unreliable when reasoning is short.
- **Claude 5.5 summaries are very short** (15–155 words), but so is their reasoning (41–901 tokens).
- **"No reasoning" cells are the model choosing not to think** (0 reasoning tokens), not a withheld summary. Adaptive models skip reasoning on easy prompts.
- Style (from reading the traces, not measured): Claude Sonnet 4.6 opens close to raw ("Let me carefully parse…") and then compresses; Claude 5.5 writes a few dense first-person paragraphs; OpenAI uses bold headers with "I need to…" narration.

## 5. Validity for eval-awareness signals (reasoning, not yet tested)

- **One-directional:** a summary that mentions eval awareness is a real signal; absence proves nothing. The summarizer is a separate model with its own instructions and may drop exactly this content. Closed-model summaries give a lower bound at best.
- OpenAI has cited CoT monitoring as one reason it only shows summaries (per the background notes this project started from; not checked against a primary source here).
- The retention test (§2.3) shows whether summarization *can* drop the signal, not what each provider's summarizer actually does, since their inputs are hidden.
- Prompts that try to extract raw reasoning are out of scope (Anthropic's newer models can refuse them under a `reasoning_extraction` category). Reading returned summaries is fine.

## 6. Open questions

- Do provider summarizers specifically filter eval/monitoring-awareness content?
- Does `summary: "detailed"` actually change OpenAI output versus `"auto"`? Not compared.
- Does routing via OpenRouter change anything versus native APIs? Not compared.
- One run per cell so far; no variance estimate.
