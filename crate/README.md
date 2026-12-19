# llm-prices | LLM cost allocation by customer and model

Turn OpenAI and Anthropic token usage into customer-level cost estimates. Compare list prices and negotiated discounts offline with a dated Rust price table.

**Try it locally** with stable Rust and Cargo from [the repository](https://github.com/Mattbusel/llm-prices). Run these commands from the repository root.

```sh
echo 'acme openai gpt-4o 1000 200' | cargo run --manifest-path crate/Cargo.toml --example chargeback -- 1000
```

**Sample result**

The December 16 sample costs $0.004500 at list and $0.004050 after a 10% discount.

Pass a uniform discount in basis points (0 to 10000). Each whitespace-delimited line has account, exact provider, exact model, uncached input and output tokens. Use letters, digits and underscores for accounts. Unknown keys fail before CSV output. Use the library for cache, tier and regional pricing. Treat floating-point totals as estimates.

Langfuse tracks trace costs. Use this offline export to allocate recorded usage without uploading prompts or operating a tracing server.

[Get live prices and change alerts](https://prices.tensorust.com/?utm_source=llm-prices&utm_campaign=chargeback#pricing) · [Start Pro](https://prices.tensorust.com/checkout?plan=pro&channel=crate)

## Library and installation

Dated, source-cited LLM API prices in USD per 1M tokens, with a provider-aware model-id lookup
and cost arithmetic for whole responses (prompt-cache reads and writes, batch, long-context
tiers, service tiers). No required dependencies, no build script, no network access; the table
is compiled in.

```toml
[dependencies]
llm-prices = "1.7"
```

```rust
let p = llm_prices::lookup("claude-sonnet-5-5").unwrap();
assert_eq!(p.input, Some(2.0));
assert_eq!(p.cache_read, Some(0.10));
println!("{} (checked {})", p.source_url, p.checked);

// Price a request under the provider that served it; None means "unknown", never zero.
let usd = llm_prices::lookup_provider("openai", "gpt-4o").and_then(|p| p.cost(12_000, 800));
```

Providers: Anthropic, OpenAI, Google Gemini, DeepSeek, Amazon Bedrock and OpenRouter (re-read
from their official pages or price APIs every day), plus Mistral, xAI, Groq, Together AI,
Fireworks AI, Cohere and Perplexity. Every row carries the provider's pricing page and the
date the price was read. A daily job in the repository opens a pull request when a page
changes, and a patch release follows.

- Features: `rust_decimal` (exact `Decimal` costs), `serde` (`Serialize` / `Deserialize`).
  Both off by default.
- MSRV: Rust 1.70 (checked in CI).
- Versions: price-only changes are patch releases; new API is a minor release.
  `llm_prices::PRICES_VERSION` names the exact table a build ships.
- Using it from another project, including behind an optional feature:
  https://github.com/Mattbusel/llm-prices/blob/main/docs/integrate.md

The same table ships as a Python package (`pip install llm-prices`), a JavaScript module, a Go
module and a GitHub Action that fails CI when prices hard-coded in your code drift from the
official pages: https://github.com/Mattbusel/llm-prices

License: MIT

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
