import json
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from agent import AgentError, ask
from make_data import ensure_database
from safety import run_query

st.set_page_config(page_title="SQL Analyst", page_icon=":material/analytics:", layout="wide")
ensure_database()
st.session_state.setdefault("history", [])
st.session_state.setdefault("current", None)

EXAMPLES = ["Revenue by region", "Monthly revenue in 2025",
            "Revenue share by category", "Top products by profit"]


@st.cache_data
def load_sales():
    columns, rows, _ = run_query("SELECT * FROM sales", max_rows=10000)
    return pd.DataFrame(rows, columns=columns)


def has_key():
    try:
        return bool(st.secrets["GEMINI_API_KEY"])
    except Exception:
        return False


def header(title):
    st.subheader(title)
    a, b, _ = st.columns([1, 1, 4])
    a.badge("Dataset ready", icon=":material/database:", color="green")
    if has_key():
        b.badge("API key set", icon=":material/key:", color="blue")
    else:
        b.badge("Demo mode", icon=":material/visibility:", color="orange")


def chart(df, title):
    if len(df) < 2 or df.shape[1] != 2 or not pd.api.types.is_numeric_dtype(df.iloc[:, 1]):
        return
    label, value = df.columns
    name = label.lower()
    if any(word in name for word in ("month", "date", "year")):
        fig = px.line(df.sort_values(label), x=label, y=value, markers=True)
        fig.update_xaxes(type="category")
    elif "category" in name and len(df) <= 6 and (df[value] > 0).all():
        fig = px.pie(df, names=label, values=value, hole=0.6)
    else:
        fig = px.bar(df.sort_values(value), x=value, y=label, orientation="h")
    fig.update_layout(title=title, height=360, margin=dict(l=10, r=10, t=50, b=10))
    st.plotly_chart(fig)


def show(entry):
    result = entry["result"]
    left, right = st.columns([2, 3], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**Pipeline**")
            st.write(":material/check_circle: Question received")
            if result["sql"]:
                st.write(":material/check_circle: SQL generated")
                if result["columns"]:
                    st.write(":material/check_circle: Passed safety checks and executed")
                else:
                    st.write(":material/error: Query was blocked or failed")
            else:
                st.write(":material/remove_circle: No query was needed")
        if result["sql"]:
            st.markdown("**SQL**")
            st.code(result["sql"], language="sql", line_numbers=True)
    with right:
        answer = result["answer"].removeprefix("CANNOT_ANSWER:").removeprefix("ASK:")
        with st.container(border=True):
            st.markdown(f"**{entry['status']}**")
            st.write(answer.strip().replace("$", "\\$"))
        a, b = st.columns(2)
        a.metric("Total response time", f"{entry['seconds']:.1f} s", border=True)
        b.metric("Rows returned", len(result["rows"] or []), border=True)
        if result["rows"]:
            df = pd.DataFrame(result["rows"], columns=result["columns"])
            if df.shape == (1, 1):
                value = df.iat[0, 0]
                text = f"{value:,}" if isinstance(value, (int, float)) else str(value)
                st.metric(df.columns[0], text, border=True)
            chart(df, entry["question"])
            st.dataframe(df, hide_index=True)
            st.download_button("Download CSV", df.to_csv(index=False), "result.csv",
                               icon=":material/download:")
        if result["cut_off"]:
            st.warning("Only the first 100 rows are shown.")
def data_guide():
    """Explain the data and offer clickable questions."""
    sales = load_sales()
    picked = None

    with st.expander("New here? See what you can ask",
                     expanded=st.session_state.current is None):
        st.write(f"This is made-up sales data with **{len(sales):,} records** "
                 "from 2024 and 2025. Each row is one sale.")
        st.markdown(
            f"""
| You can ask about | Choices |
|---|---|
| Where | {", ".join(sorted(sales["region"].unique()))} |
| What | {", ".join(sorted(sales["product"].unique()))} |
| Groups | {", ".join(sorted(sales["category"].unique()))} |
| How it sold | {", ".join(sorted(sales["channel"].unique()))} |
| Measures | units, revenue, cost, profit |
""")
        st.caption("Not available: customers, salespeople, discounts or forecasts.")

        groups = {
            "Compare": ["Revenue by region", "Profit by channel"],
            "Trends": ["Monthly revenue in 2025", "Revenue in 2024 and 2025"],
            "Rankings": ["Top products by profit", "Units sold by product"],
        }
        for column, (title, questions) in zip(st.columns(3), groups.items()):
            column.markdown(f"**{title}**")
            for question in questions:
                if column.button(question):
                    picked = question

        st.caption("Tip: say what to measure, where and when. "
                   "Example: Furniture profit in the West in 2025")
    return picked

def analysis_page():
    header("New analysis")
    picked = data_guide()
    with st.form("query"):
        typed = st.text_input("Ask about 2024 and 2025 sales")
        run = st.form_submit_button("Run analysis", type="primary",
                                    icon=":material/play_arrow:")
    question = picked or (typed.strip() if run else "")

    if question:
        start = time.perf_counter()
        entry = {"question": question, "result": None, "status": "Failed",
                 "time": datetime.now().strftime("%H:%M:%S")}
        try:
            with st.spinner("Generating, checking and running SQL..."):
                result = ask(question)
        except AgentError as error:
            st.session_state.current = None
            st.error(str(error))
        else:
            answer = result["answer"]
            if answer.startswith("ASK"):
                entry["status"] = "Needs more detail"
            elif answer.startswith("CANNOT_ANSWER"):
                entry["status"] = "Not in the data"
            elif result["columns"]:
                entry["status"] = "Answered"
            else:
                entry["status"] = "No result"
            entry["result"] = result
            st.session_state.current = entry
        entry["seconds"] = time.perf_counter() - start
        st.session_state.history.insert(0, entry)

    if st.session_state.current:
        show(st.session_state.current)
    elif not question:
        st.info("Choose an example or type a question to begin.")


def history_page():
    header("Query history")
    st.caption("This session only. It is cleared when you refresh the page.")
    if not st.session_state.history:
        st.info("No questions yet.")
        return
    table = pd.DataFrame([{
        "Time (server)": e["time"], "Question": e["question"], "Status": e["status"],
        "Seconds": round(e["seconds"], 1),
        "SQL": e["result"]["sql"] if e["result"] else None,
    } for e in st.session_state.history])
    search = st.text_input("Search questions")
    statuses = st.multiselect("Status", sorted(table["Status"].unique()))
    if search:
        table = table[table["Question"].str.contains(search, case=False, regex=False)]
    if statuses:
        table = table[table["Status"].isin(statuses)]
    st.dataframe(table, hide_index=True)


def data_page():
    header("Dataset explorer")
    sales = load_sales()
    cards = st.columns(4)
    cards[0].metric("Records", f"{len(sales):,}", border=True)
    cards[1].metric("Regions", sales["region"].nunique(), border=True)
    cards[2].metric("Products", sales["product"].nunique(), border=True)
    cards[3].metric("Categories", sales["category"].nunique(), border=True)
    st.caption(f"Made-up data from {sales['date'].min()} to {sales['date'].max()}")

    monthly = sales.groupby(sales["date"].str[:7].rename("month"))["revenue"].sum()
    chart(monthly.reset_index(), "Revenue by month")
    a, b = st.columns(2)
    with a:
        chart(sales.groupby("category")["revenue"].sum().reset_index(), "Revenue by category")
    with b:
        chart(sales.groupby("region")["revenue"].sum().reset_index(), "Revenue by region")

    st.markdown("**Columns**")
    st.dataframe(pd.DataFrame({"Column": sales.columns,
                               "Type": sales.dtypes.astype(str).values}), hide_index=True)
    st.markdown("**Statistics**")
    st.dataframe(sales.describe())
    st.markdown("**Preview**")
    st.dataframe(sales.head(20), hide_index=True)


def saved_page():
    header("Saved examples")
    st.badge("Saved demo, not live", color="orange")
    example = json.loads(Path(__file__).with_name("saved_example.json").read_text())
    with st.container(border=True):
        st.markdown(f"**{example['question']}**")
        st.write(example["answer"])
        chart(pd.DataFrame(example["rows"]), "Revenue by region")
        st.dataframe(example["rows"], hide_index=True)
        st.code(example["sql"], language="sql")


st.sidebar.markdown("### SQL Analyst")
st.navigation([
    st.Page(analysis_page, title="New Analysis", icon=":material/add_chart:", url_path="analysis"),
    st.Page(history_page, title="Query History", icon=":material/history:", url_path="history"),
    st.Page(data_page, title="Dataset Explorer", icon=":material/table:", url_path="data"),
    st.Page(saved_page, title="Saved Examples", icon=":material/bookmark:", url_path="saved"),
]).run()