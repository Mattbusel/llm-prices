"""Opt-in integrations that put llm-prices into other LLM tools.

Every integration works on the free table bundled with this package. Pass an llm-prices Pro
key (or set ``LLM_PRICES_KEY``) to use the live table instead, refreshed every hour
(https://prices.tensorust.com/?channel=pypi).

- :mod:`llm_prices.integrations.langchain`: a LangChain callback handler that prices every
  LLM call.
- :mod:`llm_prices.integrations.llamaindex`: the same for LlamaIndex.
- :mod:`llm_prices.integrations.langfuse`: sync model price definitions into Langfuse.
- :mod:`llm_prices.integrations.openlit`: a ``pricing_json`` source for OpenLIT.
- :mod:`llm_prices.litellm`: the table as LiteLLM's model cost map (``register``).
"""

from ._source import PriceSource

__all__ = ["PriceSource"]
