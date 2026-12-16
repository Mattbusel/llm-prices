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

Three suites, 964 scenarios. The hand-built 26 take their bills from the Anthropic, OpenAI and
Google pages; the two sweeps build scenarios for every priced model from the provider's own
machine-readable price list ([OpenRouter's model list](https://openrouter.ai/api/v1/models),
[AWS's Bedrock offer file](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.json))
at run time.

| Library | Version | Hand-built (26) | OpenRouter (723) | Bedrock (215) | All 964 |
| --- | --- | --- | --- | --- | --- |
| **llm-prices** | 1.12.1 | **26** | **723** | **215** | **100%** |
| genai-prices | 0.3.0 | 19 | 468 | 50 | 55.7% |
| LiteLLM | 1.113.5 | 24 | 14 | 175 | 22.1% |
| tokencost | 0.1.26 | 4 | 70 | 58 | 13.7% |
| llm-prices (morning release) | 1.12.0 | 26 | 587 | 213 | 85.7% |
| llm-prices | 1.11.1 | 24 | - | - | - |

Each library was given its newest prices first (`tokencost.refresh_prices()`,
genai-prices' `UpdatePrices`); LiteLLM's map ships with the package. Repeated runs give identical
results. Per-scenario output: [results.json](results.json),
[sweep-openrouter.json](sweep-openrouter.json), [sweep-bedrock.json](sweep-bedrock.json); the
1.12.0 runs are kept next to them. (The 1.12.0 OpenRouter run used a model list fetched an hour
earlier; two DeepSeek models were repriced in between.)

What 1.12.1 fixed, found by the sweeps: OpenRouter cache writes were not stored (72 scenarios),
OpenRouter's DeepSeek rows carried the off-peak price as the only price (peak hours billed at
half), Bedrock's 30-minute cache-write meters were not read, and the Gemini and OpenAI page
changes of 2026-12-16 had stopped the refresh for those two providers.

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
- **Bedrock tiers in genai-prices.** None of its 130 AWS models has batch, flex or priority
  prices, so those requests are billed at the standard price: batch and flex at twice the real
  cost, priority 43% under it. LiteLLM has Bedrock batch prices; it misses flex and priority on
  some models.
- **OpenRouter in LiteLLM.** Its map has 21 `openrouter/` entries; the other models have no
  price (LiteLLM users on OpenRouter usually read the cost OpenRouter returns instead).
- **Long prompts in tokencost** (A08, G02). It has one price per model, so a 150K-token Haiku 5.5
  prompt is billed at the short-prompt price (-80%), a 250K-token Gemini 3.1 Pro prompt at -49%.
  It has no cache, batch or tier pricing at all.

## Run it

```sh
pip install llm-prices genai-prices litellm tokencost
python run.py                    # the hand-built 26, writes results.json
python sweep.py                  # every OpenRouter model, live, writes sweep-openrouter.json
python sweep.py --source bedrock # every Bedrock model in AWS's offer file
python run.py --no-refresh       # each library's bundled table, as installed
```

## Score your own cost code

Add it as a fifth column. A Python function gets one scenario and returns the total in USD (or
`None` when it cannot price it); any other language reads every scenario as a JSON array on stdin
and prints a JSON array of totals:

```sh
python run.py   --yours path/to/costs.py:cost
python sweep.py --yours "cmd:node path/to/costs.mjs"
```

A scenario looks like `{"provider": "anthropic", "model": "claude-haiku-5-5", "usage": {"input":
50000, "cache_read": 60000, "output": 1000}, "context": {}}`; `context` may carry `batch`,
`tier` (`flex`, `priority`, `fast`, `offpeak`), `geo` and `when`.
[examples/typical_table.py](examples/typical_table.py) is the cost code most projects ship (one
input/output price per model, cache tokens billed as input, unknown models at $0). It scores
4 / 26 and 0 / 723.

## Show your result

One command runs all three suites on your cost code and, with `--share`, writes a card you can
put in your README or post:

```sh
python score.py --yours path/to/costs.py:cost --share "Your project" [--by "Your team"] [--public-code]
```

It writes `proofcard/`: `proof.json` (the record), `evidence.json` (every scenario's result,
never your code), `proofcard.svg`, `proofcard-badge.svg`, and `proofcard.png` when the
[`proofcard`](https://github.com/Mattbusel/proofcard) CLI is installed (`cargo install
proofcard`). Your title leads the card; the libraries you were measured against are the bars
under it; the footer has the command, the evidence hash and the date. Nothing is uploaded, and the
card says *self-reported* unless your code is public (`--public-code`), because only then can
anyone rerun it. `proofcard verify proofcard/proof.json` checks the evidence against the hash.

llm-prices' own card, from [examples/llm_prices_cost.py](examples/llm_prices_cost.py):

![llm-prices: 962 / 964 real requests billed correctly](../../docs/proof/proofcard.png)

(962 on the live price lists an hour after release: OpenRouter repriced deepseek-v4-pro by 0.9%
in between. The free table follows the providers through the daily refresh.)
[examples/card](examples/card) is the card of the typical hand-written table: 4 / 964.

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
