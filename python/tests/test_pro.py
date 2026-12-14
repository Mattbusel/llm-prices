import datetime as dt
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import llm_prices
from llm_prices.pro import PaymentRequired, Pro, Unauthorized, staleness_note


def test_staleness_note():
    gen = dt.date.fromisoformat(llm_prices.GENERATED)
    assert staleness_note(30, today=gen + dt.timedelta(days=10)) is None
    note = staleness_note(30, today=gen + dt.timedelta(days=45))
    assert "45 days old" in note and "prices.tensorust.com" in note


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        code, body = (200, {"cursor": 0, "next_cursor": 1, "head": 1, "has_more": False, "events": [{"seq": 1}]})
        if auth == "Bearer lapsed":
            code, body = 402, {"error": "subscription is canceled"}
        elif auth != "Bearer good":
            code, body = 401, {"error": "unknown API key"}
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


def test_pro_client_statuses():
    srv = HTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert Pro("good", base).all_changes() == [{"seq": 1}]
        with pytest.raises(Unauthorized):
            Pro("bad", base).changes()
        with pytest.raises(PaymentRequired):
            Pro("lapsed", base).changes()
    finally:
        srv.shutdown()
