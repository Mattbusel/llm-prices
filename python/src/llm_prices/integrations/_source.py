"""One price lookup for every integration: the bundled table, or the live Pro table."""

from __future__ import annotations

import os
import threading
import time
from typing import Any, Dict, Optional

from .._core import Usage, lookup, lookup_provider

LIVE_TTL_SECONDS = 3600.0


def _key(key: Optional[str]) -> Optional[str]:
    k = key if key is not None else os.environ.get("LLM_PRICES_KEY", "")
    return k.strip() or None


def _rate(row: Dict[str, Any], name: str, fallback: float) -> float:
    v = row.get(name)
    if isinstance(v, dict):
        v = v.get("5m", next(iter(v.values()), None))
    return float(v) if isinstance(v, (int, float)) else fallback


class PriceSource:
    """Prices token counts in USD.

    Without a key it uses the table bundled with this package. With a key (argument or
    ``LLM_PRICES_KEY``) it uses the live llm-prices Pro table, fetched once and refreshed
    after an hour; if the live table cannot be read it falls back to the bundled one.

    >>> PriceSource(key="").cost("claude-sonnet-4-6", input_tokens=1_000_000, output_tokens=0)
    3.0
    """

    def __init__(self, key: Optional[str] = None, base_url: str = "https://prices.tensorust.com") -> None:
        self.key = _key(key)
        self.base_url = base_url
        self._rows: Optional[Dict[str, Dict[str, Any]]] = None
        self._fetched = 0.0
        self._lock = threading.Lock()

    @property
    def live(self) -> bool:
        """True when a Pro key is set."""
        return self.key is not None

    def _live_rows(self) -> Optional[Dict[str, Dict[str, Any]]]:
        if self.key is None:
            return None
        with self._lock:
            if self._rows is None or time.monotonic() - self._fetched > LIVE_TTL_SECONDS:
                from ..pro import Pro, ProError

                try:
                    models = Pro(self.key, self.base_url).prices()["models"]
                except ProError:
                    return self._rows
                rows: Dict[str, Dict[str, Any]] = {}
                for m in models:
                    for mid in [m["model"], *(m.get("aliases") or [])]:
                        rows.setdefault(f"{m['provider']}/{mid}", m)
                        rows.setdefault(mid, m)
                self._rows, self._fetched = rows, time.monotonic()
            return self._rows

    def cost(
        self,
        model: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cached_tokens: int = 0,
        cache_write_tokens: int = 0,
        provider: Optional[str] = None,
    ) -> Optional[float]:
        """USD for one call. ``input_tokens`` includes ``cached_tokens`` (OpenAI convention).
        None when the model has no price."""
        uncached = max(0, input_tokens - cached_tokens)
        rows = self._live_rows()
        if rows is not None:
            row = rows.get(f"{provider}/{model}" if provider else model) or rows.get(model)
            if row is not None and isinstance(row.get("input"), (int, float)) and isinstance(row.get("output"), (int, float)):
                inp = float(row["input"])
                return (uncached * inp + cached_tokens * _rate(row, "cache_read", inp) + cache_write_tokens * _rate(row, "cache_write", inp) + output_tokens * float(row["output"])) / 1e6
        p = lookup_provider(provider, model) if provider else None
        p = p or lookup(model)
        if p is None:
            return None
        b = p.cost_usage(Usage(input=uncached, cache_read=cached_tokens, cache_write_5m=cache_write_tokens, output=output_tokens))
        return None if b is None else float(b.total)
