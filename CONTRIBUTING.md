# Contributing

Use Python 3.11 or later. Run the standard suite from the checkout.

~~~sh
python -m unittest discover -s tests
~~~

For full guest tests on Windows x64, run python fetch_runtimes.py, then set FORGEPAD_LIVE_WASI=1 for the test process and repeat the suite. The download is optional. Run python independence.py and python sdk_check.py for disposable local model tests with Ollama.

Include a regression test, the tested platform and any remaining limitations. Keep remote calls opt-in, isolate automatic validation and preserve per-write approval. Never commit keys, user code, state, model weights or compiled runtimes. Include license and origin information for any third-party example. Contributions to Forgepad are under the MIT license.

For opt-in upstream checks see [results](RESULTS.md). Run python integration_check.py mcp with the MCP Python SDK installed to check the read-only symbol tool. The browser mode requires Node, the Playwright Python package and Microsoft Edge. It uses a disposable offline page with JavaScript disabled and the Chromium sandbox enabled.
