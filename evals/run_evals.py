import json
import re
import sys
import time
from pathlib import Path

from agent import AgentError, ask

FOLDER = Path(__file__).parent
QUESTIONS = json.loads((FOLDER / "questions.json").read_text())


def passed(expected, result):
    answer = result["answer"].strip(" *\n")
    if expected in ("CANNOT_ANSWER", "ASK"):
        return answer.startswith(expected)
    if answer.startswith(("CANNOT_ANSWER", "ASK")) or not result["sql"]:
        return False
    if expected.isdigit():
        pattern = rf"(?<![\d.]){expected}(?!\d|\.[1-9])"
        return re.search(pattern, answer.replace(",", "")) is not None
    return expected.lower() in answer.lower()

if sys.argv[1:] == ["check"]:
    from safety import run_query
    for item in QUESTIONS:
        if item["check_sql"]:
            _, rows, _ = run_query(item["check_sql"])
            print(item["question"], "| expected:", item["expected"], "| database:", rows[0][0])
    sys.exit()

label = sys.argv[1] if len(sys.argv) > 1 else "unnamed run"
score = 0
failed = []

for number, item in enumerate(QUESTIONS, start=1):
    for attempt in range(1, 4):
        try:
            result = ask(item["question"])
            break
        except AgentError as error:
            print(f"Question {number}, attempt {attempt} failed: {error}")
            if attempt == 3:
                sys.exit("Run incomplete, so no score was recorded.")
            time.sleep(30)

    ok = passed(item["expected"], result)
    score += ok
    print(number, "PASS" if ok else "FAIL", item["question"])
    if not ok:
        failed.append(number)
        print("   Answer:", result["answer"])
        print("   SQL:", result["sql"])
    time.sleep(10)  # stay under the per-minute limit

line = f"- {label}: {score}/{len(QUESTIONS)} passed, failed: {failed}"
print(line)
with open(FOLDER / "log.md", "a", encoding="utf-8") as log:
    log.write(line + "\n")