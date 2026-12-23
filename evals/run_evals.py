import json
from pathlib import Path

from make_data import ensure_database
from safety import run_query

QUESTIONS = json.loads(Path(__file__).with_name("questions.json").read_text())

ensure_database()
for number, item in enumerate(QUESTIONS, start=1):
    print(f"\n{number}. {item['question']}")
    print("   Expected:", item["expected"])
    if item["check_sql"]:
        _, rows, _ = run_query(item["check_sql"])
        print("   Database:", rows[0][0])