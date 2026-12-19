"""Client for llm-prices Pro, the hosted live version of this table (standard library only).

The bundled table is a snapshot from :data:`llm_prices.GENERATED`. llm-prices Pro
(https://prices.tensorust.com/?channel=pypi) is the table re-read from the providers every
hour, every field-level price change since tracking began behind a cursor, per-model price
history, alerts pushed to your webhook, and a cost optimizer that turns an OpenAI or Anthropic
usage export into your exact monthly bill and the cheapest model mix that meets your
constraints.

>>> from llm_prices.pro import Pro
>>> pro = Pro("lpp_live_...")                   # or Pro.from_env() with LLM_PRICES_KEY
>>> page = pro.changes(cursor=0)                # doctest: +SKIP
>>> plan = pro.optimize_csv(open("usage.csv").read())  # doctest: +SKIP
>>> plan["saved_monthly_usd"]                   # doctest: +SKIP

Without a valid key every call raises :class:`Unauthorized` (HTTP 401); with a key whose
subscription is not active, :class:`PaymentRequired` (HTTP 402).
"""

from __future__ import annotations

import datetime as _dt
import hashlib as _hashlib
import json as _json
import math as _math
import os as _os
import urllib.error as _ue
import urllib.parse as _up
import urllib.request as _ur
from typing import Any, Dict, List, Optional, Tuple

from ._core import GENERATED, LongContext, Price

DEFAULT_BASE_URL = "https://prices.tensorust.com"
PRICING_URL = "https://prices.tensorust.com/?channel=pypi#pricing"
LIVE_CHECKOUT = "https://prices.tensorust.com/checkout?plan=pro&channel=pypi-chargeback&context=price-freshness"

__all__ = ["Pro", "ProError", "Unauthorized", "PaymentRequired", "staleness_note", "table_age_days", "PRICING_URL"]


class ProError(Exception):
    """An llm-prices Pro API error. ``status`` is the HTTP status (0 for transport errors)."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"llm-prices Pro: HTTP {status}: {message}" if status else f"llm-prices Pro: {message}")
        self.status = status
        self.message = message


class Unauthorized(ProError):
    """HTTP 401: no key, or a key the service does not know."""


class PaymentRequired(ProError):
    """HTTP 402: the key's subscription is not active."""


def table_age_days(today: Optional[_dt.date] = None) -> int:
    """Whole days since the bundled table was generated."""
    today = today or _dt.datetime.now(_dt.timezone.utc).date()
    return (today - _dt.date.fromisoformat(GENERATED)).days


def staleness_note(max_age_days: int, today: Optional[_dt.date] = None) -> Optional[str]:
    """One line pointing to the live feed once the bundled table is older than ``max_age_days``.

    >>> staleness_note(36_500) is None
    True
    """
    age = table_age_days(today)
    if age <= max_age_days:
        return None
    return (
        f"llm-prices: bundled prices are {age} days old ({GENERATED}); a stale rate can misprice "
        "customer bills and routing. Update the package for a new offline snapshot, or use the "
        f"hourly-refreshed catalog and price-change alerts with Pro ($39/month): {LIVE_CHECKOUT}"
    )


def _q(s: str) -> str:
    return "/".join(_up.quote(p, safe="") for p in s.split("/"))

def _rate(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not _math.isfinite(value) or value < 0:
        raise ValueError("invalid rate in live catalog")
    return float(value)


def _rates(row: Dict[str, Any]) -> Dict[str, Any]:
    writes = row.get("cache_write")
    # A single unspecified cache-write price cannot establish the lifetime-specific rate.
    writes = {name: _rate(rate) for name, rate in writes.items() if rate is not None} if isinstance(writes, dict) else {}
    return {name: _rate(row.get(name)) for name in ("input", "output", "cache_read", "batch_input", "batch_output")} | {"cache_write": writes}


def _live_catalog(snapshot: Dict[str, Any]) -> Tuple[Dict[Tuple[str, str], Price], str]:
    """Turn an authenticated catalog into the existing local Price type without uploading usage."""
    if snapshot.get("unit") != "USD per 1M tokens" or not isinstance(snapshot.get("prices_as_of"), str):
        raise ProError(0, "live catalog has no recognized price unit or snapshot date")
    models = snapshot.get("models")
    if not isinstance(models, list) or not models:
        raise ProError(0, "live catalog has no price rows")
    catalog: Dict[Tuple[str, str], Price] = {}
    try:
        for row in models:
            provider, model = row["provider"], row["model"]
            if not isinstance(provider, str) or not isinstance(model, str) or not provider or not model:
                raise ValueError("missing live model identity")
            if (provider, model) in catalog:
                raise ValueError("ambiguous provider/model in live catalog")
            lc = row.get("long_context")
            if lc is not None:
                threshold = lc["threshold_tokens"]
                if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold <= 0:
                    raise ValueError("invalid long-context threshold")
                lc = LongContext(threshold_tokens=threshold, **_rates(lc))
            catalog[(provider, model)] = Price(
                provider=provider, model=model, checked=row.get("checked") or "",
                status=row.get("status") or "listed", long_context=lc, **_rates(row),
            )
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ProError(0, f"cannot use live catalog: {exc}") from None
    digest = _hashlib.sha256(_json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return catalog, f"live:{snapshot['prices_as_of']}:{digest}"


class Pro:
    """A client for the llm-prices Pro API."""

    def __init__(self, key: str, base_url: str = DEFAULT_BASE_URL, timeout: float = 60.0) -> None:
        self.key = key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> "Pro":
        """A client with the key in ``LLM_PRICES_KEY``."""
        key = _os.environ.get("LLM_PRICES_KEY", "").strip()
        if not key:
            raise Unauthorized(401, "set LLM_PRICES_KEY to refresh rates without rebuilding your application "
                               f"or uploading usage. Get a Pro key ($39/month): {LIVE_CHECKOUT}")
        return cls(key, base_url=_os.environ.get("LLM_PRICES_URL", DEFAULT_BASE_URL))

    def _req(self, method: str, path: str, body: Optional[bytes] = None, ctype: str = "application/json") -> Dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.key}", "User-Agent": "llm-prices-py", "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = ctype
        req = _ur.Request(self.base_url + path, data=body, method=method, headers=headers)
        try:
            with _ur.urlopen(req, timeout=self.timeout) as r:
                out: Dict[str, Any] = _json.loads(r.read().decode("utf-8"))
                return out
        except _ue.HTTPError as e:
            try:
                msg = _json.loads(e.read().decode("utf-8")).get("error", "")
            except Exception:
                msg = ""
            cls = Unauthorized if e.code == 401 else PaymentRequired if e.code == 402 else ProError
            raise cls(e.code, msg) from None
        except _ue.URLError as e:
            raise ProError(0, str(e.reason)) from None

    def me(self) -> Dict[str, Any]:
        """Plan, subscription status and limits."""
        return self._req("GET", "/v1/me")

    def prices(self, provider: Optional[str] = None) -> Dict[str, Any]:
        """The live table (refreshed hourly), optionally for one provider."""
        return self._req("GET", "/v1/prices" + (f"?provider={_up.quote(provider)}" if provider else ""))

    def live_catalog(self) -> Tuple[Dict[Tuple[str, str], Price], str]:
        """Fetch rates once and use the normal local Price methods. The second value identifies the exact snapshot."""
        return _live_catalog(self.prices())

    def price(self, provider: str, model: str) -> Dict[str, Any]:
        """One model's live row and capability data."""
        return self._req("GET", f"/v1/prices/{_q(provider)}/{_q(model)}")

    def history(self, provider: str, model: str) -> Dict[str, Any]:
        """Every price the model has had since tracking began."""
        return self._req("GET", f"/v1/history/{_q(provider)}/{_q(model)}")

    def changes(self, cursor: int = 0, limit: int = 200) -> Dict[str, Any]:
        """Field-level changes after ``cursor``; keep ``next_cursor`` for the next call."""
        return self._req("GET", f"/v1/changes?cursor={int(cursor)}&limit={int(limit)}")

    def all_changes(self, cursor: int = 0) -> List[Dict[str, Any]]:
        """Every change after ``cursor``, following pages to the head of the log."""
        out: List[Dict[str, Any]] = []
        while True:
            page = self.changes(cursor, 1000)
            out.extend(list(page["events"]))
            nxt = int(page["next_cursor"])
            if not page.get("has_more") or nxt <= cursor:
                return out
            cursor = nxt

    def price_impact(self, usage: Any, since: str) -> Dict[str, Any]:
        """Compare CSV text or JSON usage at midnight UTC (YYYY-MM-DD) and current rates."""
        path = "/v1/impact?" + _up.urlencode({"since": since})
        if isinstance(usage, str):
            return self._req("POST", path, usage.encode(), "text/csv")
        return self._req("POST", path, _json.dumps(usage).encode())

    def bill(self, usage: Any) -> Dict[str, Any]:
        """Exact bill for usage rows, an OpenAI usage export or an Anthropic usage report."""
        return self._req("POST", "/v1/bill", _json.dumps(usage).encode())

    def bill_csv(self, csv: str) -> Dict[str, Any]:
        """Exact bill for a usage CSV."""
        return self._req("POST", "/v1/bill", csv.encode(), "text/csv")

    def optimize(self, usage: Any, constraints: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Cheapest model mix that meets ``constraints``, with monthly and yearly savings."""
        body = {"usage": usage, "constraints": constraints or {}} if isinstance(usage, list) else dict(usage, constraints=constraints or {})
        return self._req("POST", "/v1/optimize", _json.dumps(body).encode())

    def optimize_csv(self, csv: str) -> Dict[str, Any]:
        """Cheapest routes for the models in a usage CSV (same models, other providers)."""
        return self._req("POST", "/v1/optimize", csv.encode(), "text/csv")

    def alerts(self) -> Dict[str, Any]:
        """Alert rules on this key."""
        return self._req("GET", "/v1/alerts")

    def create_alert(self, rule: Dict[str, Any]) -> Dict[str, Any]:
        """Create an alert rule; a webhook rule's signing secret is returned once."""
        return self._req("POST", "/v1/alerts", _json.dumps(rule).encode())

    def delete_alert(self, rule_id: str) -> Dict[str, Any]:
        """Delete an alert rule."""
        return self._req("DELETE", f"/v1/alerts/{_q(rule_id)}")

    def alert_events(self, cursor: int = 0) -> Dict[str, Any]:
        """Changes after ``cursor`` that match this key's alert rules."""
        return self._req("GET", f"/v1/alerts/events?cursor={int(cursor)}")

    def billing_portal(self) -> str:
        """A Stripe billing portal link for this key's subscription."""
        return str(self._req("POST", "/v1/billing", b"{}")["url"])
