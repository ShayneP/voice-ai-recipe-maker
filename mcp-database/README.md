Food Inventory MCP (SQLite + SQLAlchemy)

This MCP server tracks foods you have on hand so an agent can plan recipes. It mirrors the structure of the Things/Locations example, but uses a single `foods` table with optional amounts and dates.

- Database file: `foods.db` in this folder
- Model: `Food(name, amount?, purchase_date?, expiration_date?)`

Exposed MCP tools:

- `add_food(name, amount?, purchase_date?, expiration_date?) -> {id,name,amount,purchase_date,expiration_date} | {error}`
- `update_food(name, amount?, purchase_date?, expiration_date?) -> {...} | {error}`
- `get_food(name) -> {...} | {error}`
- `list_foods(only_expired=False, expiring_within_days?: int) -> [{...}]`
- `delete_food(name) -> str`
- `search_foods(query, mode="smart", match_all_tokens=False, limit=25, include_scores=False) -> [{...}] | {error}`

Search notes

- `search_foods` modes:
  - `exact`: exact name match
  - `contains`: case-insensitive substring match on any/all tokens
  - `fuzzy`: fuzzy string similarity over all items
  - `smart` (default): token-based contains prefilter + fuzzy ranking
- `match_all_tokens=True` requires all tokens from the query to appear in the name for tokenized modes.
- Example: searching for `skim milk` will still find `milk` in `smart`/`fuzzy`/`contains` modes.

Notes

- Dates use ISO `YYYY-MM-DD` format.
- Food names are unique.
- `list_foods` can filter for already expired items or those expiring within N days.

Run locally

1. Install deps (from this directory): `uv pip install -e .` (or your preferred tool)
2. Start the server: `python app.py`
3. Use your MCP client to call the tools above.
