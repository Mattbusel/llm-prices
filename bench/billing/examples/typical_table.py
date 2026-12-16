"""The cost code most projects ship: a hand-written (input, output) table per model, cache tokens
billed as ordinary input, and unknown models priced at $0. Run it as the 5th column:

    python ../run.py --yours examples/typical_table.py:cost
    python ../sweep.py --yours examples/typical_table.py:cost
"""

PRICES = {  # USD per 1M tokens, copied from the provider pages once
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.1, 0.5),
    "gpt-6.2-sol": (2.0, 10.0),
    "gpt-5.5": (5.0, 30.0),
    "gemini-3.1-pro-preview": (2.0, 12.0),
}


def cost(scenario):
    u = scenario["usage"]
    inp, out = PRICES.get(scenario["model"], (0.0, 0.0))
    prompt = u.get("input", 0) + u.get("cache_read", 0) + sum(v for k, v in u.items() if k.startswith("cache_write"))
    return (prompt * inp + u.get("output", 0) * out) / 1_000_000
