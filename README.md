# Recipe Maker – Voice Agent + Food Inventory MCP

This repo combines a local MCP server for tracking your pantry items with a Python voice AI agent that can call those tools. Use it as a starting point for a recipe assistant that knows what food you have on hand.

## What’s Inside

- mcp-database: Minimal MCP server exposing food-inventory tools over HTTP, backed by SQLite via SQLAlchemy. Stores data in mcp-database/foods.db.
- recipe-agent: Python voice AI built on LiveKit Agents. It’s configured to discover and call MCP tools at http://localhost:8000/mcp.

## Prerequisites

- Python 3.10+
- uv (recommended) or pip
- OpenAI API key (for LLM/STT/TTS in the starter)
- LiveKit URL/API Key/Secret (for dev/production runs; console mode is also available)

## Quick Start

Run the MCP server (Terminal 1):

```bash
cd mcp-database
uv pip install -e .   # or: pip install -e .
python app.py         # serves MCP over HTTP at http://localhost:8000/mcp
```

Prepare and run the agent (Terminal 2):

```bash
cd recipe-agent
uv sync
cp .env.example .env.local
# Fill in LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, OPENAI_API_KEY

# One-time model downloads (VAD/turn detector)
uv run python src/agent.py download-files

# Talk to the agent in your terminal
uv run python src/agent.py console

# For frontend/telephony development
uv run python src/agent.py dev
```

Keep both processes running. The agent is configured in recipe-agent/src/agent.py to connect to the MCP server at http://localhost:8000/mcp.

## Food Inventory MCP

The MCP service manages a single foods table with optional amounts and dates. It exposes tools the agent can call:

- add_food: Add an item with optional amount, purchase_date, expiration_date (YYYY-MM-DD).
- update_food: Update any of the fields for an existing item.
- get_food: Fetch one item by exact name.
- list_foods: List all items, or only expired/expiring soon.
- delete_food: Remove an item by name.
- search_foods: Token/fuzzy search with smart ranking.

See mcp-database/README.md for details and usage notes.

## Data and Secrets

- Inventory data: mcp-database/foods.db (created on first run).
- Secrets: Put keys in recipe-agent/.env.local (never commit this file).

## Notes

- The agent currently includes a simple example tool and is wired to discover MCP tools; extend prompts/tools to build full recipe planning logic.
- For deployment and advanced usage, refer to recipe-agent/README.md (from the LiveKit Agents starter).

