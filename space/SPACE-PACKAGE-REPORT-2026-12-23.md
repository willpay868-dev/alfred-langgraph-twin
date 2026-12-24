# Alfred Twin — Hugging Face Space Package Report — 2026-12-23

**Status: packaged and verified locally. NOT published.** Nothing was
uploaded to Hugging Face; no token was used; no account was touched.
The publish step is a separate, later action for Will.

## What was built

New folder `alfred_twin/space/` inside
`~/workspace/ai-engineer-roadmap/itc-langgraph-port/` — 4 new files,
**zero existing files modified** (verified by mtime: the twin's source
files still carry their 2026-12-24 04:18–04:19 UTC build timestamps,
before this packaging session's first write at 04:26 UTC; the only
byproduct was pytest's own `.pytest_cache` from running the tests).

| File | Contents |
|---|---|
| `app.py` | Gradio app wrapping the twin's think → act → observe loop. Core logic (`run_alfred`, `run_for_ui`) is importable **without gradio installed** — gradio is imported only inside `build_demo()`, and the server launches only under `if __name__ == "__main__"`. UI: title "Alfred — LangGraph Twin"; address input = dropdown of the 6 bundled practice addresses with custom values allowed (free text), repairs = number input, default 30000; outputs = full Thought/Action/Observation trace + final answer; "Run Alfred" button. `parcel_lookup` reads the bundled `parcels.json` (no absolute-path DB); `mao_check` unchanged — MAO = 0.70 × ARV − repairs − $10,000, exact fraction arithmetic. No LLM, no network calls, no API keys, no secrets; runs on free CPU. |
| `parcels.json` | All 6 rows of `parcels` copied exactly from `~/workspace/sql-practice/practice.db` (opened read-only; DB unmodified). |
| `requirements.txt` | `gradio==6.34.0`, `langgraph==1.3.5` — minimal. |
| `README.md` | Space README with HF frontmatter (title "Alfred — LangGraph Twin", `sdk: gradio`, `sdk_version: 6.34.0`, `app_file: app.py`, `license: apache-2.0`) and honest labels in the body: LangGraph twin of the HF Agents Course "Alfred" exercise concept, by William K. Chase / ITC Consultance LLC; deterministic, rule-based planner, no LLM; PRACTICE/SIMULATED data only; portfolio piece, **not course submission material**. |

## Data rows bundled (exact values from the practice DB)

| id | address | city | status | arv | asking |
|---|---|---|---|---|---|
| 1 | 4927 N 13th St | Philadelphia | HOLD | 260000 | null |
| 2 | 2730 N American St | Philadelphia | HOLD | 2983900 | null |
| 3 | 1810 W Erie Ave | Philadelphia | WARM | 185000 | 142000 |
| 4 | 5522 Market St | Philadelphia | WARM | 210000 | 160000 |
| 5 | 902 E 105th St | Cleveland | WARM | 120000 | 88000 |
| 6 | 7714 Cedar Ave | Cleveland | COLD | 95000 | 99000 |

## Versions

- **gradio 6.34.0** — verified as the current stable release on PyPI
  (queried 2026-12-23). NOT installed in the repo `.venv`.
- **langgraph 1.3.5** — the version installed and exercised in the
  repo `.venv`.

## Verification performed (repo `.venv`, 2026-12-23)

1. **Core logic executed and asserted** (script run against
   `space/app.py`, imported without gradio — proving the import
   guard works):
   - `run_alfred("1810 W Erie Ave", 30000)` → trace kinds in order:
     Thought, Action, Observation, Thought, Action, Observation,
     Thought, Final. First Observation: WARM, ARV $185,000, asking
     $142,000. MAO Observation: **$89,500**. Final answer states the
     $142,000 asking is **$52,500 above** the $89,500 MAO and **would
     not PASS the gate**. Status: answered. **All assertions passed.**
   - `run_for_ui` returns (trace_text, final_answer) with the same
     content.
   - Unknown address ("999 Nowhere Blvd") → honest not-found final
     answer, no MAO, no invented numbers.
   - Second row ("902 E 105th St", repairs 0) → MAO exactly $74,000,
     asking $14,000 above, would not PASS.
2. **Twin's existing tests re-run:** `pytest alfred_twin/test_alfred.py`
   → **9 passed**. Unbroken.
3. **Gradio layer:** could **not** be executed locally — gradio is
   not installed in the repo `.venv` and nothing was installed. The
   UI code uses standard Gradio Blocks components (Dropdown with
   `allow_custom_value=True`, Number, Button, Textbox) against the
   verified pinned version 6.34.0; its first real execution will be
   the Space build itself. The non-UI core it calls is fully verified
   above.

## Exact settings for the publish step (when Will says go)

- **Owner:** Npwill
- **Space name:** `alfred-langgraph-twin`
  (full id: `Npwill/alfred-langgraph-twin`)
- **SDK:** Gradio (sdk_version 6.34.0, from the README frontmatter)
- **Visibility:** Public
- **Hardware:** free CPU (default CPU basic — the app needs nothing
  more)
- **Contents to upload:** exactly the 4 files in this `space/` folder
  (`app.py`, `parcels.json`, `requirements.txt`, `README.md`)
- **Secrets / env vars:** none — the app takes no keys and makes no
  network calls

## Labels that must survive publishing

The Space README and the in-app header both state: deterministic
demo, rule-based planner (no LLM); practice/simulated data only;
portfolio piece by William K. Chase / ITC Consultance LLC; **not
course submission material**.
