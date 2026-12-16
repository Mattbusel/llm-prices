"""Score your cost code on all three suites (the hand-built 26, every OpenRouter model, every
Bedrock model) and, if you want, make a card you can show.

    python score.py --yours costs.py:cost
    python score.py --yours costs.py:cost --share "Acme agent cost tracking" [--by "Acme"] [--public-code]

--share writes proofcard/ next to this file: proof.json (the record), evidence.json (per-scenario
results: scenario ids, statuses and totals, never your code), proofcard.svg and
proofcard-badge.svg (and proofcard.png when the `proofcard` CLI is installed). Nothing is
uploaded: look at the files, then commit or post them if you choose.

The card says "self-reported" unless you pass --public-code (your cost code is public, so anyone
can rerun the command on it).
"""
import argparse, datetime, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import proofcard as pc  # noqa: E402
import run  # noqa: E402

COMPARE = ["genai-prices", "litellm", "tokencost"]
NAMES = {"genai-prices": "genai-prices", "litellm": "LiteLLM", "tokencost": "tokencost", "llm-prices": "llm-prices"}


def suite(cmd, out):
    r = subprocess.run([sys.executable, "-I", "-X", "utf8"] + cmd + ["--out", out], cwd=HERE, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"{' '.join(cmd)} failed:\n{r.stderr[-2000:]}")
    return json.load(open(out, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yours", required=True, help="file.py:function or cmd:<command>")
    ap.add_argument("--share", metavar="TITLE", help="write a proof card titled TITLE (your project's name)")
    ap.add_argument("--by", help="optional name shown next to the title")
    ap.add_argument("--public-code", action="store_true", help="your cost code is public, so the result is reproducible")
    ap.add_argument("--libs", default=",".join(COMPARE), help="libraries to compare against")
    ap.add_argument("--out-dir", default=os.path.join(HERE, "proofcard"))
    a = ap.parse_args()
    libs = [l for l in a.libs.split(",") if l in run.LIBS]
    shown = a.yours  # as typed: the card never carries a local absolute path
    if not a.yours.startswith("cmd:"):
        path, _, fn = a.yours.rpartition(":")
        a.yours = f"{os.path.abspath(path)}:{fn}"
    common = ["--libs", ",".join(libs), "--yours", a.yours]
    tmp = tempfile.mkdtemp(prefix="llm-billing-")
    try:
        runs = {
            "hand-built": suite(["run.py"] + common, os.path.join(tmp, "a.json")),
            "openrouter": suite(["sweep.py"] + common, os.path.join(tmp, "b.json")),
            "bedrock": suite(["sweep.py", "--source", "bedrock"] + common, os.path.join(tmp, "c.json")),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    total = sum(len(r["results"]) for r in runs.values())
    score = {l: sum(1 for r in runs.values() for x in r["results"] if x["libs"][l]["status"] == "pass") for l in libs + ["yours"]}
    print(f"{total} requests across " + ", ".join(f"{k} ({len(v['results'])})" for k, v in runs.items()))
    for l in ["yours"] + libs:
        print(f"  {NAMES.get(l, l):14} {score[l]:>5} / {total}  {score[l] / total:6.1%}")
    if not a.share:
        print("\nAdd --share \"<your project>\" to make a card of this result.")
        return
    os.makedirs(a.out_dir, exist_ok=True)
    evidence = {
        "suite": "llm-billing-conformance", "llm_prices_version": run.version("llm-prices"),
        "runs": {k: {"source": v.get("source", "scenarios.json"), "fetched": v.get("fetched", v.get("ran_at")),
                     "results": [{"id": x["id"], "expected_usd": x["expected_usd"], "yours": x["libs"]["yours"],
                                  **{l: x["libs"][l]["status"] for l in libs}} for x in v["results"]]}
                 for k, v in runs.items()},
    }
    ev_bytes = (json.dumps(evidence, indent=1, sort_keys=True) + "\n").encode("utf-8")
    open(os.path.join(a.out_dir, "evidence.json"), "wb").write(ev_bytes)
    reproduce = f"python score.py --yours {shown}"
    proof = {
        "schema": pc.SCHEMA,
        "project": "llm-prices billing conformance",
        "version": run.version("llm-prices") or "dev",
        "project_url": "https://github.com/Mattbusel/llm-prices/tree/main/bench/billing",
        "title": a.share,
        **({"by": a.by} if a.by else {}),
        "objective": "Bill LLM requests exactly as the provider does",
        "result": {"headline": f"{score['yours']} / {total}", "label": "real requests billed correctly", "score": score["yours"] / total},
        "comparisons": [{"name": NAMES.get(l, l), "headline": str(score[l]), "score": score[l] / total}
                        for l in sorted(libs, key=lambda l: -score[l])],
        "conditions": f"{total} scenarios from the providers' own price lists (Anthropic, OpenAI, Gemini pages; OpenRouter; AWS Bedrock)",
        "verification": {"status": "reproducible" if a.public_code else "self-reported",
                         "method": "rerun the command on the named cost code" if a.public_code else "run by the code's owner; the evidence file has every scenario result"},
        "artifact": {"uri": "evidence.json", "sha256": pc.sha256_hex(ev_bytes)},
        "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "reproduce": reproduce,
        "badge_label": "billing conformance",
    }
    pc.check(proof)
    json.dump(proof, open(os.path.join(a.out_dir, "proof.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    open(os.path.join(a.out_dir, "proofcard.svg"), "w", encoding="utf-8", newline="\n").write(pc.card_svg(proof))
    open(os.path.join(a.out_dir, "proofcard-badge.svg"), "w", encoding="utf-8", newline="\n").write(pc.badge_svg(proof))
    png = shutil.which("proofcard")
    if png:
        subprocess.run([png, "render", os.path.join(a.out_dir, "proof.json"), "--out", a.out_dir], capture_output=True)
    print("\n" + pc.terminal(proof))
    print(f"Wrote {a.out_dir}: proof.json, evidence.json, proofcard.svg, proofcard-badge.svg"
          + (", proofcard.png" if png else " (cargo install proofcard for a PNG)"))
    print("Nothing was published. To show it, copy the badge into your repo (e.g. .github/) and paste:\n")
    print(pc.markdown(proof, ".github/proofcard-badge.svg"))


if __name__ == "__main__":
    main()
