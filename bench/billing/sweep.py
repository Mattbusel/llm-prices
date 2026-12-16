"""Live sweep: build scenarios for every priced OpenRouter model from OpenRouter's own price list
(https://openrouter.ai/api/v1/models, what OpenRouter bills by) and price them with every library.

    python sweep.py                       # fetch the live list, write sweep-openrouter.json
    python sweep.py --models models.json  # use a saved copy of the list

Scenarios per model (only those the model's price list supports):
  plain         10,000 input, 2,000 output
  cache read    10,000 input, 40,000 cache read, 2,000 output           (input_cache_read)
  cache write   1,000 input, 20,000 written, 1,000 output                (input_cache_write; only
                where the upstream's cache lifetime is documented: anthropic/* 5m and 1h,
                openai/* 30m)
  long prompt   min_prompt_tokens + 8,000 input, 2,000 output             (pricing.overrides)
  peak / off-peak   10,000 input, 2,000 output on a weekday at 02:30 UTC and on a Saturday
                (pricing.overrides with utc_days)
Expected bills use OpenRouter's decimal prices exactly. Same pass rule as run.py (0.5%).
"""
import argparse, collections, json, os, re, sys, time, urllib.request
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402  (adapters and refresh)

M = Decimal(1_000_000)
PEAK = "2026-12-16T02:30:00Z"      # Wednesday, inside a weekday peak window
OFFPEAK = "2026-12-19T12:00:00Z"   # Saturday


def per_m(v):
    if v is None:
        return None
    d = Decimal(str(v))
    return d * M if d > 0 else None


def scenarios_for(m):
    p = m.get("pricing") or {}
    mid = m["id"]
    if ":" in mid or "text" not in ((m.get("architecture") or {}).get("output_modalities") or ["text"]):
        return []
    inp, out = per_m(p.get("prompt")), per_m(p.get("completion"))
    if inp is None or out is None:
        return []
    read, write, write1h = per_m(p.get("input_cache_read")), per_m(p.get("input_cache_write")), per_m(p.get("input_cache_write_1h"))
    ov = p.get("overrides") or []
    timed = [o for o in ov if "utc_days" in o]
    sized = [o for o in ov if isinstance(o.get("min_prompt_tokens"), int) and o["min_prompt_tokens"] > 0]
    base = dict(provider="openrouter", model=mid)
    out_list = []

    def add(shape, usage, rates, context=None):
        s = dict(base, id=f"{mid}|{shape}", shape=shape, usage=usage, rates={k: float(v) for k, v in rates.items()})
        if context:
            s["context"] = context
        s["_expected"] = sum(Decimal(n) * rates[k] for k, n in usage.items()) / M
        out_list.append(s)

    if timed:
        peak = max(timed, key=lambda o: Decimal(o.get("prompt", p["prompt"])))
        off = min(timed, key=lambda o: Decimal(o.get("prompt", p["prompt"])))
        add("peak hour", {"input": 10000, "output": 2000},
            {"input": per_m(peak.get("prompt", p["prompt"])), "output": per_m(peak.get("completion", p["completion"]))}, {"when": PEAK})
        add("off-peak", {"input": 10000, "output": 2000},
            {"input": per_m(off.get("prompt", p["prompt"])), "output": per_m(off.get("completion", p["completion"]))},
            {"tier": "offpeak", "when": OFFPEAK})
        return out_list  # base price is one of the windows; the two above are the bill
    add("plain", {"input": 10000, "output": 2000}, {"input": inp, "output": out})
    if read:
        add("cache read", {"input": 10000, "cache_read": 40000, "output": 2000}, {"input": inp, "cache_read": read, "output": out})
    vendor = mid.lstrip("~").split("/")[0]
    if write and vendor in ("anthropic", "openai"):
        key = "cache_write_5m" if vendor == "anthropic" else "cache_write_30m"
        add("cache write", {"input": 1000, key: 20000, "output": 1000}, {"input": inp, key: write, "output": out})
    if write1h and vendor == "anthropic":
        add("cache write 1h", {"input": 1000, "cache_write_1h": 20000, "output": 1000},
            {"input": inp, "cache_write_1h": write1h, "output": out})
    if len(sized) == 1:
        o = sized[0]
        n = o["min_prompt_tokens"] + 8000
        add("long prompt", {"input": n, "output": 2000},
            {"input": per_m(o.get("prompt", p["prompt"])), "output": per_m(o.get("completion", p["completion"]))})
    return out_list


BEDROCK_OFFER = "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.json"
_METER = re.compile(r"^USE1-(?P<id>.+?)(?:-mantle)?-(?P<kind>input|output|cache-read|cache-write)-tokens?(?:-(?P<rest>.+))?$")


def bedrock_scenarios(offer, table_rows):
    """Scenarios for Bedrock rows from AWS's own offer file (us-east-1, in-Region on-demand meters).
    A row is matched to its meters by the AWS price-list model name the row names (identity only);
    every price is read from the offer file's OnDemand terms."""
    terms = offer["terms"]["OnDemand"]
    by_model = collections.defaultdict(dict)
    for sku, prod in offer["products"].items():
        a = prod["attributes"]
        m = _METER.match(a.get("usagetype", ""))
        if not m:
            continue
        rest = m["rest"] or "standard"
        ttl = None
        t = re.match(r"^(\d+[mh])-(.+)$", rest)
        if t:
            ttl, rest = t.group(1), t.group(2)
        if rest not in ("standard", "batch", "flex", "priority"):
            continue  # global / cross-Region profiles, custom models, latency-optimized: not scored
        price = None
        for o in terms.get(sku, {}).values():
            for d in o["priceDimensions"].values():
                if d.get("unit") == "1K tokens":
                    price = Decimal(d["pricePerUnit"]["USD"]) * 1000
        if price is None or price <= 0:
            continue
        kind = m["kind"] + (f"-{ttl}" if ttl else "")
        by_model[(a.get("provider") or "", a.get("model") or "")][(kind, rest)] = price
    out = []
    for row in table_rows:
        nm = re.search(r'price list name "([^"|]*)\|([^"]+)"', row.get("note") or "")
        if not nm:
            continue
        prov, model = nm.group(1), nm.group(2)
        meters = by_model.get((prov, model)) or next((v for (pv, mv), v in by_model.items() if mv == model and (not prov or pv == prov)), None)
        if not meters:
            continue
        base = dict(provider="bedrock", model=row["model"])

        def add(shape, usage, rates, context=None):
            sc = dict(base, id=f"{row['model']}|{shape}", shape=shape, usage=usage, rates={k: float(v) for k, v in rates.items()})
            if context:
                sc["context"] = context
            sc["_expected"] = sum(Decimal(n) * rates[k] for k, n in usage.items()) / M
            out.append(sc)

        g = lambda k, tier="standard": meters.get((k, tier))
        if not (g("input") and g("output")):
            continue
        add("plain", {"input": 10000, "output": 2000}, {"input": g("input"), "output": g("output")})
        if g("cache-read"):
            add("cache read", {"input": 10000, "cache_read": 40000, "output": 2000},
                {"input": g("input"), "cache_read": g("cache-read"), "output": g("output")})
        if g("cache-write-30m"):
            add("cache write 30m", {"input": 1000, "cache_write_30m": 20000, "output": 1000},
                {"input": g("input"), "cache_write_30m": g("cache-write-30m"), "output": g("output")})
        if g("input", "batch") and g("output", "batch"):
            add("batch", {"input": 10000, "output": 2000}, {"input": g("input", "batch"), "output": g("output", "batch")}, {"batch": True})
        for tier in ("flex", "priority"):
            if g("input", tier) and g("output", tier):
                add(tier, {"input": 10000, "output": 2000}, {"input": g("input", tier), "output": g("output", tier)}, {"tier": tier})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["openrouter", "bedrock"], default="openrouter")
    ap.add_argument("--models", help="saved price list (OpenRouter /api/v1/models or the AWS offer file; default: fetch live)")
    ap.add_argument("--out")
    ap.add_argument("--libs", default=",".join(run.LIBS))
    ap.add_argument("--no-refresh", action="store_true")
    ap.add_argument("--yours", help="your cost code as a 5th column: file.py:function or cmd:<command> (see run.add_yours)")
    a = ap.parse_args()
    a.out = a.out or os.path.join(HERE, f"sweep-{a.source}.json")
    url = "https://openrouter.ai/api/v1/models" if a.source == "openrouter" else BEDROCK_OFFER
    if a.models:
        doc = json.load(open(a.models, encoding="utf-8"))
        fetched = "file"
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "llm-billing-conformance"})
        doc = json.loads(urllib.request.urlopen(req, timeout=120).read().decode("utf-8"))
        fetched = time.strftime("%Y-%m-%dT%H:%M:%S")
    if a.source == "openrouter":
        scen = [s for m in doc["data"] for s in scenarios_for(m)]
    else:
        import llm_prices
        rows = [{"model": p.model, "note": p.note} for p in llm_prices.all_prices() if p.provider == "bedrock"]
        scen = bedrock_scenarios(doc, rows)
    if a.yours:
        run.add_yours(a.yours, scen)
    libs = [l for l in a.libs.split(",") if l in run.LIBS] + (["yours"] if a.yours else [])
    notes = {} if a.no_refresh else run.refresh(libs)
    summ = {l: collections.Counter() for l in libs}
    by_shape = {l: collections.defaultdict(collections.Counter) for l in libs}
    rows = []
    for s in scen:
        exp = float(s.pop("_expected"))
        row = {"id": s["id"], "shape": s["shape"], "expected_usd": exp, "libs": {}}
        for lib in libs:
            try:
                got = run.LIBS[lib](s)
                err = (got - exp) / exp
                st = "pass" if abs(err) <= run.TOL else "wrong"
                row["libs"][lib] = {"status": st, "usd": round(got, 10), "error_pct": round(err * 100, 2)}
            except run.Unsupported as e:
                st = "unsupported"
                row["libs"][lib] = {"status": st, "why": str(e)[:100]}
            except Exception as e:
                st = "unsupported"
                row["libs"][lib] = {"status": st, "why": f"error: {type(e).__name__}: {str(e)[:100]}"}
            summ[lib][st] += 1
            by_shape[lib][s["shape"]][st] += 1
        rows.append(row)
    n = len(scen)
    out = {"source": url, "fetched": fetched, "scenarios": n,
           "models": len({r["id"].split("|")[0] for r in rows}), "tolerance": run.TOL, "refresh": notes,
           "versions": {l: run.version(l) for l in libs},
           "summary": {l: dict(summ[l]) for l in libs},
           "by_shape": {l: {k: dict(v) for k, v in by_shape[l].items()} for l in libs}, "results": rows}
    json.dump(out, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
    print(f"{n} scenarios over {out['models']} {a.source} models (fetched {fetched})")
    print(f"{'library':14} {'version':10} {'pass':>6} {'wrong':>6} {'unsup':>6}  correct")
    for l in libs:
        c = summ[l]
        print(f"{l:14} {str(run.version(l)):10} {c['pass']:>6} {c['wrong']:>6} {c['unsupported']:>6}  {c['pass']/n:6.1%}")
    shapes = sorted({s["shape"] for s in scen})
    print()
    print(f"{'shape':16}" + "".join(f"{l:>16}" for l in libs))
    for sh in shapes:
        tot = sum(by_shape[libs[0]][sh].values())
        print(f"{sh:16}" + "".join(f"{by_shape[l][sh]['pass']:>10}/{tot:<5}" for l in libs))


if __name__ == "__main__":
    main()
