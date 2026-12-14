"""A LlamaIndex callback handler that prices every LLM call.

::

    from llama_index.core import Settings
    from llama_index.core.callbacks import CallbackManager
    from llm_prices.integrations.llamaindex import LLMPricesHandler

    handler = LLMPricesHandler()                  # key="lpp_live_..." for live prices
    Settings.callback_manager = CallbackManager([handler])
    ...
    handler.total_cost, handler.by_model

Needs ``llama-index-core`` (``pip install "llm-prices[llamaindex]"``).
"""

from __future__ import annotations

import importlib
import threading
from typing import Any, Dict, List, Optional

from ._source import PriceSource

_cb: Any = importlib.import_module("llama_index.core.callbacks.base_handler")
_schema: Any = importlib.import_module("llama_index.core.callbacks.schema")


def _get(obj: Any, *names: str) -> Any:
    for n in names:
        v = obj.get(n) if isinstance(obj, dict) else getattr(obj, n, None)
        if v is not None:
            return v
    return None


class LLMPricesHandler(_cb.BaseCallbackHandler):  # type: ignore[misc]
    """Adds up the USD cost of every LLM event (``total_cost``, ``by_model``, ``unpriced``)."""

    def __init__(self, key: Optional[str] = None, source: Optional[PriceSource] = None) -> None:
        super().__init__(event_starts_to_ignore=[], event_ends_to_ignore=[])
        self.source = source or PriceSource(key)
        self.total_cost = 0.0
        self.by_model: Dict[str, Dict[str, float]] = {}
        self.unpriced: Dict[str, int] = {}
        self._lock = threading.Lock()

    def on_event_start(self, event_type: Any, payload: Optional[Dict[str, Any]] = None, event_id: str = "", parent_id: str = "", **kwargs: Any) -> str:
        return event_id

    def on_event_end(self, event_type: Any, payload: Optional[Dict[str, Any]] = None, event_id: str = "", **kwargs: Any) -> None:
        if event_type != _schema.CBEventType.LLM or not payload:
            return
        resp = payload.get(_schema.EventPayload.RESPONSE) or payload.get(_schema.EventPayload.COMPLETION)
        raw = _get(resp, "raw") if resp is not None else None
        usage = _get(raw, "usage", "usage_metadata") if raw is not None else None
        model = _get(raw, "model", "model_name") if raw is not None else None
        if not usage or not model:
            return
        inp = int(_get(usage, "prompt_tokens", "input_tokens") or 0)
        out = int(_get(usage, "completion_tokens", "output_tokens") or 0)
        details = _get(usage, "prompt_tokens_details")
        cached = int((_get(details, "cached_tokens") if details is not None else None) or _get(usage, "cache_read_input_tokens") or 0)
        written = int(_get(usage, "cache_creation_input_tokens") or 0)
        if _get(usage, "cache_read_input_tokens") is not None:
            inp += cached + written  # Anthropic reports uncached input separately.
        cost = self.source.cost(str(model), inp, out, cached, written)
        with self._lock:
            if cost is None:
                self.unpriced[str(model)] = self.unpriced.get(str(model), 0) + 1
                return
            self.total_cost += cost
            m = self.by_model.setdefault(str(model), {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0})
            m["calls"] += 1
            m["input_tokens"] += inp
            m["output_tokens"] += out
            m["cost"] += cost

    def start_trace(self, trace_id: Optional[str] = None) -> None:
        return None

    def end_trace(self, trace_id: Optional[str] = None, trace_map: Optional[Dict[str, List[str]]] = None) -> None:
        return None
