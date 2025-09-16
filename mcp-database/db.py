from __future__ import annotations

from pathlib import Path
from typing import Optional, List
from datetime import date

from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    UniqueConstraint,
    create_engine,
    select,
    or_,
    and_,
    func,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import declarative_base, sessionmaker, Session


DB_PATH = Path("./foods.db")


def _make_engine() -> Engine:
    url = f"sqlite:///{DB_PATH}"
    return create_engine(url, connect_args={"check_same_thread": False}, future=True)


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, future=True)
Base = declarative_base()


class Food(Base):
    __tablename__ = "foods"
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    amount = Column(String(255), nullable=True)
    purchase_date = Column(Date, nullable=True)
    expiration_date = Column(Date, nullable=True)

    __table_args__ = (
        UniqueConstraint("name", name="uq_food_name"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "amount": self.amount,
            "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
            "expiration_date": self.expiration_date.isoformat() if self.expiration_date else None,
        }


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()


def get_food_by_name(session: Session, name: str) -> Optional[Food]:
    return session.execute(select(Food).where(Food.name == name)).scalar_one_or_none()


def search_candidates_by_tokens(
    session: Session,
    tokens: List[str],
    match_all_tokens: bool = False,
) -> list[Food]:
    """Return candidate foods where the name contains any/all of the given tokens (case-insensitive).

    This is a broad prefilter to keep result sets small before applying fuzzy ranking in Python.
    When no tokens are provided, returns all foods.
    """
    q = session.query(Food)
    if not tokens:
        return q.order_by(Food.name).all()
    name_lower = func.lower(Food.name)
    conditions = [name_lower.like(f"%{t}%") for t in tokens if t]
    if not conditions:
        return q.order_by(Food.name).all()
    cond = and_(*conditions) if match_all_tokens else or_(*conditions)
    return q.filter(cond).order_by(Food.name).all()
