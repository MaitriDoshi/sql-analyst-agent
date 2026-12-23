# SQL Analyst Agent

**Live app:** https://sql-analyst-agent-geqvdgqwfi4ptgbfzmc3gk.streamlit.app/

## Problem
People want answers from sales data without writing SQL.

## How it works
1. You ask a question in plain English.
2. Gemini writes a SQL query using tool calling.
3. The app runs it only if it passes the safety checks.
4. Gemini explains the result, and the app shows the SQL and table.

**Safety:** read-only database, only a single SELECT, 100-row limit, 2-second timeout.

**Built with:** Python, SQLite, Streamlit, Google Gemini API, pytest.

![Screenshot](screenshot.png)

## Test results
- Safety tests: 17 passed.
- 15-question evaluation: 14/15 at baseline, 15/15 after one instruction change
  (defining what makes a question unclear).

## Limitations
- One table of made-up sales data from 2025.
- Free-tier request limits apply.
- Gemini can write wrong SQL, so check the query shown.
- The instruction change was tested on the same 15 questions that exposed the
  problem, so new questions may score lower.
- The scoring script checks for labels, numbers or words, not full correctness.

## Run it locally (Windows)
1. `py -m venv .venv`
2. `.venv\Scripts\Activate.ps1`
3. `py -m pip install -r requirements.txt`
4. Add `GEMINI_API_KEY = "your-key"` to `.streamlit/secrets.toml`
5. `py -m streamlit run app.py`