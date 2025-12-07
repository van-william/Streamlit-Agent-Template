# Template App Requirements (Placeholder)

Use this file to capture your own requirements. Suggested sections:

- Goal & scope: what problem this template should solve.
- Integrations: APIs, auth, data sources.
- Non-functional: performance, security, observability.
- Success metrics: how you’ll validate the app works.
- Testing: manual/automated checks before release.

Notes:
- App entrypoints: `app.py`, `agent_core.py`, reference packs under `*_references/`.
- Agents: Advisor Generalist, Product Guide, Research Scout (swap as needed).
- Auth: disabled by default; set `ENABLE_AUTH=true` and `APP_PASSWORD` to enable.
- Keys: Tavily required for search; Anthropic/OpenAI optional for LLM/Whisper.

