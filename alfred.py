"""Alfred, rebuilt in LangGraph — a twin of the Hugging Face Agents
Course Unit 1 exercise (build a first agent named Alfred with
smolagents), re-implemented in Will's own LangGraph stack for ITC
portfolio comparison. NOT course submission material.

LOCAL ONLY. No LLM, no network calls, no credentials, no sends, no
deploy. The "brain" is a deterministic rule-based planner, in line with
the rest of this repo: deterministic code owns every number, the
planner only decides WHICH tool runs next, and every tool result comes
from real local data (Will's practice DB) or exact integer arithmetic.

The loop is the course's Thought -> Action -> Observation cycle, made
explicit as graph nodes instead of hidden inside a framework class:

    START -> think -> act -> observe -> think -> ... -> answer -> END

- think:   rule-based planner; picks the next tool (or "finish")
- act:     executes exactly the chosen tool, nothing else
- observe: records the tool's real result into state and the trace
- answer:  composes the final answer from observed facts only

Tools (both deterministic, both read/compute only):
- parcel_lookup(address): read-only query of the practice DB
  (~/workspace/sql-practice/practice.db, table `parcels`). Practice /
  simulated data — returns the row or "not found", never invents data.
- mao_check(arv, repairs): Will's underwriting rule,
  MAO = 0.70 x ARV - repairs - 10,000, computed with exact fractions.

If the real `langgraph` package is importable, the graph is a real
LangGraph StateGraph. If not, an adapter runner executes the identical
state/nodes/edges deterministically. MODE records which one is in use;
nothing in this file fakes a LangGraph run.

Flagship gate contract: every run ends with a deterministic gate
verdict (state["gate"]) that can BLOCK with named reasons. A PASS is a
screening result only — Alfred approves nothing and takes no action;
any offer or outreach requires a named human's approval outside this
demo.

Data: Will's practice DB when running inside his workspace; anywhere
else, the identical six practice rows ship as fixtures/parcels.json
and are loaded into a temp SQLite DB (see _default_db_path).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
from fractions import Fraction
from pathlib import Path
from typing import List, Optional, TypedDict

try:
    from langgraph.graph import StateGraph, START, END

    MODE = "langgraph"
except Exception:  # pragma: no cover - exercised only without the package
    StateGraph = START = END = None
    MODE = "adapter"

# Practice DB lives at ~/workspace/sql-practice/practice.db when this
# file runs inside Will's workspace (the port layout resolves it via
# parents[3]). The published repo ships the same six practice rows as
# fixtures/parcels.json, so anywhere else (CI, a fresh clone) the
# default falls back to a temp SQLite DB built from that fixture —
# identical rows, still practice / simulated data.
_PRACTICE_DB_PATH = str(Path(__file__).resolve().parents[3]
                        / "sql-practice" / "practice.db")
_FIXTURE_JSON = (Path(__file__).resolve().parent / "fixtures"
                 / "parcels.json")
_FIXTURE_DB_PATH: Optional[str] = None


def _fixture_db_path() -> str:
    """Build (once) a temp SQLite DB from fixtures/parcels.json."""
    global _FIXTURE_DB_PATH
    if _FIXTURE_DB_PATH and Path(_FIXTURE_DB_PATH).exists():
        return _FIXTURE_DB_PATH
    rows = json.loads(_FIXTURE_JSON.read_text(encoding="utf-8"))
    fd, path = tempfile.mkstemp(prefix="alfred-fixture-", suffix=".db")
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
    _FIXTURE_DB_PATH = path
    return path


def _default_db_path() -> str:
    env = os.environ.get("ALFRED_DB_PATH")
    if env:
        return env
    if Path(_PRACTICE_DB_PATH).exists():
        return _PRACTICE_DB_PATH
    return _fixture_db_path()


DEFAULT_DB_PATH = _default_db_path()

MAX_STEPS = 6  # hard cap on act/observe cycles per run

DEMO_TASK = ("What do we know about 1810 W Erie Ave, and what's the max "
             "allowable offer if repairs were $30,000?")


# ---------------------------------------------------------------- tools
# Deterministic code owns all numbers. The planner never does arithmetic
# and never invents a value: tools return real rows or exact figures.

def parcel_lookup(address: str, db_path: str = DEFAULT_DB_PATH) -> dict:
    """Read-only lookup in the practice DB. Returns the matching parcel
    row, or {"found": False} — never a fabricated row."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT address, city, status, arv, asking FROM parcels "
            "WHERE LOWER(address) = LOWER(?)",
            (address.strip(),),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return {"found": False, "address": address}
    return {"found": True, "address": row["address"], "city": row["city"],
            "status": row["status"], "arv": row["arv"],
            "asking": row["asking"]}


def mao_check(arv: int, repairs: int) -> dict:
    """Will's underwriting rule: MAO = 0.70 x ARV - repairs - 10,000.
    Exact fraction arithmetic (7/10), no float rounding surprises."""
    mao = int(Fraction(7, 10) * int(arv)) - int(repairs) - 10_000
    return {"arv": int(arv), "repairs": int(repairs), "mao": mao}


TOOLS = {"parcel_lookup": parcel_lookup, "mao_check": mao_check}


# ------------------------------------------------------- task parsing
# The planner reads the task with plain rules (regex), the same way the
# repo's gate core reads caller turns with keyword rules. No LLM.

_ADDRESS_RE = re.compile(
    r"(\d+\s+(?:[NSEW]\s+)?[A-Za-z0-9]+(?:\s+[A-Za-z]+)*?\s+"
    r"(?:Ave|Avenue|St|Street|Blvd|Road|Rd|Drive|Dr|Lane|Ln))")
_REPAIRS_RE = re.compile(r"repairs?\s+(?:were|of|at|=|:)?\s*\$?([\d,]+)",
                         re.IGNORECASE)


def extract_address(task: str) -> Optional[str]:
    m = _ADDRESS_RE.search(task)
    return m.group(1).strip() if m else None


def extract_repairs(task: str) -> Optional[int]:
    m = _REPAIRS_RE.search(task)
    return int(m.group(1).replace(",", "")) if m else None


def money(value) -> str:
    return f"${int(value):,}"


# ---------------------------------------------------------------- state

class AlfredState(TypedDict, total=False):
    # Input
    task: str
    db_path: str
    max_steps: int
    # Planner scratch
    address: Optional[str]
    repairs: Optional[int]
    pending_tool: Optional[str]
    pending_args: dict
    pending_result: dict
    # Observed facts (only ever written by the observe node)
    steps: int                  # completed act/observe cycles
    parcel_checked: bool
    parcel: Optional[dict]
    mao_checked: bool
    mao: Optional[int]
    # Output
    trace: List[dict]           # {"kind": Thought|Action|Observation|Final, "text": str}
    final_answer: str
    gate: dict                  # deterministic screening verdict (gate_verdict)
    status: str                 # running | answered | capped


def _trace(state: AlfredState, kind: str, text: str) -> List[dict]:
    return list(state.get("trace", [])) + [{"kind": kind, "text": text}]


# ---------------------------------------------------------------- nodes

def think_node(state: AlfredState) -> dict:
    """Rule-based planner. Decides the single next step from what has
    been observed so far; never computes numbers, never invents data."""
    task = state.get("task", "")
    steps = state.get("steps", 0)
    max_steps = state.get("max_steps", MAX_STEPS)
    address = state.get("address") or extract_address(task)
    repairs = state.get("repairs")
    if repairs is None:
        repairs = extract_repairs(task)

    if steps >= max_steps:
        thought = (f"Step cap ({max_steps}) reached — stop and answer "
                   "with what has been observed.")
        pending_tool, pending_args = None, {}
    elif not state.get("parcel_checked"):
        if address is None:
            thought = ("The task names no street address I can parse, so "
                       "there is nothing to look up — answer with that.")
            pending_tool, pending_args = None, {}
        else:
            thought = (f"I don't know anything about {address} yet. "
                       "First step: look it up in the practice DB.")
            pending_tool = "parcel_lookup"
            pending_args = {"address": address}
    elif not (state.get("parcel") or {}).get("found"):
        thought = ("The lookup found no parcel at that address. There is "
                   "no ARV, so no MAO can be computed — answer honestly "
                   "with the not-found result.")
        pending_tool, pending_args = None, {}
    elif repairs is not None and not state.get("mao_checked"):
        arv = state["parcel"]["arv"]
        thought = (f"I have the parcel (ARV {money(arv)}) and the task "
                   f"gives repairs of {money(repairs)}. Next step: run "
                   "the MAO rule — the tool does the math, not me.")
        pending_tool = "mao_check"
        pending_args = {"arv": arv, "repairs": repairs}
    else:
        thought = ("Everything the task asks for has been observed. "
                   "Time for the final answer.")
        pending_tool, pending_args = None, {}

    return {"address": address, "repairs": repairs,
            "pending_tool": pending_tool, "pending_args": pending_args,
            "trace": _trace(state, "Thought", thought)}


def act_node(state: AlfredState) -> dict:
    """Execute exactly the tool the planner chose. Nothing else runs."""
    name = state.get("pending_tool")
    args = dict(state.get("pending_args", {}))
    if name == "parcel_lookup":
        result = parcel_lookup(args["address"],
                               state.get("db_path", DEFAULT_DB_PATH))
        call = f"parcel_lookup(address={args['address']!r})"
    elif name == "mao_check":
        result = mao_check(args["arv"], args["repairs"])
        call = f"mao_check(arv={args['arv']}, repairs={args['repairs']})"
    else:  # planner only routes here with a real tool; fail closed
        result = {"found": False, "address": args.get("address", "")}
        call = f"<no tool: {name!r}>"
    return {"pending_result": result,
            "trace": _trace(state, "Action", call)}


def observe_node(state: AlfredState) -> dict:
    """Record the tool's real result into state. This is the only node
    that writes observed facts (parcel / mao)."""
    name = state.get("pending_tool")
    result = state.get("pending_result", {})
    updates: dict = {"steps": state.get("steps", 0) + 1,
                     "pending_tool": None, "pending_args": {},
                     "pending_result": {}}
    if name == "parcel_lookup":
        updates["parcel_checked"] = True
        updates["parcel"] = result
        if result.get("found"):
            asking = result["asking"]
            text = (f"{result['address']}, {result['city']} — status "
                    f"{result['status']}, ARV {money(result['arv'])}, "
                    f"asking {money(asking) if asking is not None else 'not listed'} "
                    "(practice DB row).")
        else:
            text = (f"No parcel found for {result.get('address')!r} in "
                    "the practice DB. Not found — no data invented.")
    elif name == "mao_check":
        updates["mao_checked"] = True
        updates["mao"] = result["mao"]
        text = (f"MAO = 0.70 x {money(result['arv'])} - "
                f"{money(result['repairs'])} - $10,000 = "
                f"{money(result['mao'])} (exact, from the mao_check tool).")
    else:
        text = f"Tool {name!r} returned: {result}"
    updates["trace"] = _trace(state, "Observation", text)
    return updates


def gate_verdict(state: AlfredState) -> dict:
    """Deterministic screening gate — the flagship contract. The gate
    can BLOCK with named reasons, computed only from observed facts.
    A PASS is a screening result only: Alfred approves nothing and
    takes no action; any offer, outreach, or next step requires a
    named human's approval outside this demo."""
    base = {"requires_human_approval": True}
    if not state.get("parcel_checked"):
        return {**base, "verdict": "NOT_EVALUATED",
                "reasons": ["no_address_parsed"]}
    parcel = state.get("parcel") or {}
    if not parcel.get("found"):
        return {**base, "verdict": "BLOCKED",
                "reasons": ["parcel_not_found"]}
    if not state.get("mao_checked"):
        return {**base, "verdict": "SCREENED",
                "reasons": ["mao_not_computed_no_repairs_figure"]}
    asking = parcel.get("asking")
    if asking is None:
        return {**base, "verdict": "SCREENED",
                "reasons": ["asking_price_not_listed"]}
    if asking > state["mao"]:
        return {**base, "verdict": "BLOCKED",
                "reasons": ["asking_above_mao"]}
    return {**base, "verdict": "PASS", "reasons": []}


def answer_node(state: AlfredState) -> dict:
    """Compose the final answer from observed facts only."""
    capped = state.get("steps", 0) >= state.get("max_steps", MAX_STEPS) \
        and not (state.get("parcel_checked") and
                 (state.get("repairs") is None or state.get("mao_checked")))
    parcel = state.get("parcel") or {}
    if not state.get("parcel_checked"):
        answer = ("I couldn't run a lookup — the task names no street "
                  "address I can parse. Nothing was looked up and no "
                  "numbers were invented.")
    elif not parcel.get("found"):
        answer = (f"The practice DB has no parcel at "
                  f"{state.get('address')}. Not found — so there is no "
                  "ARV, no asking price, and no MAO to report. "
                  "(Practice/simulated data only.)")
    else:
        parts = [f"{parcel['address']}, {parcel['city']} — status "
                 f"{parcel['status']}, ARV {money(parcel['arv'])}"]
        asking = parcel.get("asking")
        parts.append(f"asking {money(asking)}" if asking is not None
                     else "asking not listed")
        answer = ", ".join(parts) + " (practice DB)."
        if state.get("mao_checked"):
            mao = state["mao"]
            answer += (f" With repairs of {money(state['repairs'])}, "
                       f"MAO = 0.70 x {money(parcel['arv'])} - "
                       f"{money(state['repairs'])} - $10,000 = "
                       f"{money(mao)}.")
            if asking is not None:
                if asking > mao:
                    answer += (f" The {money(asking)} asking is "
                               f"{money(asking - mao)} above the "
                               f"{money(mao)} MAO, so it would not PASS "
                               "the gate.")
                else:
                    answer += (f" The {money(asking)} asking is at or "
                               f"below the {money(mao)} MAO, so it clears "
                               "the MAO gate on these numbers.")
    if capped:
        answer += " (Stopped at the step cap.)"
    gate = gate_verdict(state)
    reasons = (", ".join(gate["reasons"]) if gate["reasons"]
               else "no block reasons")
    answer += (f" Gate verdict: {gate['verdict']} ({reasons}). "
               "Alfred screens only — any offer or outreach needs a "
               "named human's approval; Alfred approves nothing itself.")
    return {"final_answer": answer, "gate": gate,
            "status": "capped" if capped else "answered",
            "trace": _trace(state, "Final", answer)}


# ---------------------------------------------------------------- edges

def route_after_think(state: AlfredState) -> str:
    return "act" if state.get("pending_tool") else "answer"


def route_after_observe(state: AlfredState) -> str:
    if state.get("steps", 0) >= state.get("max_steps", MAX_STEPS):
        return "answer"
    return "think"


# ------------------------------------------------------- graph builders

def build_langgraph():
    g = StateGraph(AlfredState)
    g.add_node("think", think_node)
    g.add_node("act", act_node)
    g.add_node("observe", observe_node)
    g.add_node("answer", answer_node)
    g.add_edge(START, "think")
    g.add_conditional_edges("think", route_after_think,
                            {"act": "act", "answer": "answer"})
    g.add_edge("act", "observe")
    g.add_conditional_edges("observe", route_after_observe,
                            {"think": "think", "answer": "answer"})
    g.add_edge("answer", END)
    return g.compile()


_GRAPH = None


def _get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_langgraph()
    return _GRAPH


def _run_adapter(task, db_path, max_steps):
    """Deterministic local runner: identical state, nodes, and edges."""
    state: AlfredState = {"task": task, "db_path": db_path,
                          "max_steps": max_steps, "steps": 0,
                          "trace": [], "status": "running"}
    for _ in range(100):  # hard outer bound; the step cap ends it sooner
        state.update(think_node(state))
        if route_after_think(state) == "answer":
            break
        state.update(act_node(state))
        state.update(observe_node(state))
        if route_after_observe(state) == "answer":
            break
    state.update(answer_node(state))
    return state


def run_task(task: str, db_path: str = DEFAULT_DB_PATH,
             max_steps: int = MAX_STEPS, verbose: bool = False) -> dict:
    """Run one task through the Thought -> Action -> Observation loop.
    Returns the final state dict (trace, final_answer, status, facts)."""
    initial: AlfredState = {"task": task, "db_path": db_path,
                            "max_steps": max_steps, "steps": 0,
                            "trace": [], "status": "running"}
    if MODE == "langgraph":
        result = dict(_get_graph().invoke(initial))
    else:
        result = _run_adapter(task, db_path, max_steps)
    if verbose:
        print(format_trace(result))
    return result


def format_trace(state: dict) -> str:
    lines = []
    for entry in state.get("trace", []):
        lines.append(f"[{entry['kind']}] {entry['text']}")
    return "\n".join(lines)


if __name__ == "__main__":
    print("Alfred — LangGraph twin of the HF Agents Course Unit 1 "
          "exercise")
    print("LOCAL ONLY · practice/simulated data · nothing deployed · "
          f"MODE: {MODE}")
    print(f"Task: {DEMO_TASK}")
    print("-" * 72)
    run_task(DEMO_TASK, verbose=True)
