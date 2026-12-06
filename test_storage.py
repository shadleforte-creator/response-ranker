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
