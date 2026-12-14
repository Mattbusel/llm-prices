"""Sync llm-prices into Langfuse model definitions, so Langfuse computes generation costs from
them.

::

    from llm_prices.integrations.langfuse import sync_models
    sync_models(providers=["anthropic", "openai", "google"])   # LANGFUSE_HOST/PUBLIC_KEY/SECRET_KEY

or ``python -m llm_prices.integrations.langfuse --providers anthropic,openai``.

It creates a custom model definition (``modelName`` ``llm-prices/<provider>/<model>``) for
every model whose price is not already defined there with the same prices. Langfuse cannot
edit a definition, so a price change becomes a new definition with a newer ``startDate``,
which Langfuse prefers. With an llm-prices Pro key (``LLM_PRICES_KEY``) the prices come from
the live table, so running this on a schedule (for example a CI job) keeps Langfuse current
the day a provider changes a price.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import urllib.request
from typing import Any, Dict, Iterable, List, Optional

from .._core import all_prices
from ._source import _key


def _rows(key: Optional[str]) -> List[Dict[str, Any]]:
    k = _key(key)
    if k is not None:
        from ..pro import Pro

        return list(Pro(k).prices()["models"])
    return [
        {"provider": p.provider, "model": p.model, "aliases": list(p.aliases), "input": p.input, "output": p.output, "status": p.status}
        for p in all_prices()
    ]


def _api(host: str, auth: str, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Any:
    req = urllib.request.Request(
        host.rstrip("/") + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={"Authorization": auth, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or "null")


def match_pattern(provider: str, model: str, aliases: Iterable[str] = ()) -> str:
    """Case-insensitive regex for the model ids Langfuse sees, with or without a provider prefix."""
    ids = "|".join(re.escape(i) for i in [model, *aliases])
    return f"(?i)^({re.escape(provider)}/)?({ids})$"


def sync_models(
    host: Optional[str] = None,
    public_key: Optional[str] = None,
    secret_key: Optional[str] = None,
    key: Optional[str] = None,
    providers: Optional[Iterable[str]] = None,
    dry_run: bool = False,
) -> Dict[str, int]:
    """Create Langfuse model definitions for prices Langfuse does not have yet.

    Returns counts: ``created``, ``unchanged``, ``skipped`` (no per-token price or not listed).
    """
    host = host or os.environ.get("LANGFUSE_HOST") or os.environ.get("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com"
    pk = public_key or os.environ["LANGFUSE_PUBLIC_KEY"]
    sk = secret_key or os.environ["LANGFUSE_SECRET_KEY"]
    auth = "Basic " + base64.b64encode(f"{pk}:{sk}".encode()).decode()
    wanted = set(providers) if providers else {"anthropic", "openai", "google", "deepseek", "mistral", "xai", "cohere", "groq", "together", "fireworks", "perplexity", "bedrock"}
    existing: Dict[str, List[Dict[str, Any]]] = {}
    page = 1
    while True:
        res = _api(host, auth, "GET", f"/api/public/models?page={page}&limit=100")
        for m in res.get("data", []):
            existing.setdefault(m.get("modelName", ""), []).append(m)
        if page >= int(res.get("meta", {}).get("totalPages", 1)):
            break
        page += 1
    counts = {"created": 0, "unchanged": 0, "skipped": 0}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for r in _rows(key):
        if r["provider"] not in wanted or r.get("input") is None or r.get("output") is None or (r.get("status") or "listed") != "listed":
            counts["skipped"] += 1
            continue
        name = f"llm-prices/{r['provider']}/{r['model']}"
        inp, out = float(r["input"]) / 1e6, float(r["output"]) / 1e6
        prior = existing.get(name, [])
        latest = max(prior, key=lambda m: m.get("startDate") or "", default=None)
        if latest is not None and abs(float(latest.get("inputPrice") or -1) - inp) < 1e-15 and abs(float(latest.get("outputPrice") or -1) - out) < 1e-15:
            counts["unchanged"] += 1
            continue
        body = {"modelName": name, "matchPattern": match_pattern(r["provider"], r["model"], r.get("aliases") or []), "unit": "TOKENS", "inputPrice": inp, "outputPrice": out}
        if latest is not None:
            body["startDate"] = now
        if not dry_run:
            _api(host, auth, "POST", "/api/public/models", body)
        counts["created"] += 1
    return counts


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m llm_prices.integrations.langfuse", description="Sync llm-prices into Langfuse model definitions.")
    ap.add_argument("--providers", help="comma separated provider ids (default: first-party providers)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    print(json.dumps(sync_models(providers=a.providers.split(",") if a.providers else None, dry_run=a.dry_run)))


if __name__ == "__main__":
    main()
