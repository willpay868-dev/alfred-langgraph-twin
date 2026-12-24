# Build Report — Alfred Twin (LangGraph) — Dec 23, 2026

**What was built:** A small LangGraph twin of the Hugging Face Agents
Course Unit 1 "build your first agent (Alfred)" exercise, in a new
`alfred_twin/` folder inside `itc-langgraph-port/`. It mirrors the
course's Thought → Action → Observation cycle as explicit graph nodes
so Will can compare smolagents and LangGraph side by side. This is
Will's own ITC portfolio work, **not course submission material**.

**Hard limits held:** local only; no deployments; no network calls; no
credentials (the planner is rule-based — no LLM anywhere); no sends;
no existing repo files modified; the Hugging Face account/course
untouched; practice/simulated data only (Will's SQL practice DB).

## Files added (4, all new — nothing existing touched)

- `alfred_twin/alfred.py` — StateGraph with nodes **think** (rule-based
  planner), **act** (executes the one chosen tool), **observe** (writes
  the tool's real result into state), **answer** (final answer from
  observed facts only). Loop think→act→observe until answered or the
  step cap (6) routes to answer. Tools: `parcel_lookup` (read-only
  practice-DB query, returns the row or "not found") and `mao_check`
  (MAO = 0.70 × ARV − repairs − $10,000, exact fraction arithmetic).
  Real LangGraph when importable, adapter runner with identical
  nodes/edges otherwise; `MODE` records which ran (`langgraph` here).
- `alfred_twin/test_alfred.py` — 9 pytest tests.
- `alfred_twin/README.md` — one-page explainer with the mappings below.
- `alfred_twin/BUILD-REPORT-2026-12-23.md` — this report.

## Concept mapping (course "What is an Agent?" page → this build)

- **Brain** (AI model: reasoning + planning) → the twin's **planner**
  (the `think` node). Rules stand in for the LLM: look up before
  computing, compute only from an observed ARV, stop when answered.
- **Body** (capabilities + tools) → the twin's **tools**
  (`parcel_lookup`, `mao_check`), executed by the `act` node.
  **Actions ≠ Tools:** one action can use several tools — the single
  action "evaluate this parcel" uses both tools in sequence.
- **Agency spectrum** (smolagents conceptual guide): the twin is a
  **Multi-step Agent (★★☆)** — its output controls iteration and
  program continuation (the think→act→observe while-loop, step count
  decided inside the loop). For contrast, Will's ITC four-agent loop
  (Klaus/Dan/Becky/Chandler) sits at the **Multi-Agent tier (★★★)** —
  one agentic workflow triggering another.

## Test results (exact, run Dec 23, 2026, repo `.venv`, pytest 9.2.0)

- **New tests: 9/9 passed** (`pytest alfred_twin/test_alfred.py`):
  exact Erie Ave row values; unknown address → not found; MAO math
  exact (185000, 30000 → 89500, plus two more cases); demo task runs
  end-to-end and terminates (2 cycles, status "answered"); trace is
  Thought/Action/Observation in exact order; unknown-address run stops
  gracefully with no invented numbers; step cap (max_steps=1) ends the
  run after exactly one cycle with a final answer; default cap is 6;
  MODE == "langgraph".
- **Existing suite, unchanged: 60/60 passed** (the five pre-existing
  test files run on their own).
- **Full repo pytest run (existing + new): 69/69 passed.**
- Repo-convention check `unittest discover`: 22 tests, OK (it covers
  the root modules; the twin's tests are pytest-style per the brief
  and run under pytest as above).
- No pass-forcing: every test asserts on the graph's actual returned
  state and can fail; no skips, no mocks of the code under test.

## Demo run — actual trace output (verbatim)

```
Alfred — LangGraph twin of the HF Agents Course Unit 1 exercise
LOCAL ONLY · practice/simulated data · nothing deployed · MODE: langgraph
Task: What do we know about 1810 W Erie Ave, and what's the max allowable offer if repairs were $30,000?
------------------------------------------------------------------------
[Thought] I don't know anything about 1810 W Erie Ave yet. First step: look it up in the practice DB.
[Action] parcel_lookup(address='1810 W Erie Ave')
[Observation] 1810 W Erie Ave, Philadelphia — status WARM, ARV $185,000, asking $142,000 (practice DB row).
[Thought] I have the parcel (ARV $185,000) and the task gives repairs of $30,000. Next step: run the MAO rule — the tool does the math, not me.
[Action] mao_check(arv=185000, repairs=30000)
[Observation] MAO = 0.70 x $185,000 - $30,000 - $10,000 = $89,500 (exact, from the mao_check tool).
[Thought] Everything the task asks for has been observed. Time for the final answer.
[Final] 1810 W Erie Ave, Philadelphia — status WARM, ARV $185,000, asking $142,000 (practice DB). With repairs of $30,000, MAO = 0.70 x $185,000 - $30,000 - $10,000 = $89,500. The $142,000 asking is $52,500 above the $89,500 MAO, so it would not PASS the gate.
```

The trace matches the brief's expected trace step for step, including
the verdict: the $142,000 asking is above the $89,500 MAO, so the
parcel would not PASS Will's gate.

## Failed or skipped — stated plainly

- **Nothing failed.** All 9 new tests and all 60 pre-existing tests
  pass; the demo ran clean on the first execution.
- **Deliberately not done** (per brief): no LLM integration (Anthropic
  key expired; repo pattern is deterministic-local), no Gradio Space /
  publishing step (that is the course's smolagents path, and this twin
  is not course material), no changes to `requirements.txt` (the twin
  needs only `langgraph` + stdlib, both already present), no edits to
  any existing repo file.
