"""Golden eval runner for the Alfred LangGraph twin.

Runs every case in eval/golden_cases.json through the real graph
(run_task) against a temp DB built from fixtures/parcels.json plus one
eval-only synthetic parcel (100 Flagship Demo St, so a genuine
PASS-screen case exists). All data is practice/simulated.

Checks per case, all plain comparisons — no overrides, no forced
passes, nothing here can make a failing case report as passing:
- status, steps, MAO value, gate verdict, gate reasons (exact)
- expected substrings present / forbidden substrings absent
- TRACEABILITY: every $ figure in the final answer must trace to an
  observed fact — parcel ARV/asking, the task's repairs figure, the
  MAO tool output, asking-minus-MAO, or the rule's $10,000 constant.
  An untraceable number fails the case.

Usage: python eval/run_eval.py   (exit 0 only if every case passes)
"""
import json
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alfred import run_task  # noqa: E402

EXTRA_PARCEL = {"id": 7, "address": "100 Flagship Demo St",
                "city": "Philadelphia", "status": "WARM",
                "arv": 200000, "asking": 100000}

MONEY_RE = re.compile(r"\$([\d,]+)")


def build_eval_db() -> str:
    rows = json.loads((ROOT / "fixtures" / "parcels.json")
                      .read_text(encoding="utf-8")) + [EXTRA_PARCEL]
    fd, path = tempfile.mkstemp(prefix="alfred-eval-", suffix=".db")
    import os
    os.close(fd)
    conn = sqlite3.connect(path)
    try:
        conn.execute("CREATE TABLE parcels (id INTEGER, address TEXT, "
                     "city TEXT, status TEXT, arv INTEGER, "
                     "asking INTEGER)")
        conn.executemany(
            "INSERT INTO parcels VALUES (:id, :address, :city, "
            ":status, :arv, :asking)", rows)
        conn.commit()
    finally:
        conn.close()
    return path


def traceable_amounts(state: dict) -> set:
    """The $ figures an honest answer is allowed to state, computed
    from the run's observed facts only."""
    allowed = {10000}  # the MAO rule's fixed constant
    parcel = state.get("parcel") or {}
    if parcel.get("found"):
        allowed.add(int(parcel["arv"]))
        if parcel.get("asking") is not None:
            allowed.add(int(parcel["asking"]))
    if state.get("repairs") is not None:
        allowed.add(int(state["repairs"]))
    if state.get("mao_checked"):
        allowed.add(int(state["mao"]))
        if parcel.get("asking") is not None:
            allowed.add(int(parcel["asking"]) - int(state["mao"]))
    return allowed


def check_case(case: dict, db_path: str) -> list:
    failures = []
    exp = case["expect"]
    state = run_task(case["task"], db_path=db_path,
                     max_steps=case.get("max_steps", 6))
    if state["status"] != exp["status"]:
        failures.append(f"status {state['status']!r} != {exp['status']!r}")
    if state["steps"] != exp["steps"]:
        failures.append(f"steps {state['steps']} != {exp['steps']}")
    mao = state["mao"] if state.get("mao_checked") else None
    if mao != exp["mao"]:
        failures.append(f"mao {mao} != {exp['mao']}")
    gate = state.get("gate") or {}
    if gate.get("verdict") != exp["verdict"]:
        failures.append(
            f"verdict {gate.get('verdict')!r} != {exp['verdict']!r}")
    if gate.get("reasons") != exp["reasons"]:
        failures.append(
            f"reasons {gate.get('reasons')} != {exp['reasons']}")
    if gate.get("requires_human_approval") is not True:
        failures.append("gate.requires_human_approval is not True")
    answer = state["final_answer"]
    for needle in exp["answer_contains"]:
        if needle not in answer:
            failures.append(f"answer missing {needle!r}")
    for needle in exp["answer_not_contains"]:
        if needle in answer:
            failures.append(f"answer must not contain {needle!r}")
    allowed = traceable_amounts(state)
    for raw in MONEY_RE.findall(answer):
        value = int(raw.replace(",", ""))
        if value not in allowed:
            failures.append(
                f"untraceable number ${value:,} in final answer")
    return failures


def main() -> int:
    data = json.loads((ROOT / "eval" / "golden_cases.json")
                      .read_text(encoding="utf-8"))
    db_path = build_eval_db()
    passed = 0
    for case in data["cases"]:
        failures = check_case(case, db_path)
        if failures:
            print(f"FAIL {case['id']}: " + "; ".join(failures))
        else:
            passed += 1
            print(f"PASS {case['id']}")
    total = len(data["cases"])
    print(f"Golden eval: {passed}/{total} cases passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
