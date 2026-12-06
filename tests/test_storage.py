import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import Ranking, validate  # noqa: E402
import storage  # noqa: E402


def _sample(winner: str = "A", prompt: str = "Explain DNS") -> Ranking:
    return Ranking(
        prompt=prompt,
        response_a="DNS maps names to IPs.",
        response_b="DNS is a thing.",
        winner=winner,  # type: ignore[arg-type]
        rationale="A is clearer and more precise.",
    )


def test_add_and_list(tmp_path):
    db = tmp_path / "t.db"
    new_id = storage.add_ranking(_sample(), db)
    df = storage.list_rankings(db)
    assert new_id == 1
    assert len(df) == 1
    assert df.iloc[0]["winner"] == "A"


def test_filter_by_winner_and_search(tmp_path):
    db = tmp_path / "t.db"
    storage.add_ranking(_sample("A", "Explain DNS"), db)
    storage.add_ranking(_sample("B", "Write a haiku"), db)
    assert len(storage.list_rankings(db, winner="B")) == 1
    assert len(storage.list_rankings(db, search="haiku")) == 1
    assert len(storage.list_rankings(db, search="nothing here")) == 0


def test_winner_counts(tmp_path):
    db = tmp_path / "t.db"
    for w in ("A", "A", "Tie"):
        storage.add_ranking(_sample(w), db)
    assert storage.winner_counts(db) == {"A": 2, "B": 0, "Tie": 1}


def test_validate_catches_problems():
    assert validate("p", "a", "b", "A", "x" * 20) == []
    problems = validate("", "", "", None, "short")
    assert len(problems) == 5


def test_delete_and_clear(tmp_path):
    from models import Ranking

    db = tmp_path / "t.db"
    ids = [
        storage.add_ranking(Ranking(prompt=f"p{i}", response_a="a", response_b="b", winner="A", rationale="because reasons here"), db_path=db)
        for i in range(3)
    ]
    assert storage.delete_rankings(ids[:2], db_path=db) == 2
    assert len(storage.list_rankings(db_path=db)) == 1
    assert storage.clear_all(db_path=db) == 1


def test_reviewer_scores_and_pending(tmp_path):
    db = tmp_path / "t.db"
    first = _sample("A")
    first.reviewer = "Ana"
    first.scores_a = {"Accuracy": 5, "Completeness": 4, "Clarity": 3}
    storage.add_ranking(first, db)
    df = storage.list_rankings(db)
    assert df.iloc[0]["reviewer"] == "Ana"
    assert df.iloc[0]["rubric_a"] == 4.0
    assert len(storage.pending_items("Ana", db)) == 0
    assert len(storage.pending_items("Ben", db)) == 1


def test_paired_judgements(tmp_path):
    db = tmp_path / "t.db"
    for reviewer, winner in (("Ana", "A"), ("Ben", "B")):
        ranking = _sample(winner)
        ranking.reviewer = reviewer
        storage.add_ranking(ranking, db)
    pairs = storage.paired_judgements(db)
    assert len(pairs) == 1
    assert (pairs.iloc[0]["winner_1"], pairs.iloc[0]["winner_2"]) == ("A", "B")


def test_old_database_is_upgraded(tmp_path):
    import sqlite3

    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE rankings (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, prompt TEXT NOT NULL, "
        "response_a TEXT NOT NULL, response_b TEXT NOT NULL, winner TEXT NOT NULL, rationale TEXT NOT NULL)"
    )
    conn.execute("INSERT INTO rankings VALUES (1, '2026-01-01 10:00', 'p', 'a', 'b', 'A', 'because reasons here')")
    conn.commit()
    conn.close()
    df = storage.list_rankings(db)
    assert df.iloc[0]["reviewer"] == "Reviewer 1"


def test_mixed_rows_with_and_without_scores(tmp_path):
    db = tmp_path / "t.db"
    plain = _sample("A", "no rubric")
    scored = _sample("B", "with rubric")
    scored.scores_b = {"Accuracy": 2, "Completeness": 2, "Clarity": 5}
    storage.add_ranking(plain, db)
    storage.add_ranking(scored, db)
    df = storage.list_rankings(db)
    assert df["rubric_b"].tolist() == [3.0, None] or df["rubric_b"].isna().sum() == 1
