# Response Ranker

A small tool for comparing two AI responses side by side. You enter a prompt, paste two responses, pick the better one (or call it a tie) and write a short reason. Every judgement is saved, so you can search it, clean it up and export it.

Live app: https://response-ranker-2343.streamlit.app/

Version 2 adds rubric scoring, a second reviewer and an agreement score.

![Evaluate page](docs/evaluate.png)

![Stats and agreement](docs/stats.png)

## Why I built it

Teams that train and test language models rely on people to judge which of two answers is better. Those judgements are only useful if the reason is recorded next to the choice. This tool makes that quick: one screen, one choice, one rationale.

## What it does

- Compare two responses to the same prompt and choose A, B or Tie.
- Require a short rationale (at least a few words), so every vote has a reason.
- Optionally score each response from 1 to 5 on a rubric: accuracy, completeness and clarity.
- Record who made each judgement, so more than one reviewer can work on the same comparisons.
- Let a second reviewer judge a comparison without seeing the first reviewer's choice.
- Measure how well two reviewers agree, with percent agreement and Cohen's kappa.
- Save each judgement to a history that you can search and filter by winner.
- Delete selected rows, clear the whole history, or export everything to CSV.
- Show totals and a simple chart of how often A, B and ties win.

## How to use it

1. Open the **Evaluate** tab. Enter your reviewer name, a prompt, and paste Response A and Response B.
2. Choose the winner and write why. Turn on the rubric switch if you want to score each response. Press **Submit ranking**.
3. For a second opinion, change the reviewer name, then pick a saved comparison under **Review an existing comparison**. The first reviewer's choice stays hidden. Judge it and submit.
4. Open **History** to search, tick rows to delete them, or export a CSV.
5. Open **Stats** for the totals and, once two reviewers have judged the same comparisons, the agreement score.

### What the agreement score means

Percent agreement is the share of comparisons where both reviewers chose the same winner. It can look high just by luck, especially if one answer wins most of the time. Cohen's kappa corrects for that: 1 means perfect agreement, 0 means no better than guessing. With fewer than 10 comparisons the numbers are rough, and the app says so.

On the public site each visitor has a private history that disappears when they leave. Please do not enter private or sensitive text.

## How it is built

- Python and Streamlit for the interface.
- SQLite for storage, with all database code in `storage.py` and none in the interface.
- Input checks in `models.py`, so a ranking with no reason, no choice or no reviewer name cannot be saved.
- Agreement maths in `agreement.py`, kept separate from the interface and covered by tests.
- Older databases from version 1 are upgraded automatically when the app opens them.
- Tests with pytest for storage and validation.

## Run it yourself

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Run the tests with `pytest`.

## Project layout

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit interface: Evaluate, History, Stats |
| `models.py` | Ranking data class, rubric and input checks |
| `agreement.py` | Percent agreement and Cohen's kappa |
| `storage.py` | SQLite reads and writes |
| `styles.css` | Custom styling |
| `.streamlit/config.toml` | Theme |
| `tests/` | pytest tests |
| ui.py | HTML pieces for the Stats page |git add .