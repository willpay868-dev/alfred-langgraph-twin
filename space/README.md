---
title: Alfred — LangGraph Twin
sdk: gradio
sdk_version: 6.34.0
app_file: app.py
license: apache-2.0
---

# Alfred — LangGraph Twin

The Hugging Face Agents Course (Unit 1) has you build a first agent
named **Alfred** with smolagents, following the Thought → Action →
Observation cycle. This Space is that exercise's concept **rebuilt in
LangGraph** — the loop drawn explicitly as graph nodes
(`think → act → observe → think …`) instead of hidden inside a
framework class — so the two approaches can be compared side by side.

Built by **William K. Chase / ITC Consultance LLC** as a portfolio
piece.

## Honest labels — read these first

- **Deterministic demo, no LLM.** The "brain" is a rule-based planner;
  deterministic code owns every number. No network calls, no API keys,
  no secrets.
- **PRACTICE / SIMULATED data only.** The six parcels bundled in
  `parcels.json` come from a local practice database. They are not
  live listings and no figure here is a real offer.
- **Local-demo portfolio piece — NOT course submission material.**

## What it does

Pick a practice address (or type any address) and a repairs estimate,
then press **Run Alfred**. Alfred:

1. **Thinks** about what it needs and picks one tool.
2. **Acts** — runs exactly that tool:
   - `parcel_lookup(address)` — looks the address up in the bundled
     practice data; returns the row or an honest "not found".
   - `mao_check(arv, repairs)` — Will's underwriting rule,
     **MAO = 0.70 × ARV − repairs − $10,000**, computed with exact
     fraction arithmetic.
3. **Observes** the tool's real result, writes it into state, and
   loops until the task is answered (hard cap: 6 cycles).

The full Thought / Action / Observation trace is shown for every run,
and the final answer is composed from observed facts only. Example:
1810 W Erie Ave (WARM, ARV $185,000, asking $142,000) with $30,000
repairs → MAO $89,500 → the asking sits above the MAO, so it would not
PASS the gate.

## Files

- `app.py` — the LangGraph StateGraph, the two tools, the planner,
  and the Gradio UI (core logic importable without gradio)
- `parcels.json` — the six bundled practice parcel rows
- `requirements.txt` — gradio + langgraph, pinned
