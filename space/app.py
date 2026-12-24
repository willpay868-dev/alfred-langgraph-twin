"""Alfred — LangGraph Twin (Hugging Face Space app).

A Gradio wrapper around Will's LangGraph twin of the Hugging Face
Agents Course Unit 1 exercise (build a first agent named Alfred with
smolagents), rebuilt as an explicit LangGraph StateGraph:

    START -> think -> act -> observe -> think -> ... -> answer -> END

- think:   deterministic rule-based planner; picks the next tool
- act:     executes exactly the chosen tool, nothing else
- observe: records the tool's real result into state and the trace
- answer:  composes the final answer from observed facts only

Honest labels: NO LLM (the "brain" is a rule-based planner), no network
calls, no API keys, no secrets. Deterministic code owns every number.
Data is PRACTICE / SIMULATED only — the six rows bundled in
parcels.json, copied from Will's local practice DB. Portfolio demo by
William K. Chase / ITC Consultance LLC. NOT course submission material.

Tools (both deterministic, both read/compute only):
- parcel_lookup(address): lookup in the bundled parcels.json. Returns
  the matching row or "not found" — never invents data.
- mao_check(arv, repairs): Will's underwriting rule,
  MAO = 0.70 x ARV - repairs - 10,000, computed with exact fractions.

The core logic (run_alfred) is importable WITHOUT gradio installed;
gradio is only imported inside build_demo().
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import List, Optional, TypedDict

try:
    from langgraph.graph import StateGraph, START, END

    MODE = "langgraph"
except Exception:  # pragma: no cover - exercised only without the package
    StateGraph = START = END = None
    MODE = "adapter"

DATA_PATH = Path(__file__).resolve().parent / "parcels.json"

MAX_STEPS = 6  # hard cap on act/observe cycles per run


# ---------------------------------------------------------------- data

def load_parcels() -> List[dict]:
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def parcel_choices() -> List[str]:
    return [row["address"] for row in load_parcels()]


# ---------------------------------------------------------------- tools
# Deterministic code owns all numbers. The planner never does arithmetic
# and never invents a value: tools return real rows or exact figures.

def parcel_lookup(address: str) -> dict:
    """Lookup in the bundled practice data. Returns the matching parcel
    row, or {"found": False} — never a fabricated row."""
    wanted = address.strip().lower()
    for row in load_parcels():
        if row["address"].strip().lower() == wanted:
            return {"found": True, "address": row["address"],
                    "city": row["city"], "status": row["status"],
                    "arv": row["arv"], "asking": row["asking"]}
    return {"found": False, "address": address}


def mao_check(arv: int, repairs: int) -> dict:
    """Will's underwriting rule: MAO = 0.70 x ARV - repairs - 10,000.
    Exact fraction arithmetic (7/10), no float rounding surprises."""
    mao = int(Fraction(7, 10) * int(arv)) - int(repairs) - 10_000
    return {"arv": int(arv), "repairs": int(repairs), "mao": mao}


TOOLS = {"parcel_lookup": parcel_lookup, "mao_check": mao_check}


def money(value) -> str:
    return f"${int(value):,}"


# ---------------------------------------------------------------- state

class AlfredState(TypedDict, total=False):
    # Input
    task: str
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
    status: str                 # running | answered | capped


def _trace(state: AlfredState, kind: str, text: str) -> List[dict]:
    return list(state.get("trace", [])) + [{"kind": kind, "text": text}]


# ---------------------------------------------------------------- nodes

def think_node(state: AlfredState) -> dict:
    """Rule-based planner. Decides the single next step from what has
    been observed so far; never computes numbers, never invents data."""
    steps = state.get("steps", 0)
    max_steps = state.get("max_steps", MAX_STEPS)
    address = state.get("address")
    repairs = state.get("repairs")

    if steps >= max_steps:
        thought = (f"Step cap ({max_steps}) reached — stop and answer "
                   "with what has been observed.")
        pending_tool, pending_args = None, {}
    elif not state.get("parcel_checked"):
        if address is None:
            thought = ("The task names no street address, so there is "
                       "nothing to look up — answer with that.")
            pending_tool, pending_args = None, {}
        else:
            thought = (f"I don't know anything about {address} yet. "
                       "First step: look it up in the bundled practice "
                       "data.")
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
        result = parcel_lookup(args["address"])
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
                    "(bundled practice data row).")
        else:
            text = (f"No parcel found for {result.get('address')!r} in "
                    "the bundled practice data. Not found — no data "
                    "invented.")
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


def answer_node(state: AlfredState) -> dict:
    """Compose the final answer from observed facts only."""
    capped = state.get("steps", 0) >= state.get("max_steps", MAX_STEPS) \
        and not (state.get("parcel_checked") and
                 (state.get("repairs") is None or state.get("mao_checked")))
    parcel = state.get("parcel") or {}
    if not state.get("parcel_checked"):
        answer = ("I couldn't run a lookup — no street address was "
                  "given. Nothing was looked up and no numbers were "
                  "invented.")
    elif not parcel.get("found"):
        answer = (f"The bundled practice data has no parcel at "
                  f"{state.get('address')}. Not found — so there is no "
                  "ARV, no asking price, and no MAO to report. "
                  "(Practice/simulated data only.)")
    else:
        parts = [f"{parcel['address']}, {parcel['city']} — status "
                 f"{parcel['status']}, ARV {money(parcel['arv'])}"]
        asking = parcel.get("asking")
        parts.append(f"asking {money(asking)}" if asking is not None
                     else "asking not listed")
        answer = ", ".join(parts) + " (practice data)."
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
    return {"final_answer": answer,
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


def _run_adapter(address, repairs, max_steps):
    """Deterministic local runner: identical state, nodes, and edges."""
    state: AlfredState = {"task": "", "address": address,
                          "repairs": repairs, "max_steps": max_steps,
                          "steps": 0, "trace": [], "status": "running"}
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


def format_trace(state: dict) -> str:
    lines = []
    for entry in state.get("trace", []):
        lines.append(f"[{entry['kind']}] {entry['text']}")
    return "\n".join(lines)


# ------------------------------------------------------------- core API
# Importable and callable WITHOUT gradio installed. The Gradio layer
# below is a thin wrapper over run_alfred.

def run_alfred(address, repairs=None, max_steps: int = MAX_STEPS) -> dict:
    """Run one evaluation through the Thought -> Action -> Observation
    loop. Returns the final state dict (trace, final_answer, status,
    plus a rendered trace_text)."""
    address = (address or "").strip() or None
    if repairs is not None:
        repairs = int(repairs)
    task = ""
    if address is not None:
        task = (f"What do we know about {address}, and what's the max "
                "allowable offer"
                + (f" if repairs were {money(repairs)}?"
                   if repairs is not None else "?"))
    initial: AlfredState = {"task": task, "address": address,
                            "repairs": repairs, "max_steps": max_steps,
                            "steps": 0, "trace": [], "status": "running"}
    if MODE == "langgraph":
        result = dict(_get_graph().invoke(initial))
    else:
        result = _run_adapter(address, repairs, max_steps)
    result["trace_text"] = format_trace(result)
    return result


def run_for_ui(address, repairs):
    """Gradio handler: returns (trace_text, final_answer)."""
    result = run_alfred(address, repairs)
    return result["trace_text"], result["final_answer"]


# ---------------------------------------------------------- Gradio UI

def build_demo():
    import gradio as gr

    with gr.Blocks(title="Alfred — LangGraph Twin") as demo:
        gr.Markdown(
            "# Alfred — LangGraph Twin\n"
            "The Hugging Face Agents Course's first-agent exercise "
            "(Alfred, built with smolagents) rebuilt as an explicit "
            "LangGraph **think → act → observe** loop. The brain is a "
            "deterministic rule-based planner — **no LLM** — and "
            "deterministic code owns every number.\n\n"
            "**Practice / simulated data only.** Portfolio demo by "
            "William K. Chase, ITC Consultance LLC. Not course "
            "submission material."
        )
        with gr.Row():
            address_in = gr.Dropdown(
                choices=parcel_choices(),
                value="1810 W Erie Ave",
                allow_custom_value=True,
                label="Property address (practice data — or type any "
                      "address)",
            )
            repairs_in = gr.Number(
                value=30000, precision=0, minimum=0,
                label="Repairs estimate ($)",
            )
        run_btn = gr.Button("Run Alfred", variant="primary")
        trace_out = gr.Textbox(
            label="Thought → Action → Observation trace", lines=12,
            interactive=False,
        )
        answer_out = gr.Textbox(
            label="Final answer", lines=4, interactive=False,
        )
        run_btn.click(fn=run_for_ui, inputs=[address_in, repairs_in],
                      outputs=[trace_out, answer_out])
    return demo


if __name__ == "__main__":
    build_demo().launch()
