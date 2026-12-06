# Response Ranker

A small tool for comparing two AI responses side by side. You enter a prompt, paste two responses, pick the better one (or call it a tie) and write a short reason. Every judgement is saved, so you can search it, clean it up and export it.

Live app: ADD-YOUR-LINK-HERE

![Evaluate page](docs/evaluate.png)

## Why I built it

Teams that train and test language models rely on people to judge which of two answers is better. Those judgements are only useful if the reason is recorded next to the choice. This tool makes that quick: one screen, one choice, one rationale.

## What it does

- Compare two responses to the same prompt and choose A, B or Tie.
- Require a short rationale (at least a few words), so every vote has a reason.
- Save each judgement to a history that you can search and filter by winner.
- Delete selected rows, clear the whole history, or export everything to CSV.
- Show totals and a simple chart of how often A, B and ties win.

## How to use it

1. Open the **Evaluate** tab. Enter a prompt and paste Response A and Response B.
2. Choose the winner and write why. Press **Submit ranking**.
3. Open **History** to search, tick rows to delete them, or export a CSV.
4. Open **Stats** to see the totals.

On the public site each visitor has a private history that disappears when they leave. Please do not enter private or sensitive text.

## How it is built

- Python and Streamlit for the interface.
- SQLite for storage, with all database code in `storage.py` and none in the interface.
- Input checks in `models.py`, so a ranking with no reason or no choice cannot be saved.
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
| `models.py` | Ranking data class and input checks |
| `storage.py` | SQLite reads and writes |
| `styles.css` | Custom styling |
| `.streamlit/config.toml` | Theme |
| `tests/` | pytest tests |

## Possible next steps

Add a second reviewer and measure how often two people agree, add a short guide for what makes a response better, and let users import a batch of prompts from a file.
