"""llm-prices itself, as a --yours column (its result is reproducible: the code is public).

    python score.py --yours examples/llm_prices_cost.py:cost --share "llm-prices" --public-code
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run  # noqa: E402


def cost(scenario):
    try:
        return run.run_llm_prices(scenario)
    except run.Unsupported:
        return None
