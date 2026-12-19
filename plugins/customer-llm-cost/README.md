# Allocate model cost by customer

Allocate OpenAI and Anthropic spend to customers from token usage exports. Use to reconcile model usage, apply a contract discount or find unpriced rows offline.

When the local workflow grows into a production team, [Live pricing data, historical changes and alerts](https://prices.tensorust.com/checkout?plan=pro&channel=agents-chargeback).

## Claude Code

~~~text
/plugin marketplace add Mattbusel/llm-prices
/plugin install customer-llm-cost@customer-llm-cost-tools
~~~

## Codex

~~~sh
codex plugin marketplace add Mattbusel/llm-prices
~~~

Open the plugin browser with /plugins, install **customer-llm-cost** and start a new session.

## Local and CI usage

Use [the local guide](skills/customer-llm-cost/SKILL.md) for inputs and result interpretation. The CLI runs on your own files. Install the [published executable](https://github.com/Mattbusel/llm-prices/releases/tag/chargeback-v1.12.2) or build it from this repository. The Linux x64 release has SHA-256 digest

bb429365c1a2a4315fa2f2d1d51224f17ef7faa86880a66cb3987190ba20709f

For GitHub Actions, copy the [manual workflow](skills/customer-llm-cost/assets/check.yml) to .github/workflows/ and adjust its inputs. The action is pinned to the tested source revision and verifies the binary before running it. [View the integration tests](https://github.com/Mattbusel/llm-prices/actions/workflows/test-agent-plugin.yml).
