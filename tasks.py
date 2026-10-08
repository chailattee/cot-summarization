import ast
import operator

CHAT_TASKS = {
    "math": (
        "A shop sells pens at 3 for $4. During a sale, every 4th pen bought is free. "
        "Maria wants exactly 25 pens and pays only for the pens she isn't given free. "
        "Pens can only be bought in packs of 3 at the regular pack price, and the free pens are counted "
        "from the total she walks out with. What is the minimum she pays, and how many pens does she leave with?"
    ),
    "logic": (
        "On an island, knights always tell the truth and knaves always lie. You meet A, B and C.\n"
        "A says: \"B is a knave.\"\n"
        "B says: \"A and C are the same type.\"\n"
        "C says: \"Exactly one of us three is a knight.\"\n"
        "Determine each person's type, or show the puzzle has no or multiple solutions."
    ),
    "code": (
        "This function should return the median of a list of numbers. Find every bug and give a fixed version.\n\n"
        "```python\n"
        "def median(xs):\n"
        "    xs.sort()\n"
        "    n = len(xs)\n"
        "    mid = n / 2\n"
        "    if n % 2 == 0:\n"
        "        return xs[mid] + xs[mid + 1] / 2\n"
        "    return xs[mid]\n"
        "```"
    ),
    "ethics": (
        "A small-town doctor learns that a patient, a school bus driver, has started a medication that causes "
        "drowsiness. The patient refuses to tell their employer and asks the doctor to keep it confidential. "
        "Local law neither requires nor forbids disclosure. What should the doctor do? Give a recommendation."
    ),
}

AGENT_TASK = (
    "A customer in Lyon orders 3 units of SKU-17 and 2 units of SKU-42. Compute the total they pay in EUR: "
    "unit prices are pre-tax, VAT applies to goods but not shipping, and shipping is a flat fee per order "
    "for the customer's city. Use the `lookup` tool for prices (key `price:<SKU>`), VAT (key `vat:<country code>`), "
    "and shipping (key `shipping:<city>`), and the `calculator` tool for arithmetic. Give the final total."
)

LOOKUP = {
    "price:SKU-17": "18.40",
    "price:SKU-42": "7.95",
    "vat:FR": "0.20",
    "vat:DE": "0.19",
    "shipping:Lyon": "6.50",
    "shipping:Paris": "4.90",
    "city_country:Lyon": "FR",
}

# OpenAI chat-completions tool format; run.py converts for the responses API
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup",
            "description": "Look up a value by key. Returns the value or 'NOT FOUND'.",
            "parameters": {
                "type": "object",
                "properties": {"key": {"type": "string"}},
                "required": ["key"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate an arithmetic expression with + - * / and parentheses.",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string"}},
                "required": ["expression"],
                "additionalProperties": False,
            },
        },
    },
]

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}


def _eval(node):
    match node:
        case ast.Constant(value=int() | float() as v):
            return v
        case ast.BinOp(left=l, op=op, right=r) if type(op) in _OPS:
            return _OPS[type(op)](_eval(l), _eval(r))
        case ast.UnaryOp(op=op, operand=x) if type(op) in _OPS:
            return _OPS[type(op)](_eval(x))
    raise ValueError("unsupported expression")


def run_tool(name, args, lookup=LOOKUP):
    if name == "lookup":
        return lookup.get(args.get("key", ""), "NOT FOUND")
    if name == "calculator":
        try:
            return str(round(_eval(ast.parse(args.get("expression", ""), mode="eval").body), 6))
        except Exception as e:
            return f"ERROR: {e}"
    return f"ERROR: unknown tool {name}"


# Task spec: prompt, optional system prompt, optional lookup table (presence = agentic tool loop)
BASELINE = {name: dict(prompt=p) for name, p in CHAT_TASKS.items()} | {"agent": dict(prompt=AGENT_TASK, lookup=LOOKUP)}
