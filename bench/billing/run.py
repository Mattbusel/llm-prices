"""Billing conformance: price every scenario in scenarios.json with each library and compare to the
provider page. Run:  python run.py [--out results.json]
Needs: pip install llm-prices genai-prices litellm tokencost  (whichever are missing are reported as such).
A library "passes" a scenario when its total is within 0.5% of the page total. "unsupported" means the
library has no way to express the request (no field for that cache TTL, tier, batch or region) or
returned no price; "wrong" means it returned a different number.
"""
import argparse, json, os, sys, time, traceback, warnings
from importlib import metadata

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
TOL = 0.005
CACHE_KEYS = ("cache_write_5m", "cache_write_1h", "cache_write_30m", "cache_write_12h")


class Unsupported(Exception):
    pass


def expected(s):
    u, r = s["usage"], s["rates"]
    return sum(u[k] * r[k] for k in u) / 1e6


def prompt_total(u):
    return u.get("input", 0) + u.get("cache_read", 0) + sum(u.get(k, 0) for k in CACHE_KEYS)


# ---------------------------------------------------------------- llm-prices
def run_llm_prices(s):
    import llm_prices as L
    p = L.lookup_provider(s["provider"], s["model"]) if s["provider"] in ("openrouter", "bedrock") else L.lookup(s["model"])
    if p is None:
        raise Unsupported("model not in table")
    u, ctx = s["usage"], s.get("context", {})
    kw = dict(input=u.get("input", 0), output=u.get("output", 0), cache_read=u.get("cache_read", 0),
              batch=bool(ctx.get("batch")))
    for ttl in ("5m", "1h", "30m", "12h"):
        n = u.get("cache_write_" + ttl, 0)
        if n:
            field = "cache_write_" + ttl
            try:
                L.Usage(**{field: 0})
            except TypeError:
                raise Unsupported(f"Usage has no {field}")
            kw[field] = n
    c = p.cost_usage(L.Usage(**kw), tier=ctx.get("tier"), inference_geo=ctx.get("geo"))
    if c is None:
        raise Unsupported("cost_usage returned None")
    return c.total


# ---------------------------------------------------------------- genai-prices
def run_genai(s):
    from genai_prices import Usage, calc_price
    u, ctx = s["usage"], s.get("context", {})
    if ctx.get("geo"):
        raise Unsupported("no data-residency pricing")
    if u.get("cache_write_30m") or u.get("cache_write_12h"):
        raise Unsupported("no 30m/12h cache-write fields")
    pc = {}
    if ctx.get("batch"):
        pc["processing"] = "batch"
    when = None
    if ctx.get("when"):
        from datetime import datetime
        when = datetime.fromisoformat(ctx["when"].replace("Z", "+00:00"))
    if ctx.get("tier") and ctx["tier"] != "offpeak":
        pc["speed" if (s["provider"] == "anthropic" and ctx["tier"] == "fast") else "service_tier"] = ctx["tier"]
    w = (u.get("cache_write_5m", 0) + u.get("cache_write_1h", 0)) or None
    usage = Usage(input_tokens=prompt_total(u), output_tokens=u.get("output", 0),
                  cache_read_tokens=u.get("cache_read", 0) or None, cache_write_tokens=w,
                  cache_write_5m_tokens=u.get("cache_write_5m") or None,
                  cache_write_1h_tokens=u.get("cache_write_1h") or None)
    try:
        r = calc_price(usage, s["model"], provider_id={"bedrock": "aws"}.get(s["provider"], s["provider"]),
                       price_context=pc or None, genai_request_timestamp=when)
    except LookupError as e:
        raise Unsupported(str(e)[:80])
    return float(r.total_price)


# ---------------------------------------------------------------- LiteLLM
def _litellm_model(s):
    import litellm
    m = s["model"]
    if s["provider"] == "openrouter":
        cands = [f"openrouter/{m}"]
    elif s["provider"] == "bedrock":
        cands = [m, f"bedrock/{m}"]
    else:
        cands = [m, f"{s['provider'] if s['provider'] != 'google' else 'gemini'}/{m}", m.replace("-5-5", "-5.5")]
    for c in cands:
        if c in litellm.model_cost:
            return c
    raise Unsupported("model not in model_cost")


def run_litellm(s):
    import litellm
    from litellm.types.utils import Usage
    u, ctx = s["usage"], s.get("context", {})
    if u.get("cache_write_30m") or u.get("cache_write_12h"):
        raise Unsupported("no 30m/12h cache-write fields")
    if ctx.get("tier") == "offpeak":
        raise Unsupported("no time-of-day pricing")
    model = _litellm_model(s)
    w5, w1 = u.get("cache_write_5m", 0), u.get("cache_write_1h", 0)
    details = {"cached_tokens": u.get("cache_read", 0)}
    if w5 or w1:
        details["cache_creation_tokens"] = w5 + w1
        details["cache_creation_token_details"] = {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}
    total_in = prompt_total(u)
    usage = Usage(prompt_tokens=total_in, completion_tokens=u.get("output", 0),
                  total_tokens=total_in + u.get("output", 0), prompt_tokens_details=details,
                  cache_creation_input_tokens=w5 + w1, cache_read_input_tokens=u.get("cache_read", 0))
    if ctx.get("geo"):
        usage.inference_geo = ctx["geo"]
    if ctx.get("tier") == "fast" and s["provider"] == "anthropic":
        usage.speed = "fast"
    if ctx.get("batch"):
        from litellm.cost_calculator import batch_cost_calculator
        p, c = batch_cost_calculator(usage=usage, model=model)
        return p + c
    tier = ctx.get("tier")
    if tier == "fast" and s["provider"] == "openai":
        tier = "priority"  # LiteLLM's name for the tier OpenAI renamed Fast on 2026-07-30
    kw = {}
    p, c = litellm.cost_per_token(model=model, usage_object=usage, prompt_tokens=total_in,
                                  completion_tokens=u.get("output", 0),
                                  cache_creation_input_tokens=w5 + w1,
                                  cache_read_input_tokens=u.get("cache_read", 0),
                                  service_tier=tier, **kw)
    return p + c


# ---------------------------------------------------------------- tokencost
def run_tokencost(s):
    import tokencost
    u, ctx = s["usage"], s.get("context", {})
    if ctx or any(u.get(k) for k in ("cache_read",) + CACHE_KEYS):
        raise Unsupported("prices input and output tokens only")
    m = f"openrouter/{s['model']}" if s["provider"] == "openrouter" else s["model"]
    try:
        return float(tokencost.calculate_cost_by_tokens(u["input"], m, "input")
                     + tokencost.calculate_cost_by_tokens(u["output"], m, "output"))
    except (KeyError, ValueError) as e:
        raise Unsupported(str(e)[:80])


LIBS = {"llm-prices": run_llm_prices, "genai-prices": run_genai, "litellm": run_litellm, "tokencost": run_tokencost}


# ---------------------------------------------------------------- your cost code
def add_yours(spec, scenarios):
    """Register your own cost code as the "yours" column.

    spec is either
      path/to/file.py:function   called as function(scenario) for each scenario, or
      cmd:<command>              run once; gets every scenario as a JSON array on stdin and must
                                 print a JSON array of the same length on stdout
    A scenario is {"provider", "model", "usage": {"input", "output", "cache_read",
    "cache_write_5m" | "_1h" | "_30m" | "_12h"}, "context": {"batch", "tier", "geo", "when"}}.
    Return the total cost in USD, or None/null when your code cannot price that request.
    """
    public = lambda s: {k: s[k] for k in ("id", "provider", "model", "shape", "usage", "context") if k in s}
    if spec.startswith("cmd:"):
        import subprocess
        payload = json.dumps([public(s) for s in scenarios])
        r = subprocess.run(spec[4:], input=payload, capture_output=True, text=True, shell=True, timeout=600)
        if r.returncode != 0:
            raise SystemExit(f"--yours command failed ({r.returncode}): {r.stderr.strip()[:500]}")
        answers = json.loads(r.stdout)
        if len(answers) != len(scenarios):
            raise SystemExit(f"--yours command returned {len(answers)} answers for {len(scenarios)} scenarios")
        table = {s["id"]: v for s, v in zip(scenarios, answers)}
        call = lambda s: table[s["id"]]
    else:
        import importlib.util
        path, _, fn = spec.rpartition(":")
        if not path or not fn:
            raise SystemExit("--yours takes path/to/file.py:function or cmd:<command>")
        mod_spec = importlib.util.spec_from_file_location("your_cost_code", path)
        mod = importlib.util.module_from_spec(mod_spec)
        mod_spec.loader.exec_module(mod)
        f = getattr(mod, fn)
        call = lambda s: f(public(s))

    def run_yours(s):
        v = call(s)
        if v is None:
            raise Unsupported("your code returned no price")
        return float(v)

    LIBS["yours"] = run_yours


def version(dist):
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return None


def refresh(libs):
    notes = {}
    if "tokencost" in libs:
        try:
            import tokencost
            tokencost.refresh_prices()
            notes["tokencost"] = "refresh_prices() called"
        except Exception as e:
            notes["tokencost"] = f"refresh failed: {e}"
    if "genai-prices" in libs:
        try:
            from genai_prices import UpdatePrices
            up = UpdatePrices()
            up.start(wait=60)
            up.stop()
            notes["genai-prices"] = "UpdatePrices().start(wait=60) called"
        except Exception as e:
            notes["genai-prices"] = f"refresh failed: {type(e).__name__}: {e}"
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "results.json"))
    ap.add_argument("--libs", default=",".join(LIBS))
    ap.add_argument("--no-refresh", action="store_true", help="use each library's bundled table as installed")
    ap.add_argument("--yours", help="your cost code as a 5th column: file.py:function or cmd:<command> (see add_yours)")
    a = ap.parse_args()
    suite = json.load(open(os.path.join(HERE, "scenarios.json"), encoding="utf-8"))
    if a.yours:
        add_yours(a.yours, suite["scenarios"])
    libs = [l for l in a.libs.split(",") if l in LIBS] + (["yours"] if a.yours else [])
    notes = {} if a.no_refresh else refresh(libs)
    rows, summary = [], {}
    for lib in libs:
        summary[lib] = {"version": version(lib), "pass": 0, "wrong": 0, "unsupported": 0, "abs_error_usd": 0.0}
    for s in suite["scenarios"]:
        exp = expected(s)
        row = {"id": s["id"], "model": s["model"], "shape": s["shape"], "expected_usd": round(exp, 8), "libs": {}}
        for lib in libs:
            try:
                got = LIBS[lib](s)
                err = (got - exp) / exp
                status = "pass" if abs(err) <= TOL else "wrong"
                row["libs"][lib] = {"status": status, "usd": round(got, 8), "error_pct": round(err * 100, 2)}
                if status == "wrong":
                    summary[lib]["abs_error_usd"] += abs(got - exp)
            except Unsupported as e:
                status = "unsupported"
                row["libs"][lib] = {"status": status, "why": str(e)}
            except Exception as e:  # a crash on a valid request is reported, not hidden
                status = "unsupported"
                row["libs"][lib] = {"status": status, "why": f"error: {type(e).__name__}: {str(e)[:120]}"}
            summary[lib][status] += 1
        rows.append(row)
    n = len(suite["scenarios"])
    out = {"suite": suite["suite"], "suite_version": suite["version"], "page_check_date": suite["checked"],
           "ran_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "python": sys.version.split()[0], "scenarios": n,
           "tolerance": TOL, "refresh": notes, "summary": summary, "results": rows}
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
    print(f"{'library':14} {'version':10} {'pass':>6} {'wrong':>6} {'unsup':>6}  share correct")
    for lib, v in summary.items():
        print(f"{lib:14} {str(v['version']):10} {v['pass']:>6} {v['wrong']:>6} {v['unsupported']:>6}  {v['pass']/n:6.1%}")
    print()
    for r in rows:
        cells = []
        for lib in libs:
            c = r["libs"][lib]
            cells.append(f"{lib}:{c['status'][:5]}" + (f"({c['error_pct']:+.1f}%)" if c["status"] == "wrong" else ""))
        print(r["id"], f"{r['shape'][:34]:34}", " ".join(cells))


if __name__ == "__main__":
    main()
