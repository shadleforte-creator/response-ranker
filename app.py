"""Response Ranker: a small human evaluation tool for comparing two AI responses."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st

import storage
from models import MIN_RATIONALE_CHARS, Ranking, validate

ROOT = Path(__file__).parent
CHOICES = {"A is better": "A", "B is better": "B", "Tie": "Tie"}
FORM_KEYS = ("prompt", "resp_a", "resp_b", "choice", "rationale")


def load_css() -> None:
    """Inject the custom stylesheet."""
    css = (ROOT / "styles.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def reset_form() -> None:
    """Clear the form. Used as a button callback so it runs before widgets redraw."""
    for key in FORM_KEYS:
        st.session_state[key] = None if key == "choice" else ""
    st.session_state["saved"] = None


def winner_label(winner: str) -> str:
    """Human readable winner text."""
    return {"A": "Response A", "B": "Response B", "Tie": "Tie"}[winner]


def db_path() -> str | Path:
    """History database. Public deployments set PER_SESSION_HISTORY so each visitor gets a private one."""
    if os.environ.get("PER_SESSION_HISTORY"):
        if "db_file" not in st.session_state:
            st.session_state["db_file"] = str(Path(tempfile.gettempdir()) / f"rankings_{uuid.uuid4().hex}.db")
        return st.session_state["db_file"]
    return storage.DEFAULT_DB_PATH


def render_evaluate() -> None:
    """The main page: enter a comparison and save it."""
    saved: Ranking | None = st.session_state.get("saved")
    if saved is not None:
        render_summary(saved)
        return

    with st.container(border=True, key="tray"):
        st.text_area("Prompt", key="prompt", height=100, placeholder="The prompt both models were given")

        col_a, col_b = st.columns(2, gap="medium")
        with col_a:
            st.text_area("Response A", key="resp_a", height=240)
        with col_b:
            st.text_area("Response B", key="resp_b", height=240)

        st.segmented_control(
            "Which response is better?",
            options=list(CHOICES.keys()),
            selection_mode="single",
            key="choice",
        )

        st.text_area(
            "Rationale",
            key="rationale",
            height=110,
            placeholder="Explain your decision in a few sentences",
        )

        length = len(st.session_state.get("rationale", "").strip())
        chosen = CHOICES.get(st.session_state.get("choice") or "")
        problems = validate(
            st.session_state.get("prompt", ""),
            st.session_state.get("resp_a", ""),
            st.session_state.get("resp_b", ""),
            chosen,
            st.session_state.get("rationale", ""),
        )

        foot_left, foot_right = st.columns([4, 1.4], vertical_alignment="center")
        with foot_left:
            hint = problems[0] if problems else "Ready to submit."
            st.markdown(
                f"<p class='helper'>{length}/{MIN_RATIONALE_CHARS}+ characters &nbsp;&middot;&nbsp; {hint}</p>",
                unsafe_allow_html=True,
            )
        with foot_right:
            submit = st.button(
                "Submit ranking",
                type="primary",
                disabled=bool(problems),
                icon=":material/arrow_upward:",
            )

    if submit:
        ranking = Ranking(
            prompt=st.session_state["prompt"],
            response_a=st.session_state["resp_a"],
            response_b=st.session_state["resp_b"],
            winner=chosen,  # type: ignore[arg-type]
            rationale=st.session_state["rationale"],
        )
        ranking.id = storage.add_ranking(ranking, db_path=db_path())
        st.session_state["saved"] = ranking
        st.rerun()


def render_summary(ranking: Ranking) -> None:
    """Show the result of a saved ranking."""
    with st.container(border=True, key="tray"):
        st.markdown(f"<span class='pill'>Saved</span> &nbsp; Ranking #{ranking.id}", unsafe_allow_html=True)
        st.markdown("**Prompt**")
        st.text(ranking.prompt)
        st.markdown("**Winner**")
        st.write(winner_label(ranking.winner))
        st.markdown("**Rationale**")
        st.write(ranking.rationale)

    left, right, _ = st.columns([1.3, 1.3, 3])
    with left:
        st.button("New comparison", type="primary", on_click=reset_form, icon=":material/add:")
    with right:
        st.download_button(
            "Copy as text",
            data=(
                f"Prompt: {ranking.prompt}\nWinner: {winner_label(ranking.winner)}\n"
                f"Rationale: {ranking.rationale}\n"
            ),
            file_name=f"ranking_{ranking.id}.txt",
            icon=":material/download:",
        )


def render_history() -> None:
    """Past rankings with filter, search and CSV export."""
    col_search, col_filter = st.columns([3, 1])
    with col_search:
        search = st.text_input("Search", placeholder="Search prompts, responses and rationales")
    with col_filter:
        choice = st.selectbox("Winner", ["All", "A", "B", "Tie"])

    df = storage.list_rankings(winner=None if choice == "All" else choice, search=search, db_path=db_path())

    if df.empty:
        st.markdown("<p class='helper'>No rankings yet.</p>", unsafe_allow_html=True)
        return

    shown = df.rename(
        columns={
            "id": "ID",
            "created_at": "Date (UTC)",
            "prompt": "Prompt",
            "response_a": "Response A",
            "response_b": "Response B",
            "winner": "Winner",
            "rationale": "Rationale",
        }
    )
    event = st.dataframe(
        shown, hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row", key="history_table"
    )
    picked = [int(df.iloc[i]["id"]) for i in event.selection.rows]

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        if st.button(f"Delete selected ({len(picked)})", disabled=not picked, icon=":material/delete:", width="stretch"):
            storage.delete_rankings(picked, db_path=db_path())
            st.rerun()
    with col_b:
        with st.popover("Clear all", icon=":material/delete_sweep:", width="stretch"):
            st.markdown("This removes every saved ranking.")
            if st.button("Yes, clear everything", key="confirm_clear", width="stretch"):
                storage.clear_all(db_path=db_path())
                st.rerun()
    with col_c:
        st.download_button(
            "Export CSV",
            data=shown.to_csv(index=False).encode("utf-8"),
            file_name="rankings.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
    st.markdown("<p class='helper'>Tick rows in the first column to select them.</p>", unsafe_allow_html=True)


def render_stats() -> None:
    """Totals and a simple bar chart."""
    counts = storage.winner_counts(db_path=db_path())
    total = sum(counts.values())

    cols = st.columns(4)
    cols[0].metric("Total", total)
    cols[1].metric("A wins", counts["A"])
    cols[2].metric("B wins", counts["B"])
    cols[3].metric("Ties", counts["Tie"])

    if total:
        chart = pd.DataFrame({"Outcome": ["A", "B", "Tie"], "Count": [counts["A"], counts["B"], counts["Tie"]]})
        st.bar_chart(chart, x="Outcome", y="Count", color="#1B1B18", height=240, horizontal=True)
    else:
        st.markdown("<p class='helper'>Stats appear after your first ranking.</p>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="Response Ranker", page_icon=":material/compare_arrows:", layout="centered")
    load_css()
    storage.init_db(db_path())

    st.markdown("<div class='app-title'>Response Ranker</div>", unsafe_allow_html=True)
    st.markdown(
        "<p class='app-sub'>Compare two AI responses, pick the better one, and record why.</p>",
        unsafe_allow_html=True,
    )

    tab_eval, tab_history, tab_stats = st.tabs(
        [":material/edit_note: Evaluate", ":material/history: History", ":material/bar_chart: Stats"]
    )
    with tab_eval:
        render_evaluate()
    with tab_history:
        render_history()
    with tab_stats:
        render_stats()


if __name__ == "__main__":
    main()
