import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from agreement import cohens_kappa, kappa_label, percent_agreement  # noqa: E402


def test_perfect_agreement():
    labels = ["A", "B", "Tie", "A"]
    assert percent_agreement(labels, labels) == 1
    assert cohens_kappa(labels, labels) == pytest.approx(1)


def test_known_kappa_value():
    # 20 of 25 agree. Chance agreement is 0.56, so kappa = (0.8 - 0.56) / (1 - 0.56) = 0.545
    first = ["A"] * 20 + ["B"] * 5
    second = ["A"] * 15 + ["B"] * 5 + ["B"] * 5
    assert percent_agreement(first, second) == pytest.approx(0.8)
    assert cohens_kappa(first, second) == pytest.approx(0.545, abs=0.001)


def test_undefined_kappa_and_labels():
    assert cohens_kappa(["A", "A"], ["A", "A"]) is None
    assert kappa_label(0.7) == "substantial"
    assert kappa_label(-0.1) == "worse than chance"
