# Alfred Twin — the HF Course's First Agent, Rebuilt in LangGraph

**What it is:** The Hugging Face Agents Course (Unit 1) has you build a
first agent named **Alfred** with smolagents, following the
Thought → Action → Observation cycle. This is the same exercise rebuilt
in Will's own stack — a LangGraph `StateGraph` — so the two approaches
can be compared side by side. It is an ITC portfolio piece.

**Honest labels: LOCAL ONLY · practice/simulated data · not
production · NOT course submission material.** No LLM, no network calls,
no credentials. The "brain" is a deterministic rule-based planner, the
same pattern as the rest of this repo: deterministic code owns every
number; the planner only decides which tool runs next.

## Status — honest labels

- **Portfolio-grade demo — not production.** The Python app is not
  hosted or deployed as a service. No client work, no revenue, no
  offers: Alfred screens practice parcels and reports; it takes no
  action in the world.
- **Data:** practice/simulated parcels only — Will's SQL practice DB
  inside his workspace; the identical six rows ship as
  `fixtures/parcels.json`, so CI and fresh clones run the same data.
- **Live demo:** the Muse Space "Alfred — LangGraph Twin Live Demo"
  runs the same loop over the same six parcels as a browser demo
  surface — a demo of this code, not a hosted deployment of it.
- **Gate contract:** every run ends in a deterministic gate verdict
  that can BLOCK with named reasons (`asking_above_mao`,
  `parcel_not_found`, …). A PASS is a screening result only; any
  real-world step requires a named human's approval. Alfred approves
  nothing itself.
- **Measured (Dec 27, 2026):** 13/13 pytest tests · 12/12 golden eval
  cases — including the traps: a parcel that must block, an unknown
  address, a step-capped run, and a traceability check that fails any
  answer containing a number that doesn't trace to an observed fact ·
  CI (ruff + bandit + pytest + eval) runs on every push — see the
  Actions tab.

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
pip install -r requirements.txt
python alfred.py                    # demo, prints the full trace
python -m pytest test_alfred.py -v  # 13 tests
python eval/run_eval.py             # golden eval — 12 cases, exit 0 = all pass
```

Data source: inside Will's workspace the tools read his practice DB
(`~/workspace/sql-practice/practice.db`); anywhere else the default
falls back to a temp DB built from `fixtures/parcels.json` — the same
six practice rows. Set `ALFRED_DB_PATH` to point at another parcels DB.

Demo task: *"What do we know about 1810 W Erie Ave, and what's the max
allowable offer if repairs were $30,000?"* — Alfred looks the parcel up
(WARM, ARV $185,000, asking $142,000), runs the MAO rule ($89,500), and
answers that the $142,000 asking sits above the MAO, so it would not
PASS the gate. All figures come from the practice DB and the MAO tool —
the planner does no arithmetic of its own.

## Files

- `alfred.py` — the StateGraph (think / act / observe / answer), the
  two tools, the rule-based planner, the deterministic gate verdict,
  trace printing, adapter fallback if `langgraph` is not importable
  (`MODE` records which ran)
- `test_alfred.py` — 13 tests: exact tool values, exact MAO math,
  trace order, end-to-end demo, unknown-address honesty, step cap,
  mode check, gate verdicts with named block reasons
- `eval/golden_cases.json` + `eval/run_eval.py` — 12 golden cases
  (incl. traps) with a per-answer traceability check
- `fixtures/parcels.json` — the six practice parcels, identical to
  Will's practice DB, so tests and eval run anywhere
- `pyproject.toml` + `.github/workflows/ci.yml` — ruff (pinned
  classic rule set), bandit, pytest, and the golden eval in CI
- `BUILD-REPORT-2026-12-23.md` — original build record with verified
  test counts
- `FLAGSHIP-UPGRADE-2026-12-27.md` — the flagship-standard upgrade
  record (gate contract, eval suite, CI)
