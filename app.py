import streamlit as st

from agent import AgentError, ask

st.title("SQL Analyst Agent")
question = st.text_input("Ask a question about 2025 sales")

if st.button("Ask") and question.strip():
    try:
        with st.spinner("Thinking..."):
            result = ask(question)
    except AgentError as error:
        st.error(str(error))
    else:
        answer = result["answer"].removeprefix("CANNOT_ANSWER:").removeprefix("ASK:")
        st.write(answer.strip().replace("$", "\\$"))
        if result["sql"]:
            st.code(result["sql"], language="sql")
        if result["columns"]:
            st.dataframe([dict(zip(result["columns"], row)) for row in result["rows"]])
        if result["cut_off"]:
            st.warning("Only the first 100 rows are shown.")

import json
from pathlib import Path

with st.expander("Saved example (not live, works without the API)"):
    example = json.loads(Path(__file__).with_name("saved_example.json").read_text())
    st.write("**Question:**", example["question"])
    st.write(example["answer"])
    st.code(example["sql"], language="sql")
    st.dataframe(example["rows"])