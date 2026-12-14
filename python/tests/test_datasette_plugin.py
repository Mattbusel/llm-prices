import sqlite3

from llm_prices import lookup
from llm_prices.datasette_plugin import prepare_connection


def conn():
    c = sqlite3.connect(":memory:")
    prepare_connection(c)
    return c


def test_cost_matches_the_table():
    p = lookup("claude-sonnet-4-6")
    got = conn().execute("select llm_cost('claude-sonnet-4-6', 1000000, 1000000)").fetchone()[0]
    assert abs(got - (p.input + p.output)) < 1e-9


def test_cached_input_bills_at_the_cache_read_price():
    p = lookup("claude-sonnet-4-6")
    got = conn().execute("select llm_cost('claude-sonnet-4-6', 1000000, 0, 400000)").fetchone()[0]
    assert abs(got - (0.6 * p.input + 0.4 * p.cache_read)) < 1e-9


def test_unknown_model_and_nulls_give_null():
    c = conn()
    assert c.execute("select llm_cost('no-such-model', 1, 1)").fetchone()[0] is None
    assert c.execute("select llm_cost(null, 1, 1)").fetchone()[0] is None
    assert c.execute("select llm_cost('gpt-4o', null, null)").fetchone()[0] == 0


def test_rates_over_a_logs_table():
    c = conn()
    c.execute("create table responses (model text, input_tokens int, output_tokens int)")
    c.executemany("insert into responses values (?, ?, ?)", [("gpt-4o", 1000, 500), ("gpt-4o-2024-08-06", 1000, 500)])
    rows = c.execute("select llm_price_input(model), llm_price_output(model), llm_price_checked(model), "
                     "llm_cost(model, input_tokens, output_tokens) from responses").fetchall()
    assert rows[0] == rows[1] and rows[0][0] == lookup("gpt-4o").input and len(rows[0][2]) == 10
