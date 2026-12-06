import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ui  # noqa: E402


def test_bars_highlight_only_the_leader():
    html = ui.bars([("Response A", 3), ("Response B", 1), ("Tie", 0)])
    assert html.count("bar lead") == 1
    assert "75%" in html


def test_bars_with_no_data_do_not_crash():
    assert "bar lead" not in ui.bars([("A", 0), ("B", 0)])


def test_progress_is_clamped_and_text_is_escaped():
    assert "width:100%" in ui.progress("x", "1", 5)
    assert "&lt;b&gt;" in ui.progress("<b>", "1", 0.5)


def test_people_initials_and_share():
    html = ui.people([("Ana Lopez", 3), ("Ben", 1)])
    assert "AL" in html and "75%" in html
