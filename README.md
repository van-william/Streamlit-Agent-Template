# Streamlit Multi-Agent Template

A lightweight template that demonstrates how to pair multiple domain-specific agents with Tavily search, optional LLMs, and a “next steps” lead form. It is designed to be copied, renamed, and customized for either internal demos or external launches. The `reference/streamlit` folder remains as an archived reference; the active template files live at the repo root.

## What’s Inside
- Multi-agent chat with quick-switch buttons and per-agent prompts/domains
- Tavily search + optional Anthropic/OpenAI for synthesis and streaming
- Local markdown reference packs for each agent (`agent_one_references/`, `agent_two_references/`, etc.)
- “Next Steps” contact panel with optional email + DB persistence
- Authentication disabled by default for easier sharing (can be re-enabled)

## Quick Start
1) Copy the sample environment:  
   `cp env.example .env`

2) Install deps:  
   `pip install -r requirements.txt`

3) Run the app:  
   `streamlit run app.py`

4) Open `http://localhost:8501` and start chatting (no password required).

## Environment Variables
The easiest path is to start from `env.example`. Key variables:

- `TAVILY_API_KEY` (required): enables live search.
- `ANTHROPIC_API_KEY` (optional): Claude for streaming answers + follow-ups.
- `OPENAI_API_KEY` (optional): Whisper + OpenAI chat fallback.
- `RESEND_API_KEY`, `RESEND_TO`, `RESEND_FROM` (optional): email notifications from the Next Steps form.
- `DB_CONN` (optional): Postgres connection string; enables persistence + feedback.
- `ENABLE_AUTH` and `APP_PASSWORD` (optional): turn auth back on when you’re ready. Default is off for templating.

## Agents and Reference Packs
Agents are defined in `app.py` (UI) and `agent_core.py` (headless/tests). Each agent can pull from:

- **Live search domains** (`include_domains`)
- **Local reference folder** (`local_refs_dir` → e.g., `agent_one_references/`, `agent_two_references/`)
- **System prompt + quick questions**

How to add or rename an agent:
1) Add or rename a folder under `*_references/` (repo root) with your markdown briefs. Each `.md` file becomes a section in the agent’s context.
2) Update the `AGENTS` dict in both `app.py` and `agent_core.py` with the new `id`, `name`, `icon`, `include_domains`, `system_prompt`, and `local_refs_dir`.
3) Update this README’s agent list (or your own docs) to keep names in sync.

Current example agents (swap with your own):
- **Advisor Generalist** (`agent_one_references/`)
- **Product Guide** (`agent_two_references/`)
- **Research Scout** (search-only)

## Additional Pages / Sections
- The template ships with two views: `Chat` and `Next Steps` (lead form + resources).
- To add more content without changing routing, extend the sidebar toggle or add new sections in `app.py`.
- For true multi-page Streamlit, create a `pages/` folder and add `pages/<your_page>.py`; the shared utilities in `agent_core.py` stay reusable.

## Optional Integrations
- **Email**: Resend is wired; set `RESEND_*` vars to enable.
- **Persistence**: Provide `DB_CONN` and install `psycopg2` to record chats, sources, feedback, and leads.
- **Voice**: Whisper input is scaffolded but commented out; supply `OPENAI_API_KEY` and re-enable the block.

## Testing and Dev Notes
- Headless agent logic lives in `agent_core.py`; run `pytest` to cover it (`tests/` has smoke + feature tests).
- CSS tweaks: `get_custom_css` in `app.py`.
- Authentication: disabled by default. Set `ENABLE_AUTH=true` and `APP_PASSWORD` to require a password again.

## Next Steps to Make It Yours
- Swap in your domains, prompts, and markdown reference packs.
- Replace icons/colors per agent for visual distinction.
- Wire your own email/SaaS webhook into `send_lead_notification`.
- Add analytics or usage logging before sharing widely.
