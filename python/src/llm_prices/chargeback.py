"""Allocate token costs locally. Run python -m llm_prices.chargeback --help."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from decimal import Context, Decimal, localcontext
from typing import TextIO

from . import PRICES_VERSION, Usage, all_prices

_REQUIRED = {"account", "provider", "model", "input", "output"}
_OPTIONAL = {"cache_read", "cache_write_5m", "cache_write_1h",
             "cache_write_30m", "cache_write_12h", "batch"}


def _report(source: TextIO, out: TextIO, discount_bps: int) -> None:
    if not 0 <= discount_bps <= 10000:
        raise ValueError("discount must be from 0 to 10000 basis points")
    reader = csv.reader(source, strict=True)
    fields = next(reader, [])
    if fields:
        fields[0] = fields[0].lstrip("\ufeff")
    if not (_REQUIRED <= set(fields) <= _REQUIRED | _OPTIONAL and len(fields) == len(set(fields))):
        raise ValueError("expected unique CSV columns account,provider,model,input,output "
                         "and optional cache or batch columns")
    catalog = {(p.provider, p.model): p for p in all_prices()}
    if len(catalog) != len(all_prices()):
        raise ValueError("ambiguous price table")
    totals: dict[tuple[str, str, str, str], tuple[int, Decimal]] = {}
    with localcontext(Context(prec=60)):
        for row in reader:
            record = dict(zip(fields, row))
            if len(row) != len(fields) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", record["account"]):
                raise ValueError(f"line {reader.line_num}: invalid account or column count")
            price = catalog.get((record["provider"], record["model"]))
            if price is None:
                raise ValueError(f"line {reader.line_num}: unknown provider/model pair")
            if record.get("batch", "0") not in ("0", "1"):
                raise ValueError(f"line {reader.line_num}: batch must be 0 or 1")

            def count(field: str) -> int:
                value = record.get(field, "0")
                if not re.fullmatch("[0-9]{1,10}", value) or int(value) > 1_000_000_000:
                    raise ValueError(f"line {reader.line_num}: invalid {field} count")
                return int(value)

            usage = Usage(
                input=count("input"), output=count("output"), cache_read=count("cache_read"),
                cache_write_5m=count("cache_write_5m"), cache_write_1h=count("cache_write_1h"),
                cache_write_30m=count("cache_write_30m"), cache_write_12h=count("cache_write_12h"),
                batch=record.get("batch") == "1",
            )
            # Apply context thresholds to each request before combining costs.
            cost = price.cost_usage_decimal(usage)
            if cost is None:
                raise ValueError(f"line {reader.line_num}: missing rate for this usage")
            key = record["account"], price.provider, price.model, price.checked
            requests, total = totals.get(key, (0, Decimal(0)))
            totals[key] = requests + 1, total + cost.total
        if not totals:
            raise ValueError("no usage rows")
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["account", "provider", "model", "price_checked", "requests",
                         "list_usd", "discount_bps", "estimated_usd", "prices_version"])
        for key, (requests, total) in sorted(totals.items()):
            estimate = total * (10000 - discount_bps) / 10000
            writer.writerow([*key, requests, format(total, "f"), discount_bps,
                             format(estimate, "f"), PRICES_VERSION])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read one request per CSV row from stdin. Write per-customer cost estimates to stdout.",
        epilog="Required: account,provider,model,input,output. Input is uncached. "
               "Optional: cache_read, cache_write_5m, cache_write_1h, cache_write_30m, "
               "cache_write_12h, batch (0 or 1). Use canonical catalog IDs.",
    )
    parser.add_argument("--discount-bps", type=int, default=0, help="100 basis points = 1 percent")
    args = parser.parse_args()
    try:
        _report(sys.stdin, sys.stdout, args.discount_bps)
    except (ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
