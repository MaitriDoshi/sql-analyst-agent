import json
from pathlib import Path

import pandas as pd
import streamlit as st

from agent import AgentError, ask
from make_data import ensure_database
from safety import run_query

st.set_page_config(page_title="SQL Analyst Agent", page_icon="📊", layout="wide")
ensure_database()

EXAMPLES = [
    "Which region had the highest revenue?",
    "What was the revenue in each month?",
    "How many units of each product were sold?",
    "What was our profit?",
]


@st.cache_data
def load_sales():
    columns, rows, _ = run_query("SELECT * FROM sales", max_rows=10000)
    return pd.DataFrame(rows, columns=columns)


def draw_chart(df):
    """Chart results that have one label column and one number column."""
    if len(df) < 2 or df.shape[1] != 2 or not pd.api.types.is_numeric_dtype(df.iloc[:, 1]):
        return
    data = df.set_axis(["label", "value"], axis=1)
    name = df.columns[0].lower()
    chart = st.line_chart if "month" in name or "date" in name else st.bar_chart
    chart(data, x="label", y="value", x_label=df.columns[0], y_label=df.columns[1])


def show_result(result, number):
    answer = result["answer"]
    if answer.startswith("CANNOT_ANSWER:"):
        st.warning("The data can't answer this.")
    elif answer.startswith("ASK:"):
        st.info("I need a bit more detail. Ask the full question again.")
    answer = answer.removeprefix("CANNOT_ANSWER:").removeprefix("ASK:")
    st.write(answer.strip().replace("$", "\\$"))

    if result["columns"]:
        names = result["columns"]
        if len(set(names)) < len(names):
            names = [f"{name} ({i + 1})" for i, name in enumerate(names)]
        df = pd.DataFrame(result["rows"], columns=names)
        left, right = st.columns(2)
        with left:
            st.dataframe(df, hide_index=True)
            st.download_button("Download CSV", df.to_csv(index=False),
                               "result.csv", key=f"download{number}")
        with right:
            draw_chart(df)
    if result["cut_off"]:
        st.warning("Only the first 100 rows are shown.")
    if result["sql"]:
        st.caption("SQL used")
        st.code(result["sql"], language="sql")


sales = load_sales()
st.session_state.setdefault("history", [])

with st.sidebar:
    st.header("About the data")
    st.write("Made-up sales records from 2025.")
    st.write("**Regions:** North, South, East, West")
    st.write("**Categories:** Electronics, Furniture, Stationery")
    st.write("**Not included:** profit, cost, customers")
    if st.button("Clear chat"):
        st.session_state.history = []

st.title("📊 SQL Analyst Agent")
st.write("Ask about sales in plain English. See the answer, chart and SQL.")

ask_tab, dash_tab, saved_tab = st.tabs(["💬 Ask", "📈 Dashboard", "📌 Saved example"])

with ask_tab:
    st.caption("Try one, or type your own. Each question is answered on its own.")
    picked = None
    for column, example in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        if column.button(example):
            picked = example

    for number, (question, result) in enumerate(st.session_state.history):
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            show_result(result, number)

    question = st.chat_input("Ask a question about 2025 sales") or picked
    if question:
        try:
            with st.spinner("Writing and checking SQL..."):
                result = ask(question)
        except AgentError as error:
            st.error(str(error))
        else:
            st.session_state.history.append((question, result))
            st.rerun()

with dash_tab:
    first, second = st.columns(2)
    regions = sorted(sales["region"].unique())
    categories = sorted(sales["category"].unique())
    chosen_regions = first.multiselect("Region", regions, default=regions)
    chosen_categories = second.multiselect("Category", categories, default=categories)
    view = sales[sales["region"].isin(chosen_regions) & sales["category"].isin(chosen_categories)]

    if view.empty:
        st.info("Choose at least one region and one category.")
    else:
        a, b, c = st.columns(3)
        a.metric("Revenue", f"${view['revenue'].sum():,}", border=True)
        b.metric("Units sold", f"{view['units'].sum():,}", border=True)
        c.metric("Sales records", f"{len(view):,}", border=True)

        st.subheader("Revenue by month")
        st.line_chart(view.groupby(view["date"].str[:7])["revenue"].sum())
        left, right = st.columns(2)
        left.subheader("Revenue by product")
        left.bar_chart(view.groupby("product")["revenue"].sum())
        right.subheader("Revenue by region")
        right.bar_chart(view.groupby("region")["revenue"].sum())

with saved_tab:
    st.caption("A saved example, not live. It works without the API.")
    example = json.loads(Path(__file__).with_name("saved_example.json").read_text())
    st.write("**Question:**", example["question"])
    st.write(example["answer"])
    st.dataframe(example["rows"], hide_index=True)
    st.code(example["sql"], language="sql")