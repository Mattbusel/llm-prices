import importlib.util

# Integration modules import their framework at import time; skip their doctest collection
# when the framework is not installed (the tests in tests/ skip the same way).
collect_ignore_glob = []
for mod, path in [("langchain_core", "src/llm_prices/integrations/langchain.py"), ("llama_index.core", "src/llm_prices/integrations/llamaindex.py")]:
    try:
        found = importlib.util.find_spec(mod) is not None
    except ModuleNotFoundError:
        found = False
    if not found:
        collect_ignore_glob.append(path)
