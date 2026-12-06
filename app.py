"""Response Ranker: a small human evaluation tool for comparing two AI responses."""

from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st

import agreement
import storage
import ui
from models import DEFAULT_REVIEWER, MIN_RATIONALE_CHARS, RUBRIC, Ranking, validate

ROOT = Path(__file__).parent
CHOICES = {"A is better": "A", "B is better": "B", "Tie": "Tie"}
FORM_KEYS = ("prompt", "resp_a", "resp_b", "choice", "rationale")
NEW_ITEM = "Start a new comparison"
LOGO_SVG = (
    "<svg width='34' height='34' viewBox='0 0 32 32' fill='none' xmlns='http://www.w3.org/2000/svg'>"
    "<defs><linearGradient id='lg' x1='16' y1='6' x2='30' y2='26' gradientUnits='userSpaceOnUse'>"
    "<stop stop-color='#B7D61E'/><stop offset='1' stop-color='#6F8F00'/></linearGradient></defs>"
    "<rect x='3.5' y='7' width='11' height='18' rx='3' stroke='#101012' stroke-width='1.7'/>"
    "<rect x='17.5' y='7' width='11' height='18' rx='3' stroke='url(#lg)' stroke-width='1.7'/>"
    "<path d='M20.8 16.4l2.1 2.1 3.6-4.2' stroke='url(#lg)' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/>"
    "<path d='M7 13h4M7 16.5h3' stroke='#55555C' stroke-width='1.6' stroke-linecap='round'/>"
    "</svg>"
)


def page_head(title: str, sub: str) -> None:
    """Large light heading for a page, like a dashboard overview."""
    st.markdown(
        f"<h2 class='page-h'>{title}</h2><p class='page-sub'>{sub}</p>",
        unsafe_allow_html=True,
    )


def load_css() -> None:
    """Inject the custom stylesheet."""
    css = (ROOT / "styles.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def reset_form() -> None:
    """Clear the form. Used as a button callback so it runs before widgets redraw."""
    for key in FORM_KEYS:
        st.session_state[key] = None if key == "choice" else ""
    st.session_state["saved"] = None
    st.session_state["pick"] = NEW_ITEM
    st.session_state["use_rubric"] = False
    for side in ("a", "b"):
        for criterion in RUBRIC:
            st.session_state[f"score_{side}_{criterion}"] = 3


def load_pending(options: dict[str, dict]) -> None:
    """Callback: fill the form with a comparison another reviewer already judged (their winner stays hidden)."""
    item = options.get(st.session_state.get("pick"))
    if item is None:
        return
    st.session_state["prompt"] = item["prompt"]
    st.session_state["resp_a"] = item["response_a"]
    st.session_state["resp_b"] = item["response_b"]
    st.session_state["choice"] = None
    st.session_state["rationale"] = ""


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

    page_head("Evaluate", "Compare two responses, choose the better one and say why.")
    with st.container(key="cell_who"):
        col_who, col_pick = st.columns([1, 2], gap="medium")
        with col_who:
            st.text_input("Reviewer", key="reviewer")
        pending = storage.pending_items(st.session_state.get("reviewer", ""), db_path=db_path())
        options = {
            f"{row.prompt[:70].strip()}{'...' if len(row.prompt) > 70 else ''}  ({row.item_key[:4]})": row._asdict()
            for row in pending.itertuples(index=False)
        }
        with col_pick:
            st.selectbox(
                "Review an existing comparison",
                [NEW_ITEM, *options.keys()],
                key="pick",
                on_change=load_pending,
                args=(options,),
                help="Shows comparisons other reviewers judged. Their choice stays hidden.",
            )

    with st.container(key="cell_prompt"):
        st.text_area("Prompt", key="prompt", height=100, placeholder="The prompt both models were given")

    with st.container(key="cell_resp"):
        col_a, col_b = st.columns(2, gap="large")
        with col_a:
            st.text_area("Response A", key="resp_a", height=240)
        with col_b:
            st.text_area("Response B", key="resp_b", height=240)

    with st.container(key="cell_judge"):
        st.segmented_control(
            "Which response is better?",
            options=list(CHOICES.keys()),
            selection_mode="single",
            key="choice",
        )
        use_rubric = st.toggle("Score each response on the rubric", key="use_rubric")
        if use_rubric:
            score_a, score_b = st.columns(2, gap="large")
            for side, col in (("a", score_a), ("b", score_b)):
                with col:
                    for criterion in RUBRIC:
                        st.slider(f"{criterion} ({side.upper()})", 1, 5, 3, key=f"score_{side}_{criterion}")

    with st.container(key="cell_note"):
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
            st.session_state.get("reviewer", ""),
        )

    with st.container(key="cell_foot"):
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
            reviewer=st.session_state["reviewer"].strip(),
            scores_a={c: st.session_state[f"score_a_{c}"] for c in RUBRIC} if use_rubric else None,
            scores_b={c: st.session_state[f"score_b_{c}"] for c in RUBRIC} if use_rubric else None,
        )
        ranking.id = storage.add_ranking(ranking, db_path=db_path())
        st.session_state["saved"] = ranking
        st.rerun()


def render_summary(ranking: Ranking) -> None:
    """Show the result of a saved ranking."""
    page_head("Saved", "Your judgement is in the history.")
    with st.container(key="cell_summary"):
        st.markdown(
            f"<span class='pill'>Saved</span> &nbsp; Ranking #{ranking.id} by {ranking.reviewer}", unsafe_allow_html=True
        )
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
    page_head("History", "Search, filter, clean up and export every judgement.")
    with st.container(key="cell_search"):
        col_search, col_filter = st.columns([3, 1], gap="medium")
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
            "reviewer": "Reviewer",
            "rubric_a": "Rubric A",
            "rubric_b": "Rubric B",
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

    st.container(key="cell_gap")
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
    """Totals, a bar chart, who reviewed what, and how well reviewers agree."""
    page_head("Stats", "How the judgements are splitting, and whether reviewers agree.")
    counts = storage.winner_counts(db_path=db_path())
    total = sum(counts.values())
    people = storage.reviewer_counts(db_path=db_path())

    def share(n: int) -> str:
        return f"{n / total:.0%} of all judgements" if total else "No judgements yet"

    st.markdown(
        ui.cells(
            [
                ("Total judgements", str(total), f"{len(people)} reviewer{'s' if len(people) != 1 else ''}"),
                ("A wins", str(counts["A"]), share(counts["A"])),
                ("B wins", str(counts["B"]), share(counts["B"])),
                ("Ties", str(counts["Tie"]), share(counts["Tie"])),
            ]
        ),
        unsafe_allow_html=True,
    )

    if not total:
        st.markdown("<p class='helper' style='margin-top:1.4rem'>Charts appear after your first ranking.</p>", unsafe_allow_html=True)
        return

    left, right = st.columns([1.6, 1], gap="large")
    with left:
        with st.container(key="cell_chart"):
            st.markdown("<p class='eyebrow'>Winners</p>", unsafe_allow_html=True)
            st.markdown(
                ui.bars([("Response A", counts["A"]), ("Response B", counts["B"]), ("Tie", counts["Tie"])]),
                unsafe_allow_html=True,
            )
    with right:
        with st.container(key="cell_side"):
            st.markdown("<p class='eyebrow'>Reviewers</p>", unsafe_allow_html=True)
            st.markdown(ui.people(people), unsafe_allow_html=True)
            render_agreement()

    pairs = storage.paired_judgements(db_path=db_path())
    disagree = pairs[pairs["winner_1"] != pairs["winner_2"]]
    if not disagree.empty:
        with st.container(key="cell_disagree"):
            st.markdown("<p class='eyebrow'>Where reviewers disagree</p>", unsafe_allow_html=True)
            st.dataframe(
                disagree.rename(columns={"prompt": "Prompt", "reviewer_1": "Reviewer 1", "winner_1": "Picked by 1",
                                         "reviewer_2": "Reviewer 2", "winner_2": "Picked by 2"}),
                hide_index=True, width="stretch",
            )


def render_agreement() -> None:
    """How often two reviewers pick the same winner, corrected for chance."""
    st.markdown("<p class='eyebrow gap'>Reviewer agreement</p>", unsafe_allow_html=True)
    pairs = storage.paired_judgements(db_path=db_path())
    if pairs.empty:
        st.markdown(
            "<p class='helper'>Needs a comparison judged by two reviewers. Change the reviewer name on the Evaluate "
            "tab, pick a comparison under Review an existing comparison, and submit your own judgement.</p>",
            unsafe_allow_html=True,
        )
        return
    first, second = pairs["winner_1"].tolist(), pairs["winner_2"].tolist()
    agree = agreement.percent_agreement(first, second)
    kappa = agreement.cohens_kappa(first, second)
    st.markdown(
        ui.progress("Agree on the winner", f"{agree:.0%}", agree)
        + ui.progress(
            "Cohen's kappa",
            "n/a" if kappa is None else f"{kappa:.2f} ({agreement.kappa_label(kappa)})",
            0 if kappa is None else kappa,
        ),
        unsafe_allow_html=True,
    )
    note = f"{len(pairs)} comparison{'s' if len(pairs) != 1 else ''} judged by two reviewers."
    if len(pairs) < 10:
        note += " Fewer than 10, so treat these numbers as rough."
    st.markdown(f"<p class='helper'>{note}</p>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="Response Ranker", page_icon=":material/compare_arrows:", layout="wide")
    load_css()
    storage.init_db(db_path())
    st.session_state.setdefault("reviewer", DEFAULT_REVIEWER)
    st.session_state.setdefault("pick", NEW_ITEM)

    with st.container(key="frame"):
        st.markdown(
            f"<div class='brand-row'>{LOGO_SVG}<div class='brand-name'>Response Ranker</div>"
            "<span class='brand-tag'>Human evaluation</span></div>",
            unsafe_allow_html=True,
        )
        tab_eval, tab_history, tab_stats = st.tabs(["Evaluate", "History", "Stats"])
        with tab_eval:
            render_evaluate()
        with tab_history:
            render_history()
        with tab_stats:
            render_stats()


if __name__ == "__main__":
    main()
