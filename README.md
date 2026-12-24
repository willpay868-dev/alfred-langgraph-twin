# Alfred Twin — the HF Course's First Agent, Rebuilt in LangGraph

**What it is:** The Hugging Face Agents Course (Unit 1) has you build a
first agent named **Alfred** with smolagents, following the
Thought → Action → Observation cycle. This is the same exercise rebuilt
in Will's own stack — a LangGraph `StateGraph` — so the two approaches
can be compared side by side. It is an ITC portfolio piece.

**Honest labels: LOCAL ONLY · practice/simulated data · nothing
deployed · NOT course submission material.** No LLM, no network calls,
no credentials. The "brain" is a deterministic rule-based planner, the
same pattern as the rest of this repo: deterministic code owns every
number; the planner only decides which tool runs next.

## Concept mapping — the course's "What is an Agent?" page → this build

The course page breaks an agent into a **Brain** and a **Body**:

| Course concept | In this twin |
|---|---|
| **Brain** — the AI model: reasoning + planning, decides what to do next | The **planner** in the `think` node. In smolagents the LLM does this; here plain rules do it (look up before you compute, compute only with an observed ARV, stop when the task is answered) — same job, deterministic stand-in, no API key needed |
| **Body** — the agent's capabilities and **tools**, how it acts on the world | The twin's two tools: `parcel_lookup` (reads the practice DB) and `mao_check` (Will's MAO rule). The `act` node is the hand that uses them |
| **Actions ≠ Tools** | One *action* can use several tools. Here the single action "evaluate this parcel" uses both: `parcel_lookup` to observe the facts, then `mao_check` to decide against the gate |
| **Observation** | The `observe` node: the tool's real result written back into state before the next Thought — the agent reacts to what it actually saw, never to what it assumed |

**Where the twin sits on the agency spectrum** (from the smolagents
conceptual guide):

- ☆☆☆ Simple processor — output doesn't affect the program flow
- ★☆☆ Router — output controls a choice between fixed paths
- **★★☆ Multi-step Agent — output controls iteration and program
  continuation ← THIS TWIN.** The think → act → observe loop runs
  until the planner judges the task answered (or the step cap stops
  it); how many steps happen is decided inside the loop, not fixed
  in advance
- ★★★ Multi-Agent — one agentic workflow triggers another. For
  contrast: **Will's ITC four-agent loop (Klaus / Dan / Becky /
  Chandler) sits at this tier** — separate agentic workflows handing
  work to each other, with Chandler's deterministic gate and a human
  approval step on top

## smolagents ↔ LangGraph mapping

| smolagents (course) | LangGraph (this twin) |
|---|---|
| `CodeAgent`'s built-in Thought–Action–Observation loop, hidden inside the framework | The loop drawn explicitly as graph nodes: `think → act → observe → think …` |
| `@tool`-decorated functions handed to the agent | Plain Python functions (`parcel_lookup`, `mao_check`) dispatched by the `act` node |
| The model decides the next step from the prompt | The `think` node's rules decide from observed state |
| `agent.run(task)` | `run_task(task)` → `graph.invoke(state)` |
| Agent memory / step log | The `trace` list in state — every Thought, Action, Observation, and the Final answer, printed step by step |
| `final_answer` tool ends the run | The `answer` node composes the reply from observed facts only, then `END` |
| (no built-in brake) | Step cap (default 6 cycles) routes to `answer` — the loop cannot spin forever |

## The tools

- **`parcel_lookup(address)`** — read-only query of Will's practice DB
  (`~/workspace/sql-practice/practice.db`, table `parcels`). Returns
  the matching row or a clear "not found". Never invents data.
- **`mao_check(arv, repairs)`** — Will's underwriting rule:
  **MAO = 0.70 × ARV − repairs − $10,000**, computed with exact
  fraction arithmetic.

## Run it

```bash
cd ~/workspace/ai-engineer-roadmap/itc-langgraph-port
.venv/bin/python alfred_twin/alfred.py                    # demo, prints the full trace
.venv/bin/python -m pytest alfred_twin/test_alfred.py -v  # 9 tests
```

Demo task: *"What do we know about 1810 W Erie Ave, and what's the max
allowable offer if repairs were $30,000?"* — Alfred looks the parcel up
(WARM, ARV $185,000, asking $142,000), runs the MAO rule ($89,500), and
answers that the $142,000 asking sits above the MAO, so it would not
PASS the gate. All figures come from the practice DB and the MAO tool —
the planner does no arithmetic of its own.

## Files

- `alfred.py` — the StateGraph (think / act / observe / answer), the
  two tools, the rule-based planner, trace printing, adapter fallback
  if `langgraph` is not importable (`MODE` records which ran)
- `test_alfred.py` — 9 tests: exact tool values, exact MAO math, trace
  order, end-to-end demo, unknown-address honesty, step cap, mode check
- `BUILD-REPORT-2026-12-23.md` — build record with verified test counts
