"""A ``pricing_json`` source for OpenLIT (``openlit.init(pricing_json=...)``).

::

    import openlit
    from llm_prices.integrations.openlit import pricing_json

    openlit.init(pricing_json=pricing_json())     # pricing_json(key="lpp_live_...") for live prices

Free: the public llm-prices table in OpenLIT's format. With an llm-prices Pro key: the live
table, refreshed every hour.
"""

from __future__ import annotations

import urllib.parse
from typing import Optional

from ._source import _key

BASE = "https://prices.tensorust.com"


def pricing_json(key: Optional[str] = None) -> str:
    """The URL to pass as OpenLIT's ``pricing_json`` (prices per 1K tokens)."""
    k = _key(key)
    if k is None:
        return f"{BASE}/export/openlit.json"
    return f"{BASE}/v1/export/openlit.json?key={urllib.parse.quote(k)}"
