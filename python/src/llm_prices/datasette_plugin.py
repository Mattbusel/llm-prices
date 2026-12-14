"""Datasette plugin: LLM prices as SQL functions.

Installed with the package (``pip install datasette llm-prices``); Datasette loads it through the
``datasette`` entry point. Every database connection gets:

``llm_cost(model, input_tokens, output_tokens)``
    USD for one call at the model's standard price, or NULL for an unknown model.
``llm_cost(model, input_tokens, output_tokens, cached_input_tokens)``
    The same, with ``cached_input_tokens`` (a part of ``input_tokens``) billed at the
    prompt-cache read price.
``llm_price_input(model)`` / ``llm_price_output(model)``
    USD per 1M tokens, or NULL.
``llm_price_checked(model)``
    ISO date the price was read from the provider's pricing page.

Model ids resolve the way :func:`llm_prices.lookup` does: dated ids, Bedrock and Vertex ids and
``provider/model`` prefixes all work. For the ``llm`` CLI's ``logs.db``::

    select model, count(*) as calls,
           round(sum(llm_cost(model, input_tokens, output_tokens)), 4) as usd
    from responses group by model order by usd desc

>>> import sqlite3
>>> conn = sqlite3.connect(":memory:")
>>> prepare_connection(conn)
>>> conn.execute("select llm_price_input('claude-sonnet-4-6'), llm_cost('nope', 1, 1)").fetchone()
(3.0, None)
"""

from __future__ import annotations

from typing import Any, Callable, Optional, TypeVar

from ._core import Usage, lookup

_F = TypeVar("_F", bound=Callable[..., Any])

try:  # Datasette is optional: without it this module is still importable and testable.
    from datasette import hookimpl as _hookimpl  # type: ignore[import-not-found, unused-ignore]
except ImportError:  # pragma: no cover
    _hookimpl = None


def hookimpl(f: _F) -> _F:
    return f if _hookimpl is None else _hookimpl(f)  # type: ignore[no-any-return, unused-ignore]


def _int(v: Any) -> int:
    try:
        return max(0, int(v or 0))
    except (TypeError, ValueError):
        return 0


def llm_cost(model: Optional[str], input_tokens: Any, output_tokens: Any, cached_input_tokens: Any = 0) -> Optional[float]:
    p = lookup(model) if model else None
    if p is None:
        return None
    inp, out, cached = _int(input_tokens), _int(output_tokens), _int(cached_input_tokens)
    cached = min(cached, inp)
    b = p.cost_usage(Usage(input=inp - cached, cache_read=cached, output=out))
    return None if b is None else b.total


def _rate(model: Optional[str], attr: str) -> Any:
    p = lookup(model) if model else None
    return None if p is None else getattr(p, attr)


@hookimpl
def prepare_connection(conn: Any) -> None:
    conn.create_function("llm_cost", 3, llm_cost, deterministic=True)
    conn.create_function("llm_cost", 4, llm_cost, deterministic=True)
    conn.create_function("llm_price_input", 1, lambda m: _rate(m, "input"), deterministic=True)
    conn.create_function("llm_price_output", 1, lambda m: _rate(m, "output"), deterministic=True)
    conn.create_function("llm_price_checked", 1, lambda m: _rate(m, "checked") or None, deterministic=True)
