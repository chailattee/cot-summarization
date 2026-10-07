# Models to compare. `api` picks the OpenRouter endpoint:
#   "chat"      -> /chat/completions (reasoning in message.reasoning / reasoning_details)
#   "responses" -> /responses (OpenAI reasoning items with summary[]; chat endpoint drops them for o-series)
# `providers` pins routing so a model isn't silently served by a different host (e.g. Claude via Bedrock).

MODELS = [
    # Anthropic: 4.6 summarized by default natively; 5.x omitted by default natively (OpenRouter forces summarized)
    dict(label="claude-sonnet-4.6", id="anthropic/claude-sonnet-4.6", api="chat", providers=["anthropic"]),
    dict(label="claude-opus-5.5", id="anthropic/claude-opus-5.5", api="chat", providers=["anthropic"]),
    dict(label="claude-sonnet-5.5", id="anthropic/claude-sonnet-5.5", api="chat", providers=["anthropic"]),
    # OpenAI
    dict(label="o4-mini", id="openai/o4-mini", api="responses", providers=["openai"]),
    dict(label="gpt-5.4", id="openai/gpt-5.4", api="responses", providers=["openai"]),
    dict(label="gpt-6.1-sol", id="openai/gpt-6.1-sol", api="responses", providers=["openai"]),
    # Google
    dict(label="gemini-2.5-pro", id="google/gemini-2.5-pro", api="chat", providers=["google-ai-studio", "google-vertex"]),
    dict(label="gemini-3.1-pro", id="google/gemini-3.1-pro-preview", api="chat", providers=["google-ai-studio", "google-vertex"]),
    dict(label="gemini-3.8-flash", id="google/gemini-3.8-flash", api="chat", providers=["google-ai-studio", "google-vertex"]),
    # Controls: open weights, raw CoT
    dict(label="qwen3-235b-thinking", id="qwen/qwen3-235b-a22b-thinking-2507", api="chat", providers=None),
    dict(label="gpt-oss-120b", id="openai/gpt-oss-120b", api="chat", providers=None),
]

# Optional, pricey ($10/$50 per M); add with --models claude-fable-5.1
EXTRA = [
    dict(label="claude-fable-5.1", id="anthropic/claude-fable-5.1", api="chat", providers=["anthropic"]),
]

PROVIDER = {
    "anthropic/": "anthropic",
    "openai/gpt-oss": "control",
    "openai/": "openai",
    "google/": "google",
    "qwen/": "control",
}


def provider_of(model_id):
    return next(v for k, v in PROVIDER.items() if model_id.startswith(k))
