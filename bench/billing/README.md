# Billing conformance: does your cost code bill what the provider bills?

A price table is only half of cost tracking. The other half is the billing rules: which price a
cache write pays for its lifetime, when a long prompt switches every token to the long-context
price, what batch, flex, priority and fast mode cost, and what US-only inference adds. This
suite takes 26 request shapes that production LLM traffic actually sends, computes what the
provider bills for each one from the provider's own pricing page, and asks each library to
price the same request.

The expected bills come from the pages, not from any library: every scenario in
[scenarios.json](scenarios.json) carries the rates and the rule it was computed from, quoted from
the Anthropic, OpenAI and Google pricing pages as they read on 2026-12-16.

## Result (2026-12-16)

| Library | Version | Correct | Wrong number | Cannot express the request |
| --- | --- | --- | --- | --- |
| **llm-prices** | 1.12.0 | **26 / 26** | 0 | 0 |
| LiteLLM | 1.113.5 | 24 / 26 | 0 | 2 |
| genai-prices | 0.3.0 | 19 / 26 | 3 | 4 |
| tokencost | 0.1.26 | 4 / 26 | 2 | 20 |
| llm-prices (previous release) | 1.11.1 | 24 / 26 | 0 | 2 |

Each library was given its newest prices first (`tokencost.refresh_prices()`,
genai-prices' `UpdatePrices`); LiteLLM's map ships with the package. Three consecutive runs gave
identical results. Full per-scenario output: [results.json](results.json).

What the misses are:

- **OpenAI 30-minute and 12-hour cache writes** (O06, O07). OpenAI prices cache writes by
  retention. No other library has a field for them, so a request that writes 20,000 tokens to a
  12-hour cache on gpt-6.2-sol is billed $0.012 instead of $0.112. llm-prices 1.11.1 had the
  prices in its table but no way to bill them; 1.12.0 adds `cache_write_30m` / `cache_write_12h`.
- **Gemini flex and priority in genai-prices** (G04, G06, G07). Asked for flex or priority on
  gemini-3.1-pro-preview, it returns the standard price without an error: flex is billed at
  twice the real cost (+100%), priority at 44% below it.
- **US-only inference in genai-prices** (A07, A10). No data-residency multiplier, so Claude 4.6+
  requests pinned to the US are 9% under-billed.
- **Long prompts in tokencost** (A08, G02). It has one price per model, so a 150K-token Haiku 5.5
  prompt is billed at the short-prompt price (-80%), a 250K-token Gemini 3.1 Pro prompt at -49%.
  It has no cache, batch or tier pricing at all.

## Run it

```sh
pip install llm-prices genai-prices litellm tokencost
python run.py              # refreshes the libraries that offer it, writes results.json
python run.py --no-refresh # each library's bundled table, as installed
```

A library passes a scenario when its total is within 0.5% of the page total. "Cannot express"
means the library has no way to state that request (no field for the cache lifetime, tier,
batch or region) or returned no price. Adapter code for each library is in [run.py](run.py);
if an adapter calls a library the wrong way, open an issue or a pull request and the table is
re-run.

## Not scored

OpenAI requests over 272K input tokens on models other than GPT-6.3 Astra: the page says Long
rates apply to "the entire request" for GPT-6.3 Astra and does not say whether, for the other
models, they apply to the whole request or only to the tokens above 272K. Scored once the page
says.

## Add a scenario

Each scenario is usage in tokens, the page's rates in USD per 1M tokens, and the sentence from
the page that sets the rule. If your bill differs from what a library computes, add the request
shape here: the suite is how we find what to fix next.
