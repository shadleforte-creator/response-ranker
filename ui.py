"""Small HTML builders for the Stats page. No Streamlit calls here, so they are easy to test."""

from __future__ import annotations

from html import escape


def cells(items: list[tuple[str, str, str]]) -> str:
    """A row of stat cells: label, big number, small note."""
    body = "".join(
        f"<div class='cell'><p class='cell-label'>{escape(label)}</p><p class='cell-num'>{escape(value)}</p>"
        f"<p class='cell-note'>{escape(note)}</p></div>"
        for label, value, note in items
    )
    return f"<div class='cells'>{body}</div>"


def bars(items: list[tuple[str, int]], unit: str = "judgements") -> str:
    """Vertical bars. The tallest one is highlighted and gets a small tooltip card."""
    total = sum(count for _, count in items)
    top = max((count for _, count in items), default=0)
    columns = []
    for label, count in items:
        height = 28 + round(190 * count / top) if top else 28
        leader = top > 0 and count == top
        tip = ""
        if leader:
            share = f"{count / total:.0%}" if total else "0%"
            tip = f"<div class='tip'><b>{count}</b><span>{share}</span><em>{escape(unit)}</em></div>"
        columns.append(
            f"<div class='bar-col'><div class='bar{' lead' if leader else ''}' style='height:{height}px'>{tip}</div>"
            f"<p class='bar-label'>{escape(label)}</p></div>"
        )
    return f"<div class='bars'>{''.join(columns)}</div>"


def progress(label: str, value_text: str, fraction: float) -> str:
    """A labelled progress bar. fraction is clamped to 0..1."""
    pct = round(max(0.0, min(1.0, fraction)) * 100)
    return (
        f"<div class='prog'><div class='prog-top'><span>{escape(label)}</span><b>{escape(value_text)}</b></div>"
        f"<div class='prog-track'><div class='prog-fill' style='width:{pct}%'></div></div></div>"
    )


def people(rows: list[tuple[str, int]]) -> str:
    """A list of reviewers with their judgement counts and share."""
    total = sum(count for _, count in rows)
    if not rows:
        return "<p class='helper'>No reviewers yet.</p>"
    items = []
    for name, count in rows:
        initials = "".join(part[0] for part in name.split()[:2]).upper() or "?"
        share = f"{count / total:.0%}" if total else "0%"
        items.append(
            f"<div class='person'><span class='avatar'>{escape(initials)}</span><span class='person-name'>{escape(name)}</span>"
            f"<b>{count}</b><span class='person-share'>{share}</span></div>"
        )
    return f"<div class='people'>{''.join(items)}</div>"
