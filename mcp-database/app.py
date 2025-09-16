from datetime import date
import re
from difflib import SequenceMatcher
from typing import Optional

from fastmcp import FastMCP
from sqlalchemy.exc import IntegrityError

from db import (
    init_db,
    get_session,
    get_food_by_name,
    search_candidates_by_tokens,
    Food,
)


mcp = FastMCP("Food Inventory MCP")


init_db()


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise ValueError("Dates must be in YYYY-MM-DD format") from e


@mcp.tool
def add_food(
    name: str,
    amount: Optional[str] = None,
    purchase_date: Optional[str] = None,
    expiration_date: Optional[str] = None,
) -> dict:
    """Add a food item with optional amount and dates.

    Dates must be in YYYY-MM-DD format if provided.
    """
    session = get_session()
    try:
        if not name or not name.strip():
            return {"error": "Food name cannot be empty"}
        food = Food(
            name=name.strip(),
            amount=(amount.strip() if amount and amount.strip() else None),
            purchase_date=_parse_date(purchase_date),
            expiration_date=_parse_date(expiration_date),
        )
        session.add(food)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            return {"error": f"Food '{name}' already exists"}
        session.refresh(food)
        return food.to_dict()
    except ValueError as ve:
        session.rollback()
        return {"error": str(ve)}
    finally:
        session.close()


@mcp.tool
def update_food(
    name: str,
    amount: Optional[str] = None,
    purchase_date: Optional[str] = None,
    expiration_date: Optional[str] = None,
) -> dict:
    """Update fields for an existing food. Only provided fields are changed."""
    session = get_session()
    try:
        food = get_food_by_name(session, name)
        if not food:
            return {"error": f"Food '{name}' not found"}
        if amount is not None:
            food.amount = amount.strip() if amount and amount.strip() else None
        if purchase_date is not None:
            try:
                food.purchase_date = _parse_date(purchase_date)
            except ValueError as ve:
                return {"error": str(ve)}
        if expiration_date is not None:
            try:
                food.expiration_date = _parse_date(expiration_date)
            except ValueError as ve:
                return {"error": str(ve)}
        session.commit()
        session.refresh(food)
        return food.to_dict()
    finally:
        session.close()


@mcp.tool
def get_food(name: str) -> dict:
    session = get_session()
    try:
        food = get_food_by_name(session, name)
        if not food:
            return {"error": f"Food '{name}' not found"}
        return food.to_dict()
    finally:
        session.close()


@mcp.tool
def list_foods(
    only_expired: bool = False,
    expiring_within_days: Optional[int] = None,
) -> list:
    """List foods, optionally filtering by expiration.

    - only_expired: when True, returns items with expiration_date < today.
    - expiring_within_days: when provided, returns items with expiration_date between today and today+N days (inclusive).
    """
    session = get_session()
    try:
        q = session.query(Food)
        today = date.today()
        if only_expired:
            q = q.filter(Food.expiration_date.is_not(None)).filter(Food.expiration_date < today)
        elif expiring_within_days is not None:
            target = date.fromordinal(today.toordinal() + max(0, int(expiring_within_days)))
            q = (
                q.filter(Food.expiration_date.is_not(None))
                 .filter(Food.expiration_date >= today)
                 .filter(Food.expiration_date <= target)
            )
        # Order by soonest expiration first; items without expiration go last
        rows = q.order_by(Food.expiration_date.is_(None), Food.expiration_date, Food.name).all()
        return [f.to_dict() for f in rows]
    finally:
        session.close()


@mcp.tool
def delete_food(name: str) -> str:
    session = get_session()
    try:
        food = get_food_by_name(session, name)
        if not food:
            return f"Food '{name}' not found"
        session.delete(food)
        session.commit()
        return f"Deleted food '{name}'"
    finally:
        session.close()


def _tokenize(text: str) -> list[str]:
    # Alphanumeric tokens, lowercase
    return [t for t in re.findall(r"[\w]+", text.lower()) if t]


def _score_match(query: str, name: str, tokens: list[str]) -> float:
    q_cf = query.lower()
    n_cf = name.lower()
    ratio = SequenceMatcher(None, q_cf, n_cf).ratio()
    if tokens:
        hits = sum(1 for t in tokens if t in n_cf)
        token_recall = hits / max(1, len(tokens))
    else:
        token_recall = 0.0
    contains_bonus = 0.1 if (q_cf in n_cf or n_cf in q_cf) else 0.0
    # Blend fuzzy and token recall, with small bonus for substring relations
    return 0.6 * ratio + 0.4 * token_recall + contains_bonus


@mcp.tool
def search_foods(
    query: str,
    mode: str = "smart",
    match_all_tokens: bool = False,
    limit: int = 25,
    include_scores: bool = False,
) -> list:
    """Search foods by name with multiple modes.

    - mode:
        - "exact": case-sensitive exact name match
        - "contains": case-insensitive substring match on any token
        - "fuzzy": fuzzy match and rank results
        - "smart": token-based SQL prefilter + fuzzy ranking (default)
    - match_all_tokens: when True with tokenized modes, require all tokens to match
    - limit: maximum results to return
    - include_scores: when True, include a 'match_score' field in results
    """
    if not query or not query.strip():
        return {"error": "Query cannot be empty"}
    limit = max(1, min(int(limit), 100))

    session = get_session()
    try:
        q_str = query.strip()
        if mode == "exact":
            food = get_food_by_name(session, q_str)
            return [food.to_dict()] if food else []

        tokens = _tokenize(q_str)

        if mode == "contains":
            candidates = search_candidates_by_tokens(session, tokens, match_all_tokens=match_all_tokens)
            scored = [
                (f, 1.0 if any(t in f.name.lower() for t in tokens) else 0.5)
                for f in candidates
            ]
        elif mode == "fuzzy":
            candidates = session.query(Food).order_by(Food.name).all()
            scored = [(f, _score_match(q_str, f.name, tokens)) for f in candidates]
        else:  # smart
            candidates = search_candidates_by_tokens(session, tokens, match_all_tokens=match_all_tokens)
            scored = [(f, _score_match(q_str, f.name, tokens)) for f in candidates]

        # Apply a conservative threshold for fuzzy modes to avoid noise
        if mode in ("fuzzy", "smart"):
            scored = [(f, s) for (f, s) in scored if s >= 0.35]

        scored.sort(key=lambda fs: (-fs[1], fs[0].name.lower()))
        results = []
        for f, s in scored[:limit]:
            data = f.to_dict()
            if include_scores:
                data["match_score"] = round(float(s), 4)
            results.append(data)
        return results
    finally:
        session.close()


if __name__ == "__main__":
    mcp.run(transport="http")
