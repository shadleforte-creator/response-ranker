"""SQLite storage for rankings. No Streamlit code lives here."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import json

import pandas as pd

from models import Ranking, item_key

DEFAULT_DB_PATH = Path(os.environ.get("RANKER_DB", Path(__file__).parent / "ranker.db"))

_SCHEMA = """
CREATE TABLE IF NOT EXISTS rankings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    prompt TEXT NOT NULL,
    response_a TEXT NOT NULL,
    response_b TEXT NOT NULL,
    winner TEXT NOT NULL CHECK (winner IN ('A', 'B', 'Tie')),
    rationale TEXT NOT NULL,
    reviewer TEXT NOT NULL DEFAULT 'Reviewer 1',
    item_key TEXT NOT NULL DEFAULT '',
    scores_a TEXT,
    scores_b TEXT
);
"""

# Columns added in v2. Older databases get them on first open.
_NEW_COLUMNS = {
    "reviewer": "TEXT NOT NULL DEFAULT 'Reviewer 1'",
    "item_key": "TEXT NOT NULL DEFAULT ''",
    "scores_a": "TEXT",
    "scores_b": "TEXT",
}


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
    """Create the table if it does not exist yet, and upgrade an older one."""
    with _connect(db_path) as conn:
        conn.execute(_SCHEMA)
        have = {row[1] for row in conn.execute("PRAGMA table_info(rankings)")}
        for name, definition in _NEW_COLUMNS.items():
            if name not in have:
                conn.execute(f"ALTER TABLE rankings ADD COLUMN {name} {definition}")
        for row_id, prompt, a, b in conn.execute(
            "SELECT id, prompt, response_a, response_b FROM rankings WHERE item_key = ''"
        ).fetchall():
            conn.execute("UPDATE rankings SET item_key = ? WHERE id = ?", (item_key(prompt, a, b), row_id))


def add_ranking(ranking: Ranking, db_path: Path | str = DEFAULT_DB_PATH) -> int:
    """Insert a ranking and return its new id."""
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO rankings (created_at, prompt, response_a, response_b, winner, rationale, "
            "reviewer, item_key, scores_a, scores_b) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                ranking.created_at,
                ranking.prompt.strip(),
                ranking.response_a.strip(),
                ranking.response_b.strip(),
                ranking.winner,
                ranking.rationale.strip(),
                ranking.reviewer.strip(),
                item_key(ranking.prompt, ranking.response_a, ranking.response_b),
                json.dumps(ranking.scores_a) if ranking.scores_a else None,
                json.dumps(ranking.scores_b) if ranking.scores_b else None,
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
    query = (
        "SELECT id, created_at, reviewer, prompt, response_a, response_b, winner, rationale, scores_a, scores_b "
        "FROM rankings"
    )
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
        df = pd.read_sql_query(query, conn, params=params)
    for side in ("a", "b"):
        df[f"rubric_{side}"] = df[f"scores_{side}"].apply(_average_score)
    return df.drop(columns=["scores_a", "scores_b"])


def _average_score(raw: str | None) -> float | None:
    """Mean of the rubric scores stored as JSON, or None when the rubric was not used."""
    if not isinstance(raw, str) or not raw:
        return None
    values = list(json.loads(raw).values())
    return round(sum(values) / len(values), 1) if values else None


def pending_items(reviewer: str, db_path: Path | str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Comparisons this reviewer has not judged yet. The earlier winner is left out, so the review stays blind."""
    init_db(db_path)
    with _connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT id, item_key, reviewer, prompt, response_a, response_b FROM rankings ORDER BY id", conn
        )
    if df.empty:
        return df
    mine = set(df.loc[df["reviewer"].str.lower() == reviewer.strip().lower(), "item_key"])
    todo = df[~df["item_key"].isin(mine)].drop_duplicates("item_key")
    return todo[["item_key", "prompt", "response_a", "response_b"]].reset_index(drop=True)


def paired_judgements(db_path: Path | str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """One row per comparison judged by two or more reviewers: the first two reviewers and their winners."""
    init_db(db_path)
    with _connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT id, item_key, reviewer, prompt, winner FROM rankings ORDER BY id", conn
        )
    rows = []
    for key, group in df.groupby("item_key", sort=False):
        latest = group.drop_duplicates("reviewer", keep="last").sort_values("id")
        if len(latest) >= 2:
            first, second = latest.iloc[0], latest.iloc[1]
            rows.append(
                {
                    "prompt": first["prompt"],
                    "reviewer_1": first["reviewer"],
                    "winner_1": first["winner"],
                    "reviewer_2": second["reviewer"],
                    "winner_2": second["winner"],
                }
            )
    return pd.DataFrame(rows, columns=["prompt", "reviewer_1", "winner_1", "reviewer_2", "winner_2"])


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


def reviewer_counts(db_path: Path | str = DEFAULT_DB_PATH) -> list[tuple[str, int]]:
    """How many judgements each reviewer has made, busiest first."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT reviewer, COUNT(*) AS n FROM rankings GROUP BY reviewer ORDER BY n DESC, reviewer"
        ).fetchall()
    return [(name, int(n)) for name, n in rows]
