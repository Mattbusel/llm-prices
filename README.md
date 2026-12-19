# llm-prices | LLM cost allocation by customer and model

Turn OpenAI and Anthropic token usage into customer-level cost estimates. Compare list prices and negotiated discounts offline with a dated Rust price table.

**Run `chargeback` without Rust** · [Linux x64](https://github.com/Mattbusel/llm-prices/releases/download/chargeback-v1.12.2/chargeback-linux-x64) · [Windows x64, unsigned](https://github.com/Mattbusel/llm-prices/releases/download/chargeback-v1.12.2/chargeback-windows-x64.exe) · [SHA-256](https://github.com/Mattbusel/llm-prices/releases/download/chargeback-v1.12.2/SHA256SUMS)

[Claude Code and Codex plugin](plugins/customer-llm-cost/) · [GitHub Actions workflow](#github-actions) · [Homebrew and Scoop](#prebuilt-cli) · [Price drift on GitHub Marketplace](https://github.com/marketplace/actions/llm-price-drift-check)

**Try it locally** with stable Rust and Cargo from [the repository](https://github.com/Mattbusel/llm-prices). Run these commands from the repository root.

```sh
echo 'acme openai gpt-4o 1000 200' | cargo run --manifest-path crate/Cargo.toml --example chargeback -- 1000
```

**Sample result**

The December 16 sample costs $0.004500 at list and $0.004050 after a 10% discount.

Pass a uniform discount in basis points (0 to 10000). Each whitespace-delimited line has account, exact provider, exact model, uncached input and output tokens. Use letters, digits and underscores for accounts. Unknown keys fail before CSV output. Use the library for cache, tier and regional pricing. Treat floating-point totals as estimates.

Langfuse tracks trace costs. Use this offline export to allocate recorded usage without uploading prompts or operating a tracing server.

[Get live prices and change alerts](https://prices.tensorust.com/?utm_source=llm-prices&utm_campaign=chargeback#pricing) · [Start Pro](https://prices.tensorust.com/checkout?plan=pro&interval=month&channel=crate-chargeback)

### What changed the cost of this workload?

Offline chargeback prices a workload at one snapshot. To isolate rate changes, hold token counts fixed and compare them at two dates. For example, an extra $2 per million input tokens adds $20 for ten million input tokens.

[Compare historical prices](https://prices.tensorust.com/docs#impact) with an existing Pro or Team key or [get Pro for $39/month](https://prices.tensorust.com/checkout?plan=pro&interval=month&channel=github&context=price-impact). The GitHub source clients expose `priceImpact(usage, since)` in JavaScript and `price_impact(usage, since)` in Rust and Python. Use a UTC date in YYYY-MM-DD format. Check `excluded` before relying on `delta_usd`. This optional API sends the supplied rows to Tensorust, so include only provider, model and token counts. Offline reports stay local.

## GitHub Actions

Write one row per request using an alphanumeric or underscore account ID, provider, model, uncached input count and output count. The table is a snapshot. Unknown models fail the job. A 10% discount is 1000 basis points.

Save [the workflow](https://github.com/Mattbusel/llm-prices/blob/main/examples/chargeback.yml) as `.github/workflows/chargeback.yml` on your default branch. Select **Actions → LLM cost allocation by customer → Run workflow**. The action verifies the Linux x64 executable against a pinned SHA-256 before running it. The CSV includes account IDs and rates. Remove the upload step for sensitive reports. You can read the file in the same job with `${{ steps.check.outputs.report }}`.

```yaml
name: LLM cost allocation by customer
on: [workflow_dispatch]
permissions:
  contents: read
jobs:
  chargeback:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803
        with:
          persist-credentials: false
      - run: |
          printf 'acme openai gpt-4o 1000 200\n' > usage.txt
      - uses: Mattbusel/llm-prices/actions/chargeback@83ef71dce8c3019ea3b35f4e723ef95a79a928d2
        id: check
        with:
          usage: 'usage.txt'
          discount_bps: '1000'
      - name: Save CSV
        if: always() && steps.check.outputs.report != ''
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02
        with:
          name: chargeback
          path: ${{ steps.check.outputs.report }}
          retention-days: 3
```

## Prebuilt CLI

Calculate per-customer costs from usage rows. A discount of 1000 basis points takes 10% off list prices. Use account, provider, model, uncached input tokens and output tokens separated by spaces.

Linux x86-64 with Homebrew and glibc 2.35 or later

```sh
brew install mattbusel/tap/chargeback
printf 'acme openai gpt-4o 1000 200\n' > usage.txt
chargeback 1000 < usage.txt > costs.csv
```

Windows x64 with Scoop

```powershell
scoop bucket add mattbusel https://github.com/Mattbusel/scoop-bucket
scoop install mattbusel/chargeback
```

The last command writes a CSV report in the current directory. For a direct download, verify [the checksum](https://github.com/Mattbusel/llm-prices/releases/download/chargeback-v1.12.2/SHA256SUMS) before running the binary. On Linux, run `chmod +x chargeback-linux-x64` and use `./chargeback-linux-x64` in place of `chargeback`.

[Get hosted rates and price change alerts](https://prices.tensorust.com/?utm_source=chargeback&utm_medium=github_action#pricing)

## Library and installation

**Your AI budget is only as good *as its price table.*** Every LLM price pasted into code starts going stale the day it is pasted, and nothing tells you. llm-prices is the dated, source-cited table that eight crates already build on, and a CI gate that fails the build the day the prices in your code drift from the provider's page.


```sh
pip install llm-prices
```

## 964 of 964 real requests billed to the cent at release. The next best library: 56%.

[![billing conformance](docs/proof/proofcard-badge.svg)](bench/billing#show-your-result)

A price table is half of cost tracking; the other half is the billing rules. We priced 964 requests the way production traffic sends them (cache writes by lifetime, long prompts that cross a tier through cache reads, batch, flex, priority, peak and off-peak hours, US-only inference) across every OpenRouter and Bedrock model and the Anthropic, OpenAI and Gemini APIs, each bill computed from the provider's own price list, and asked every major library for the same bills:

| | llm-prices 1.12.1 | genai-prices | LiteLLM | tokencost |
|---|---|---|---|---|
| Requests billed correctly | **964 / 964** | 537 | 213 | 132 |

genai-prices bills every Bedrock batch and flex request at twice its real cost and Gemini flex the same way, without an error. None of the others can bill OpenAI's 30-minute and 12-hour cache writes. Score your own cost code with one command and get a card of the result to show: `python score.py --yours costs.py:cost --share "Your project"` ([bench/billing](bench/billing#show-your-result)).

## llm-costcheck: fail CI when your cost tracking is wrong

[`costcheck/`](costcheck) is a Rust CLI and GitHub Action built on this table. It finds hard-coded prices that differ from the provider pages, default prices silently used for unknown models (including $0), and models priced without their cache-read price, and fails the build with the error in percent and dollars at file:line.

```sh
cargo install llm-costcheck && llm-costcheck
```

```yaml
- uses: Mattbusel/llm-prices/costcheck@main
```

We ran it on the 30 most-starred agent frameworks and LLM observability tools: [reports/2026-11-cost-tracking.md](reports/2026-11-cost-tracking.md). Six book a current model at the wrong price; one books every model it does not know at $0, so its budget cap never fires.

## Usage

`.github/workflows/llm-prices.yml`:

```yaml
on: [push, pull_request]
jobs:
  llm-prices:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: Mattbusel/llm-prices@v1
```

Sample output on a repo with three stale lines:

```text
llm-prices: scanned 2 files, found 28 hard-coded prices for 11 known models (table generated 2026-10-23).

4 price(s) differ from the provider's official page:

file:line          model              field       yours                   real (USD/1M)  source
src/costs.py:6     gpt-5              output      0.012 per 1K (= 12/1M)  10             https://developers.openai.com/api/docs/pricing
src/pricing.rs:14  claude-sonnet-5-5  cache_read  0.20 per 1M (= 0.2/1M)  0.1            https://platform.claude.com/docs/en/about-claude/pricing
src/pricing.rs:38  claude-sonnet-5    input       3.0 per 1M (= 3/1M)     2              https://platform.claude.com/docs/en/about-claude/pricing
src/pricing.rs:38  claude-sonnet-5    output      15.0 per 1M (= 15/1M)   10             https://platform.claude.com/docs/en/about-claude/pricing
```

Each drifted price is also posted as an error annotation on the line in the pull request, and the table goes into the job summary.

### Inputs

| Input | Default | Meaning |
| --- | --- | --- |
| `paths` | `**` | Globs to scan, comma or newline separated. |
| `exclude` | (none) | Globs to skip. `node_modules`, `target`, `dist`, `build`, `vendor` and `.git` are always skipped. |
| `providers` | `all` | `anthropic`, `openai`, `google`, `deepseek`, comma separated. |
| `fail-on` | `drift` | `drift`: fail when a hard-coded price differs from the official page. `missing`: also fail when a model id used in quotes has no price anywhere in the scanned files (only for providers your repo already prices). `never`: report only. |
| `tolerance` | `0.01` | Relative difference allowed before a price counts as drift (0.01 is 1%). |
| `include-tests` | `false` | Also scan test files (`tests/`, `test/`, `__tests__/`, `benches/`, `fixtures/`, `*_test.go`, `test_*.py`, `*.test.ts`, `*.spec.js` and similar) and Rust `#[cfg(test)]` modules. Off by default: tests often use made-up prices. |
| `show-matches` | `false` | Also list every price that matched. |
| `annotations` | `true` | Post each drifted price as an error annotation on its line. |
| `working-directory` | workspace | Directory to scan. |

Outputs: `drift-count`, `missing-count`, `prices-found`.

The Action is a composite action that runs one Node script with the standard library only: no `npm install`, no build step, no network access. It checks against the `prices.json` of the tag you pin, so `@v1` moves forward when prices change and `@v1.0.0` stays fixed.

Run it locally without GitHub:

```sh
node path/to/llm-prices/src/cli.mjs --paths "src/**" --fail-on drift --all
```

## How matching works

The check reads `.json`, `.toml`, `.yaml`/`.yml`, `.py`, `.ts`/`.tsx`/`.js`/`.jsx`/`.mjs`/`.cjs`, `.rs` and `.go` files. It only looks at a number when all of these hold:

- A known model id is on the line, as a key (`"gpt-4o": {...}`, `gpt-4o:`, `"claude-opus-5-5" => (...)`, `case "o3":`, `[pricing."gpt-4o"]`) or as the value of a `model`/`id`/`name` field in the same record.
- The number is in that model's block: the same line, the braces that follow the key, the indented YAML/Python block, the TOML table, or the record around the `model` field. A line that names two different models is skipped, except one match arm or case label for several models (`"a" | "b" => ...`, `case "a", "b":`), which is checked against each of them.
- The number's key says what it is: `input`, `prompt`, `output`, `completion`, `cache_read`, `cached_input`, `cache_creation`, `cache_write_1h`, `batch_input` and similar spellings. Keys that are token counts or limits (`max_tokens`, `input_tokens`, `context_window`) are ignored. A bare `(input, output)` pair right after the model id on the same line is read as input then output.

Units: a key or divisor that names the unit wins (`per_token`, `per_1k`, `per_mtok`, `/ 1_000_000.0`). Otherwise the number is read as per 1M, per 1K and per token, and it passes if any reading equals a listed price. When none does, it is reported as drift only if the closest reading is within 20x of the real price; numbers further off are treated as "not a price".

A number passes when it matches any price the page lists for that model and field: standard, batch, long-context, flex, fast or priority, off-peak (DeepSeek), a published future price (Gemini promotions), or 1.1x the standard price (Anthropic and OpenAI regional / US-only endpoints). That keeps false alarms down at the cost of missing a price that was copied from the wrong tier.

Model ids match with or without provider prefixes (`anthropic/`, `models/`, `openai/`), Bedrock ids (`us.anthropic.claude-sonnet-4-20250514-v1:0`), Vertex `@date` suffixes, and the undated form of Anthropic's dated ids. OpenAI snapshot ids that the page does not list (for example `gpt-4o-2024-08-06`) are not matched to the undated row, because OpenAI prices some snapshots differently.

Known limits: prices computed at runtime, read from a database, or spread across files with no model id near them are not seen. Prefix matching in your code (`starts_with("claude-sonnet")`) is a separate bug class this does not detect.

## The data

[prices.json](prices.json) has one row per model (74 rows on 2026-10-23: 18 Anthropic, 44 OpenAI, 10 Gemini, 2 DeepSeek). All prices are USD per 1M tokens.

```json
{
  "provider": "anthropic",
  "model": "claude-haiku-5-5",
  "aliases": [],
  "status": "listed",
  "unit": "USD per 1M tokens",
  "input": 0.1,
  "output": 0.5,
  "cache_write": { "5m": 0.125, "1h": 0.2 },
  "cache_read": 0.01,
  "batch_input": 0.05,
  "batch_output": 0.25,
  "long_context": {
    "threshold_tokens": 100000,
    "input": 0.5, "output": 2.5,
    "cache_write": { "5m": 0.625, "1h": 1 }, "cache_read": 0.05,
    "batch_input": 0.25, "batch_output": 1.25
  },
  "other_tiers": null,
  "scheduled": null,
  "source_url": "https://platform.claude.com/docs/en/about-claude/pricing",
  "checked": "2026-10-23",
  "note": "..."
}
```

| Field | Meaning |
| --- | --- |
| `cache_write` | Price to write the prompt cache, keyed by cache lifetime: `5m`/`1h` (Anthropic), `30m`/`12h` (OpenAI). `null` when the page lists none. |
| `long_context` | Prices for requests over `threshold_tokens` (Claude Haiku 5.5 at 100,000; OpenAI at 272K; Gemini Pro at 200k). |
| `other_tiers` | `fast`, `flex`, `ultrafast`, `priority`, `offpeak` where the page lists them. |
| `scheduled` | Prices the page already announces for a future date (Gemini promotional pricing). |
| `status` | `retired` when Anthropic's page marks the model retired on its API; otherwise `listed`. |
| `note` | Anything a number alone would get wrong. A `null` price is always explained here. |

Sources, all read on 2026-10-23:

- Anthropic: https://platform.claude.com/docs/en/about-claude/pricing (model ids from the models overview, per-model and deprecation pages)
- OpenAI: https://developers.openai.com/api/docs/pricing
- Google Gemini API: https://ai.google.dev/gemini-api/docs/pricing (Paid Tier, text-token prices)
- DeepSeek: https://api-docs.deepseek.com/quick_start/pricing

Left out on purpose: Claude Mythos 5.1 and Mythos 5 (on the page, but with no public API id), image, audio, video, TTS and live models (not priced per text token), fine-tuning prices, and Bedrock or Vertex list prices (those pages differ by region).


## Rust crate

```toml
[dependencies]
llm-prices = "1"
```

```rust
let p = llm_prices::lookup("anthropic/claude-sonnet-5-5").unwrap();
assert_eq!(p.cache_read, Some(0.10));
let usd = llm_prices::lookup("claude-haiku-5-5").unwrap().cost(150_000, 2_000); // long-context prices apply
```

Zero dependencies; the table is compiled in. Source in [crate/](crate/).

Adding llm-prices to another project (Python, Rust, JavaScript or Go), including as an optional extra or feature: [docs/integrate.md](docs/integrate.md).

## Other price tables

[LiteLLM's model_prices_and_context_window.json](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) and [models.dev](https://models.dev) both cover far more models and providers than this repo; use them when coverage matters most. This repo is narrower on purpose. What it adds:

- Every row carries its official source URL and the date it was read, and the table is regenerated from those pages by a parser you can read and run (`node scripts/update.mjs`).
- Cache-write lifetimes, long-context thresholds, scheduled price changes and off-peak prices are separate fields instead of being folded into one number.
- The CI check runs against your own code, so a stale number in your repo fails your build. A correct shared table does not help when your code has its own copy.

## Try it without installing

- LLM API cost calculator: https://tensorust.com/tools/llm-api-cost/?utm_source=github&utm_medium=readme&utm_campaign=llm-prices
- Token counter: https://tensorust.com/tools/token-counter/?utm_source=github&utm_medium=readme&utm_campaign=llm-prices

## Development

```sh
node --test test/*.test.mjs                 # unit, parser and CLI tests
node scripts/update.mjs                     # re-fetch the pages and rewrite the table if a price changed
node scripts/update.mjs --pages test/pages  # same, from the saved page excerpts
```

Found a wrong number? Open an issue with the provider page link. Corrections only land when the official page shows them.

## License

MIT. See [LICENSE](LICENSE).

## Keep a running application up to date

A model absent from a bundled price snapshot (or a rate that has grown stale) can misprice bills or cost-based routing. Updating the free package refreshes the offline snapshot. For applications that must refresh prices without a rebuild, [LLM Prices Pro ($39/month)](https://prices.tensorust.com/checkout?plan=pro&channel=github&context=price-freshness) fetches the hourly-refreshed catalog. Fetch once per refresh and reuse it locally.

```rust,no_run
use llm_prices::pro::Pro;
let catalog = Pro::from_env()?.live_catalog()?;
let usd = catalog.lookup("openai", "gpt-4o-mini").and_then(|p| p.cost(1_000, 200));
# Ok::<(), llm_prices::pro::ProError>(())
```

```sh
pip install -U llm-prices
export LLM_PRICES_KEY=...
python -m llm_prices.chargeback --live --max-price-age-days 30 < usage.csv > costs.csv
```

The live chargeback command downloads rates once; customer IDs and token usage stay local. Unknown rates or rates outside your requested age limit fail before CSV output. In JavaScript, use `await new Pro(key).liveCatalog()`, then `catalog.lookup(provider, model)`.
