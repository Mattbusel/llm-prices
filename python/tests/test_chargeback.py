import csv
from decimal import Decimal, localcontext
from io import StringIO

import pytest

from llm_prices import PRICES_VERSION, Usage, lookup
from llm_prices.chargeback import _report
from llm_prices.pro import _live_catalog

HEADER = "account,provider,model,input,output,cache_read\n"
ROW = "tenant-1,openai,gpt-4o-mini,1000,200,0\n"


def report(data, discount=0):
    out = StringIO()
    _report(StringIO(data), out, discount)
    return list(csv.DictReader(StringIO(out.getvalue())))


def test_cached_tokens_discount_and_tenants():
    source = "\ufeff" + HEADER + ROW.replace("tenant-1", "two") + ROW
    source += "tenant-1,openai,gpt-4o-mini,500,200,500\n"
    with localcontext() as ctx:
        ctx.prec = 2
        a, b = report(source, 1250)
    assert a["account"] == "tenant-1" and a["requests"] == "2"
    price = lookup("gpt-4o-mini")
    usd = price.cost_usage_decimal(Usage(input=1000, output=200)).total
    cached = price.cost_usage_decimal(Usage(input=500, output=200, cache_read=500)).total
    assert Decimal(a["list_usd"]) == usd + cached
    assert Decimal(a["estimated_usd"]) == (usd + cached) * Decimal("0.875")
    assert b["account"] == "two" and Decimal(b["list_usd"]) == usd
    assert a["prices_version"] == PRICES_VERSION
    assert a["price_checked"] == price.checked


def test_price_before_aggregation():
    row = "org,google,gemini-2.5-pro,150000,50,0\n"
    price = lookup("gemini-2.5-pro")
    result, = report(HEADER + row * 2, 10000)
    expected = price.cost_usage_decimal(Usage(input=150000, output=50)).total * 2
    assert expected != price.cost_usage_decimal(Usage(input=300000, output=100)).total
    assert Decimal(result["list_usd"]) == expected
    assert Decimal(result["estimated_usd"]) == 0


def test_batch():
    source = HEADER.rstrip() + ",batch\n" + ROW.rstrip() + ",1\n"
    expected = lookup("gpt-4o-mini").cost_usage_decimal(Usage(input=1000, output=200, batch=True))
    assert Decimal(report(source)[0]["list_usd"]) == expected.total


@pytest.mark.parametrize("bad", [
    ROW.replace("openai", "wrong"), ROW.replace("gpt-4o-mini", "unknown"),
    ROW.replace("tenant-1", "=SUM(A1)"), ROW.replace("1000", "1e3"),
    ROW.replace("1000", "-1"), ROW.replace("1000", "1000000001"),
    ROW.replace("1000", ""), ROW.rstrip() + ",0\n", "a,b,c\n",
])
def test_invalid_row_never_outputs_partial_bill(bad):
    out = StringIO()
    with pytest.raises(ValueError, match="line 3"):
        _report(StringIO(HEADER + ROW + bad), out, 0)
    assert out.getvalue() == ""


@pytest.mark.parametrize("source", ["", HEADER, HEADER.replace("input", "output") + ROW,
                                    HEADER.replace("cache_read", "cache") + ROW])
def test_invalid_schema_or_empty(source):
    with pytest.raises(ValueError):
        report(source)


def test_live_catalog_prices_new_model_without_sending_usage():
    catalog, version = _live_catalog({
        "prices_as_of": "2026-12-19T12:00:00Z", "unit": "USD per 1M tokens",
        "models": [{"provider": "openai", "model": "new-model", "input": 2, "output": 8,
                    "cache_read": 0.5, "checked": "2026-12-19"}],
    })
    out = StringIO()
    _report(StringIO(HEADER + "tenant-1,openai,new-model,500000,125000,0\n"), out, 0,
            catalog=catalog, version=version)
    row, = list(csv.DictReader(StringIO(out.getvalue())))
    assert Decimal(row["list_usd"]) == Decimal(2)
    assert row["prices_version"].startswith("live:")
    with pytest.raises(ValueError, match="price-freshness"):
        _report(StringIO(HEADER + "tenant-1,openai,new-model,500000,125000,0\n"), StringIO(), 0)


@pytest.mark.parametrize("discount", [-1, 10001])
def test_out_of_bounds(discount):
    with pytest.raises(ValueError):
        report(HEADER + ROW, discount)
