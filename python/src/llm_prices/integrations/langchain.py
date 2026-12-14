"""A LangChain callback handler that prices every chat model and LLM call.

::

    from llm_prices.integrations.langchain import LLMPricesCallbackHandler

    handler = LLMPricesCallbackHandler()          # bundled table; key="lpp_live_..." for live prices
    llm.invoke("hi", config={"callbacks": [handler]})
    handler.total_cost, handler.by_model

Needs ``langchain-core`` (``pip install "llm-prices[langchain]"``).
"""

from __future__ import annotations

import importlib
import threading
from typing import Any, Dict, Optional, Tuple

from ._source import PriceSource

_base: Any = importlib.import_module("langchain_core.callbacks").BaseCallbackHandler


def _usage(response: Any) -> Tuple[Optional[str], int, int, int, int]:
    """(model, input incl. cached, output, cached, cache writes) from an LLMResult."""
    model: Optional[str] = None
    inp = out = cached = written = 0
    llm_output = getattr(response, "llm_output", None) or {}
    model = llm_output.get("model_name") or llm_output.get("model")
    found = False
    for gens in getattr(response, "generations", None) or []:
        for g in gens:
            msg = getattr(g, "message", None)
            meta = getattr(msg, "usage_metadata", None) if msg is not None else None
            if meta:
                found = True
                inp += int(meta.get("input_tokens", 0))
                out += int(meta.get("output_tokens", 0))
                details = meta.get("input_token_details") or {}
                cached += int(details.get("cache_read", 0) or 0)
                written += int(details.get("cache_creation", 0) or 0)
            rmeta = getattr(msg, "response_metadata", None) if msg is not None else None
            if rmeta and not model:
                model = rmeta.get("model_name") or rmeta.get("model")
    if not found:
        tu = llm_output.get("token_usage") or llm_output.get("usage") or {}
        inp = int(tu.get("prompt_tokens", tu.get("input_tokens", 0)) or 0)
        out = int(tu.get("completion_tokens", tu.get("output_tokens", 0)) or 0)
        cached = int((tu.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0)
    return model, inp, out, cached, written


class LLMPricesCallbackHandler(_base):  # type: ignore[misc]
    """Adds up the USD cost of every LLM call it sees.

    ``total_cost`` is the sum; ``by_model`` maps each model to ``{"calls", "input_tokens",
    "output_tokens", "cost"}``; ``unpriced`` counts calls to models with no price.
    """

    def __init__(self, key: Optional[str] = None, source: Optional[PriceSource] = None) -> None:
        super().__init__()
        self.source = source or PriceSource(key)
        self.total_cost = 0.0
        self.by_model: Dict[str, Dict[str, float]] = {}
        self.unpriced: Dict[str, int] = {}
        self._lock = threading.Lock()

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        model, inp, out, cached, written = _usage(response)
        if not model:
            return
        cost = self.source.cost(model, inp, out, cached, written)
        with self._lock:
            if cost is None:
                self.unpriced[model] = self.unpriced.get(model, 0) + 1
                return
            self.total_cost += cost
            m = self.by_model.setdefault(model, {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0})
            m["calls"] += 1
            m["input_tokens"] += inp
            m["output_tokens"] += out
            m["cost"] += cost
