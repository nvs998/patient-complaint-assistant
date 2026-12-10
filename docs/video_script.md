# Video script: Patient Complaint Assistant (target 16 minutes)

Record with screen and voice (Teams or OBS), then upload to Microsoft Stream. Before you submit,
open the link in a private window and check that faculty can play it.
Keep your face camera on during the intro if possible: the brief says each member must be "individually identified".

**Before recording:** open VS Code on the repo, a terminal in the repo root, and run
`python scripts/run_scenarios.py` once. If you're using Ollama, start it beforehand (`ollama serve`)
and warm the model up by sending one message, so the first reply isn't slow on camera.
Delete `runtime/` so the ticket numbers start at CMP-2026-0001.

| Time | Section | What to show | What to say (in your own words) |
|---|---|---|---|
| 00:00–01:00 | Intro | Title slide or README | "I'm Naveen Soni, registration number …, Group 149. Our allocated project is the Patient Complaint Assistant. I'm the only member of this group, so I'll demonstrate all four modules." Then state the problem in one sentence. |
| 01:00–02:30 | Repo tour and startup | GitHub repo page with the `assignment-1` tag; VS Code file tree; terminal: `pip install -r requirements.txt`, `streamlit run app_streamlit.py` | Explain the folders (data, src/pca/nlu, dialogue, services, tests, scripts). Point at the architecture diagram in the README: "the LLM only reads, Python decides". |
| 02:30–06:00 | **M1: NLU** | `src/pca/nlu/rules.py` (`extract`), `dates.py` (`parse_date`), `llm.py` (`_merge`, grounding check). Terminal: `python chat.py --debug` with the UC1 message. Then `python scripts/evaluate_nlu.py` (and the Ollama version if available) | Show that one message fills 5 slots. Design decision: IDs and dates come from rules, never the model. Show the hallucinated-ID test. **Challenge:** emergency vs past symptoms ("chest pain right now" vs "came for chest pain last week"). |
| 06:00–09:30 | **M2: Dialogue manager and state** | `manager.py` (`apply_updates`, `resolve_visit`, `_next_question`), `state.py` (`clear_visit`). Streamlit: run **UC3** (correction) and **UC2** (ambiguous visit) with the sidebar state panel open | Point at `visit_id` changing from V20001 to V20011 in the state panel and the "Changes you made" line. Design decision: slot dependencies. **Challenge:** stale visit after a date correction. |
| 09:30–12:30 | **M3: Mock services and errors** | `mock_backend.py` (`TicketService.create`, `ServiceHealth`), `manager.py::_submit`. Streamlit: run **UC4** and switch on "Simulate back-end outage" before saying yes; then switch it off and say yes. Open `runtime/tickets.json` | Show the "NOT been filed" message, then exactly one ticket in the JSON file. Design decision: confirmation gate + read-back. **Challenge:** duplicate tickets on retry, solved with an idempotency key. |
| 12:30–15:00 | **M4: Interface, tests and evaluation** | `app_streamlit.py`, `responses.py`; terminal: `python -m pytest` (61 passed), `python scripts/run_scenarios.py` (5 PASS); open `transcripts/rules/summary.md`. Streamlit: **UC5** (medical-advice refusal + ticket status) | Explain the test table and the two negative-test groups. **Challenge:** reproducible relative dates, solved with `PCA_TODAY`. |
| 15:00–16:00 | Wrap-up | Limitations slide/section in the report | Two or three limitations, then the Phase II plan (RAG over policy, OTP security, AgentOps, multilingual). Thank you. |

**Make sure all five use cases appear:** UC1 (M1 section), UC2 and UC3 (M2), UC4 (M3), UC5 (M4).

After recording, copy the real start and end times of each module section into the contribution
matrix in the report (Section 11).
