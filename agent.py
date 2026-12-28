import json
import sqlite3

import streamlit as st
from google import genai

from make_data import ensure_database
from safety import QueryTooSlow, UnsafeQuery, run_query

MODEL = "gemini-3.5-flash-lite"
MAX_ROUNDS = 3

INSTRUCTIONS = """You answer questions about sales data.
There is one SQLite table: sales(date, region, product, category, channel, units, revenue, cost).
date is text like 2025-03-31. The data covers 2024 and 2025.
Regions: North, South, East, West.
Categories: Electronics, Furniture, Stationery.
Products: Laptop, Headphones, Desk, Chair, Notebook, Pen Pack.
Channels: Online, Store.
revenue and cost are totals for that row. Profit means revenue minus cost.
Use the run_sql tool to get numbers. Never guess them.
If the data cannot answer the question, start your reply with CANNOT_ANSWER: and explain why.
A question is unclear if it does not say what to measure, for example "doing well", "performance" or "best". Then do not run a query or assume a measure. Start your reply with ASK: and ask what the user means."""

SQL_TOOL = {
    "type": "function",
    "name": "run_sql",
    "description": "Run one read-only SQLite SELECT query on the sales table.",
    "parameters": {
        "type": "object",
        "properties": {"sql": {"type": "string", "description": "A single SELECT"}},
        "required": ["sql"],
    },
}


class AgentError(Exception):
    """A problem we can explain to the user."""


def get_api_key():
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        raise AgentError("No API key found. Check .streamlit/secrets.toml.")


def ask(question):
    ensure_database()
    client = genai.Client(api_key=get_api_key())
    settings = {"model": MODEL, "system_instruction": INSTRUCTIONS, "tools": [SQL_TOOL]}
    result = {"answer": "", "sql": None, "columns": None, "rows": None, "cut_off": False}

    try:
        reply = client.interactions.create(input=question, **settings)
        for _ in range(MAX_ROUNDS):
            calls = [step for step in reply.steps if step.type == "function_call"]
            if not calls:
                break

            tool_results = []
            for call in calls:
                sql = call.arguments.get("sql", "")
                result.update(sql=sql, columns=None, rows=None, cut_off=False)
                try:
                    columns, rows, cut_off = run_query(sql)
                    result.update(columns=columns, rows=rows, cut_off=cut_off)
                    output = {"columns": columns, "rows": rows, "cut_off": cut_off}
                except (UnsafeQuery, QueryTooSlow, sqlite3.Error) as error:
                    output = {"error": str(error)}
                tool_results.append({
                    "type": "function_result",
                    "name": call.name,
                    "call_id": call.id,
                    "result": [{"type": "text", "text": json.dumps(output, default=str)}],
                })

            reply = client.interactions.create(
                input=tool_results, previous_interaction_id=reply.id, **settings
            )
    except Exception as error:
        if "429" in str(error):
            raise AgentError("Free-tier limit reached. Wait a minute or try tomorrow.")
        raise AgentError(f"Gemini request failed: {error}")

    result["answer"] = reply.output_text or "I could not produce an answer. Try rephrasing."
    return result


if __name__ == "__main__":
    print(ask("Which region had the highest revenue?"))
    print(ask("What was the total profit in 2025?"))