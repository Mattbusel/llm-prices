# Integrations

llm-prices plugs into the LLM tools you already run. Every integration works with the free
table bundled with the package. Set an [llm-prices Pro](https://prices.tensorust.com/?channel=docs)
key (`LLM_PRICES_KEY`) to use the live table instead, refreshed every hour.

| Tool | How | Install |
|---|---|---|
| LiteLLM (SDK) | `from llm_prices.litellm import register; register()` | `pip install "llm-prices[litellm]"` |
| LiteLLM (proxy) | `LITELLM_MODEL_COST_MAP_URL=https://prices.tensorust.com/export/litellm.json` (free) or `https://prices.tensorust.com/v1/export/litellm.json?key=$LLM_PRICES_KEY` (live) | none |
| LangChain | `LLMPricesCallbackHandler()` in `config={"callbacks": [...]}` | `pip install "llm-prices[langchain]"` |
| LlamaIndex | `CallbackManager([LLMPricesHandler()])` | `pip install "llm-prices[llamaindex]"` |
| Langfuse | `python -m llm_prices.integrations.langfuse` (creates model price definitions) | `pip install llm-prices` |
| OpenLIT | `openlit.init(pricing_json=pricing_json())` | `pip install llm-prices` |
| OpenTelemetry Collector | `llm_prices.cost.*` span attributes, see [otel.md](otel.md) | |

## LangChain

```python
from llm_prices.integrations.langchain import LLMPricesCallbackHandler

handler = LLMPricesCallbackHandler()
chain.invoke(inputs, config={"callbacks": [handler]})
print(handler.total_cost, handler.by_model)
```

## LlamaIndex

```python
from llama_index.core import Settings
from llama_index.core.callbacks import CallbackManager
from llm_prices.integrations.llamaindex import LLMPricesHandler

handler = LLMPricesHandler()
Settings.callback_manager = CallbackManager([handler])
```

## Langfuse

```sh
export LANGFUSE_HOST=https://cloud.langfuse.com LANGFUSE_PUBLIC_KEY=pk-lf-... LANGFUSE_SECRET_KEY=sk-lf-...
python -m llm_prices.integrations.langfuse --providers anthropic,openai,google
```

Each model gets a definition named `llm-prices/<provider>/<model>` whose match pattern covers
the bare id, its aliases and the `provider/` prefix. Langfuse cannot edit a definition, so a
price change creates a new one with a newer start date, which Langfuse uses from then on.

## OpenLIT

```python
import openlit
from llm_prices.integrations.openlit import pricing_json

openlit.init(pricing_json=pricing_json())
```
