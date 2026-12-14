import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import llm_prices
from llm_prices.integrations import PriceSource
from llm_prices.integrations.langfuse import match_pattern, sync_models
from llm_prices.integrations.openlit import pricing_json


def test_price_source_bundled_matches_cost_usage():
    p = llm_prices.lookup("gpt-4o-mini")
    want = p.cost_usage(llm_prices.Usage(input=900, cache_read=100, output=50)).total
    assert PriceSource(key="").cost("gpt-4o-mini", input_tokens=1000, output_tokens=50, cached_tokens=100) == pytest.approx(float(want))
    assert PriceSource(key="").cost("no-such-model", 1, 1) is None


def test_openlit_urls():
    assert pricing_json(key="").endswith("/export/openlit.json")
    assert "key=lpp_live_x" in pricing_json(key="lpp_live_x")


def test_match_pattern():
    import re

    pat = re.compile(match_pattern("openai", "gpt-4o", ["gpt-4o-2024-08-06"]))
    assert pat.match("openai/gpt-4o") and pat.match("GPT-4O-2024-08-06") and not pat.match("gpt-4o-mini")


class Langfuse(BaseHTTPRequestHandler):
    created = []
    existing = []

    def log_message(self, *a):
        pass

    def _send(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send({"data": Langfuse.existing, "meta": {"totalPages": 1}})

    def do_POST(self):
        n = int(self.headers["Content-Length"])
        Langfuse.created.append(json.loads(self.rfile.read(n)))
        self._send({})


def test_langfuse_sync_creates_only_missing_or_changed():
    p = llm_prices.lookup_provider("anthropic", "claude-sonnet-4-6")
    Langfuse.existing = [{"modelName": "llm-prices/anthropic/claude-sonnet-4-6", "inputPrice": p.input / 1e6, "outputPrice": p.output / 1e6, "startDate": "2026-01-01"}]
    Langfuse.created = []
    srv = HTTPServer(("127.0.0.1", 0), Langfuse)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        counts = sync_models(host=f"http://127.0.0.1:{srv.server_port}", public_key="pk", secret_key="sk", key="", providers=["anthropic"])
    finally:
        srv.shutdown()
    assert counts["unchanged"] == 1
    assert counts["created"] == len(Langfuse.created) > 0
    assert all(c["modelName"].startswith("llm-prices/anthropic/") for c in Langfuse.created)
    assert not any(c["modelName"] == "llm-prices/anthropic/claude-sonnet-4-6" for c in Langfuse.created)


def test_langchain_handler():
    pytest.importorskip("langchain_core")
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, LLMResult

    from llm_prices.integrations.langchain import LLMPricesCallbackHandler

    h = LLMPricesCallbackHandler(key="")
    msg = AIMessage(content="hi", usage_metadata={"input_tokens": 1000, "output_tokens": 100, "total_tokens": 1100}, response_metadata={"model_name": "gpt-4o-mini"})
    h.on_llm_end(LLMResult(generations=[[ChatGeneration(message=msg)]]))
    assert h.total_cost == pytest.approx(PriceSource(key="").cost("gpt-4o-mini", 1000, 100))
    assert h.by_model["gpt-4o-mini"]["calls"] == 1


def test_llamaindex_handler():
    pytest.importorskip("llama_index.core")
    from llama_index.core.callbacks.schema import CBEventType, EventPayload

    from llm_prices.integrations.llamaindex import LLMPricesHandler

    class Resp:
        raw = {"model": "gpt-4o-mini", "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}

    h = LLMPricesHandler(key="")
    h.on_event_end(CBEventType.LLM, payload={EventPayload.RESPONSE: Resp()})
    assert h.total_cost == pytest.approx(PriceSource(key="").cost("gpt-4o-mini", 1000, 100))
