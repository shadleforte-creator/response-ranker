"""SQLite storage for rankings. No Streamlit code lives here."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pandas as pd

from models import Ranking

DEFAULT_DB_PATH = Path(os.environ.get("RANKER_DB", Path(__file__).parent / "ranker.db"))

_SCHEMA = """
CREATE TABLE IF NOT EXISTS rankings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    prompt TEXT NOT NULL,
    response_a TEXT NOT NULL,
    response_b TEXT NOT NULL,
    winner TEXT NOT NULL CHECK (winner IN ('A', 'B', 'Tie')),
    rationale TEXT NOT NULL
);
"""


@contextmanager
def _connect(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, always close."""
    conn = sqlite3.connect(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create the table if it does not exist yet."""
    with _connect(db_path) as conn:
        conn.execute(_SCHEMA)


def add_ranking(ranking: Ranking, db_path: Path | str = DEFAULT_DB_PATH) -> int:
    """Insert a ranking and return its new id."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO rankings (created_at, prompt, response_a, response_b, winner, rationale) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                ranking.created_at,
                ranking.prompt.strip(),
                ranking.response_a.strip(),
                ranking.response_b.strip(),
                ranking.winner,
                ranking.rationale.strip(),
            ),
        )
        return int(cur.lastrowid)


def list_rankings(
    db_path: Path | str = DEFAULT_DB_PATH,
    winner: str | None = None,
    search: str = "",
) -> pd.DataFrame:
    """Return rankings, newest first. Optionally filter by winner and search text."""
    init_db(db_path)
    query = "SELECT id, created_at, prompt, response_a, response_b, winner, rationale FROM rankings"
    clauses: list[str] = []
    params: list[str] = []
    if winner in ("A", "B", "Tie"):
        clauses.append("winner = ?")
        params.append(winner)
    if search.strip():
        clauses.append("(prompt LIKE ? OR rationale LIKE ? OR response_a LIKE ? OR response_b LIKE ?)")
        params.extend([f"%{search.strip()}%"] * 4)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id DESC"
    with _connect(db_path) as conn:
        return pd.read_sql_query(query, conn, params=params)


def winner_counts(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, int]:
    """Return how many times A, B and Tie won."""
    init_db(db_path)
    counts = {"A": 0, "B": 0, "Tie": 0}
    with _connect(db_path) as conn:
        for winner, n in conn.execute("SELECT winner, COUNT(*) FROM rankings GROUP BY winner"):
            counts[winner] = int(n)
    return counts


def delete_rankings(ids: list[int], db_path: Path | str = DEFAULT_DB_PATH) -> int:
    """Delete the given rows. Returns how many were removed."""
    if not ids:
        return 0
    init_db(db_path)
    marks = ",".join("?" for _ in ids)
    with _connect(db_path) as conn:
        return conn.execute(f"DELETE FROM rankings WHERE id IN ({marks})", [int(i) for i in ids]).rowcount


def clear_all(db_path: Path | str = DEFAULT_DB_PATH) -> int:
    """Delete every saved ranking. Returns how many were removed."""
    init_db(db_path)
    with _connect(db_path) as conn:
        return conn.execute("DELETE FROM rankings").rowcount
