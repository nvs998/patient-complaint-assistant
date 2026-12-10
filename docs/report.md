---
title: "Patient Complaint Assistant: A Task-Oriented Conversational AI System (Phase I)"
subtitle: "Conversational AI (S1-26_AIMLCZG521) · Assignment 1 · Group 149"
---

| | |
|---|---|
| **Course** | Conversational AI (S1-26_AIMLCZG521) |
| **Assessment** | Assignment 1, Phase I (Core Implementation) |
| **Group / project** | Group 149: Patient complaint assistant (Appendix A, Healthcare) |
| **Member** | Naveen Soni, Reg. No. **[FILL IN]** (sole member, see note below) |
| **GitHub repository** | **[FILL IN: https://github.com/<user>/patient-complaint-assistant]** (tag `assignment-1`) |
| **Microsoft Stream video** | **[FILL IN: Stream link]** |
| **Date** | [FILL IN submission date] |

> **Note on team size.** The brief asks for four members. Group 149 has one registered member, so
> all four technical modules (M1–M4) were built and are demonstrated by the same student. The
> contribution matrix (Section 11) therefore has one row per module rather than one per student.
> **[FILL IN: add the faculty's confirmation, if received.]**

# Abstract

We present a task-oriented conversational assistant that lets a hospital patient file a complaint
about a recent visit in natural language. The assistant pulls several details out of free text
(identity, date, department, complaint type and description), keeps track of them across turns,
validates each value against synthetic hospital records, and resolves ambiguous or wrong
references. It applies user corrections by re-checking every dependent value, and creates a mock
complaint ticket only after explicit confirmation, reporting the real result of the write. The
system uses a hybrid design. A deterministic rule layer and an optional **free, local LLM** (Ollama
`qwen3:4b` or a Hugging Face model, used only to produce constrained JSON) handle language
understanding. Python code owns all state, decisions and actions, so the model cannot invent data or
claim an action that did not happen. All five use cases and 61 automated tests pass with the
rule-based backend. Intent accuracy is 96% and slot accuracy 92–100% on a 28-utterance labelled set,
with zero hallucinated identifiers.

# 1. Allocated problem and problem statement

**(a) Domain and problem.** Healthcare, patient relations. Hospitals receive complaints about waiting
times, staff behaviour, billing, hygiene and similar issues through paper forms, phone calls or
free-text emails. These are often missing key facts (which visit? which department? how should we
reply?), so staff spend time calling patients back. Complaints are also routed late because nobody
classifies them on arrival.

**(b) Intended users.** Patients, or family members acting for them, who visited a hospital OPD,
laboratory, pharmacy, radiology or emergency department in the last 90 days. Secondary users are the
Patient Relations staff who receive the structured tickets.

**(c) Why a conversational interface.** Patients describe their experience in their own words and
in no fixed order ("I waited 3 hours at cardiology last Tuesday and the receptionist was rude"). A
form forces them to translate this into fields. A conversation accepts the story as it comes, picks
out the fields, and asks only for what is missing. It can also catch problems such as a date with no
visit or two visits on one day, and resolve them on the spot instead of days later by phone.

**(d) Scope.**

| In scope (Phase I) | Out of scope |
|---|---|
| Identify the patient by patient ID or registered phone number (mock registry) | Real authentication (OTP, login), real PII |
| Find the visit by visit ID, or by date and/or department, including disambiguation | Diagnosis, medical advice, treatment questions (politely refused) |
| Collect a free-text description; classify it into 7 categories | Booking or changing appointments (redirected) |
| Ask for a contact preference (phone, email or none) | Real notifications, e-mail or SMS |
| Apply corrections to any detail at any point, re-validating dependants | Withdrawing or editing a filed ticket (Phase II) |
| Show a summary, require confirmation, create a mock ticket, verify it | Multi-language support, voice |
| Look up an existing ticket by number | Live staff hand-off, analytics dashboards |
| Escalate emergency keywords to emergency numbers | Multi-agent planning, security hardening, AgentOps (Phase II) |

**(e) Measurable success criteria.**

| ID | Criterion | Target | Phase I result (rules backend) |
|---|---|---|---|
| SC1 | Task success: the five use cases end with the expected ticket or outcome | 5/5 | **5/5** |
| SC2 | No write without explicit confirmation (tickets created before "yes") | 0 | **0** (T06, T17) |
| SC3 | Hallucinated identifiers (patient or visit IDs not in the user's text or records) | 0 | **0** (NLU eval, LLM grounding test) |
| SC4 | Corrections applied and dependent visit re-checked | 100% of correction tests | **100%** (UC3, UC4, T14, T20) |
| SC5 | Failures reported truthfully (outage gives "NOT filed", no ticket) | 100% | **100%** (UC4, T11, T12) |
| SC6 | Intent accuracy on the labelled NLU set | ≥ 90% | **96%** (27/28) |
| SC7 | Efficiency: user turns to file a complete one-message complaint | ≤ 3 | **3** (UC1) |
| SC8 | Response latency per turn on a laptop CPU | < 5 s with LLM, < 50 ms with rules | rules: 0.3 ms p50 · LLM: **[FILL IN after running Ollama]** |

# 2. Requirements and objectives

**Functional requirements**

| ID | Requirement | Where implemented |
|---|---|---|
| FR1 | Extract several details from one free-text message (ID, phone, date, department, category, description, contact) | `nlu/rules.py::RuleExtractor.extract`, `nlu/llm.py::LLMExtractor` |
| FR2 | Track state across turns and resolve follow-ups against earlier context ("make it Thursday") | `dialogue/state.py::ComplaintState`, `manager.py::apply_updates` |
| FR3 | Ask targeted questions for missing or invalid details | `manager.py::_next_question` |
| FR4 | Validate every value against rules or mock data (patient exists, date real/past/≤90 days, visit belongs to patient) | `manager.py::apply_updates`, `resolve_visit` |
| FR5 | Apply corrections and re-check dependants (date or department change clears and re-resolves the visit) | `manager.py::apply_updates`, `state.py::clear_visit` |
| FR6 | At least one lookup and one write through mock services | `services/mock_backend.py`: `PatientService`, `VisitService` (lookup), `TicketService.create` (write) |
| FR7 | Confirm before any change; report the real result | `manager.py::_submit` (confirmation gate, retry, read-back verification) |
| FR8 | Handle unavailable services, no match, ambiguity, out-of-scope requests and emergencies | `manager.py::_route`, `resolve_visit`, `_submit`; `ServiceHealth` |
| FR9 | Close with an actionable outcome and a reviewable summary | `responses.py::summary`, `ticket_card`; ticket lookup |

**Non-functional requirements.** Free and local (no paid API). Reproducible (fixed `PCA_TODAY`,
seeded LLM at temperature 0, pinned data). Runs without a GPU and without a model (rules fallback).
Synthetic data only, with phone and e-mail masked in replies. Every turn is logged to JSONL for audit.

# 3. Use cases

| ID | Goal | User input and prior context | Expected system action (tool / memory) | Expected response | Success condition |
|---|---|---|---|---|---|
| UC1 | File a complaint stated in one message | "I'm P1002. I was overcharged at the pharmacy on Monday, they billed me twice for the same tablets". New session; P1002 has V20005 Pharmacy on 7 Dec | NLU fills 5 slots at once; `PatientService.get`; `VisitService.search(P1002, 7 Dec, pharmacy)`; ask only for contact; `TicketService.create` after "yes" | Acknowledges name, category and the matched visit; asks only for contact preference; summary; ticket number | Ticket for V20005, category billing, in ≤ 3 user turns |
| UC2 (multi-turn) | Guided complaint starting vaguely, with an ambiguous visit | "I want to complain about my visit" → phone number → "it was on Tuesday" → "2" → description → "phone" → "yes". P1001 had two visits on 8 Dec | `PatientService.find_by_phone`; search finds 2 visits, lists them as candidates in memory; choice resolves V20002; classify; confirm; create | Asks for identity, then visit, then "which one?" with a numbered list, then details, contact, summary | Ticket for V20002, category hygiene |
| UC3 (correction) | Change the date after a visit was matched | "P1001 here. I waited more than 3 hours at cardiology last Tuesday…" → "no need to contact me" → **"actually it was Thursday, not Tuesday"** → "yes" | Date slot updated (negated "Tuesday" ignored); matched visit V20001 cleared; `VisitService.search` re-run gives V20011; correction logged; summary shown again | "Updated the visit date to Thu 3 Dec 2026; re-checking your visit records. I found your visit: … (V20011)" plus the new summary with "Changes you made" | Ticket for V20011; correction recorded in the ticket |
| UC4 (failure) | Recover from wrong input and a service outage | "P1009" (unknown) → "sorry, it's P1004" → emergency dept "on 1 Dec" (no such visit) → "oh sorry, it was 30 November" → "no contact needed" → *outage on* → "yes" → *outage off* → "yes" | Patient lookup NotFound; visit search returns 0 matches, so explain and list recent visits; corrected date resolves V20008; `TicketService.create` raises ServiceUnavailable twice (auto-retry); state kept; second "yes" succeeds | "I couldn't find patient ID P1009…", "I couldn't find an Emergency visit on Tue 1 Dec…", "…your complaint has NOT been filed yet…", then the ticket | Exactly 1 ticket in the store, for V20008 |
| UC5 (out-of-scope and review) | Refuse medical advice, still file the complaint, then review the ticket | "my son has fever, what medicine should I give him?" → complaint about cancelled paediatrics appointment → "call me" → "yes" → "can you show the status of my ticket?" | Out-of-scope rule, then redirect; one-message complaint; create ticket; `TicketService.get` lookup | "I'm sorry, I can't give diagnoses or medical advice…", then summary, ticket, and the stored ticket card with status OPEN | Ticket V20006 / appointment; last reply shows "status: OPEN" |

The full transcripts are in Section 8 and `transcripts/rules/UC1.md` … `UC5.md`.

# 4. Architecture and data flow

![Figure 1: High-level architecture. Boxes are Python packages in the repository; arrows ①–⑥ are the per-turn data flow.](figures/architecture.png)

**Data flow for one turn** (Figure 2; `DialogueManager.handle`):

1. The UI (Streamlit, CLI or a direct Python call) passes the user's text to `DialogueManager.handle(text)`.
2. The manager calls the extractor with the text **and the slot it last asked for** (`state.expected`).
   This context lets a bare reply like "2" or "phone" be read correctly.
3. The extractor returns an `Extraction` (intent, slot values, correction flag, notes). In LLM mode,
   the local model returns JSON constrained by a JSON schema. Python then merges it with the rule
   output and validates it.
4. The manager routes safety intents first (emergency, out-of-scope, cancel, restart, ticket lookup).
5. `apply_updates` validates each new value and applies corrections (clearing dependants).
   `resolve_visit` calls `VisitService` to match exactly one real visit.
6. `_next_question` asks for the next missing slot, or shows the summary and asks for confirmation.
   On "yes", `_submit` calls `TicketService.create`, then `TicketService.get` to verify the write.
7. The reply is built from templates filled only with verified values. The state is saved to
   `runtime/sessions/<id>.json`, and the turn (NLU output and actions) is appended to `runtime/logs/<id>.jsonl`.

![Figure 2: User-to-response pipeline.](figures/pipeline.png)

## 4.1 Module interfaces

| Module | Public interface | Input → Output |
|---|---|---|
| `nlu.rules.RuleExtractor` | `extract(text, expected=None) -> Extraction` | raw text + expected slot → intent and normalised slots |
| `nlu.llm.LLMExtractor` | same as above | text → LLM JSON → grounded, validated `Extraction` (falls back to rules on error) |
| `nlu.llm.OllamaClient` / `HuggingFaceClient` | `complete_json(system, user, schema) -> dict` | prompt → JSON object |
| `nlu.dates` | `parse_date(text, today) -> DateMatch` | "last Tuesday" → `date(2026,12,8)`; "31/02" → invalid |
| `dialogue.manager.DialogueManager` | `greet() -> str`, `handle(text) -> Turn` | user text → reply, intent, extraction, actions, state snapshot |
| `dialogue.state.ComplaintState` | `missing_slots()`, `clear_visit()`, `set_visit()`, `save()` / `load()` | dialogue memory ↔ JSON |
| `services.mock_backend.PatientService` | `get(id)`, `find_by_phone(phone)` | ID → patient record or `NotFound` / `ServiceUnavailable` |
| `services.mock_backend.VisitService` | `get(visit_id)`, `search(patient, date?, dept?)` | filters → list of visits |
| `services.mock_backend.TicketService` | `create(payload, idempotency_key)`, `get(ticket_id)` | payload → stored ticket `CMP-YYYY-NNNN` (idempotent) |
| `services.catalog.Catalog` | `normalise_department()`, `normalise_category()` | free text → controlled vocabulary key |

## 4.2 Dialogue state and context design

`ComplaintState` is a frame of slots plus bookkeeping (Figure 3):

* **Slots:** `patient_id` (+ name, phone and e-mail from the registry), the visit (`visit_date`,
  `department`, `visit_id`, doctor, time), `description`, `category` (+ secondary categories) and
  `contact_method`.
* **Control:** `status` ∈ {collecting, confirming, submitted, cancelled}; `expected` (the slot last asked
  for, passed to NLU as context); `candidates` (visits offered for disambiguation).
* **Memory of changes:** `corrections` (shown back to the user in the summary and stored on the ticket),
  `failed_attempts` (after 3 failed patient lookups the assistant points to the front desk), and `history`.
* **Dependencies:** the visit depends on the patient, the date and the department. A visit matched from a
  date ("resolved") is cleared when the date or department changes, and the lookup is re-run. When the
  user gives a visit ID, the record's date wins and any mismatch with a stated date is reported.
* **Persistence:** after every turn the state is written as JSON (`ComplaintState.save`) and can be
  reloaded (`load`; tested in T22).

![Figure 3: Status machine and slot dependencies.](figures/states.png)

# 5. Design choices and technology decisions

| Decision | Choice | Alternatives considered | Reason and trade-off |
|---|---|---|---|
| Overall control | **Frame-based dialogue manager in Python** (slot filling + explicit status machine) | LLM agent with tool calling; Rasa | The brief stresses "without inventing data or claiming an action it did not perform". A deterministic policy makes those guarantees testable (61 tests). Trade-off: less flexible phrasing than a free LLM agent. |
| NLU | **Hybrid: rules + optional local LLM** | LLM only; rules only; fine-tuned classifier | Rules are exact for IDs, phones and dates, and cost nothing. The LLM is better at paraphrase ("dismissive staff"). Merging gives the best of both, and the rules are the fallback. |
| LLM serving | **Ollama** with `qwen3:4b` (default), temperature 0, seed 42, `format` = JSON schema | Paid APIs (cost, data leaves the machine); llama.cpp directly | Free, offline, one command to install, constrained JSON decoding. Small models are unreliable at open-ended tool calling, so we use them only for extraction. |
| Alternative LLM | Hugging Face `transformers` pipeline, `Qwen/Qwen2.5-1.5B-Instruct` | — | For machines (e.g. a lab GPU server) where Ollama is not installed. |
| Grounding | Model IDs kept only if present verbatim in the user text; enums checked against the catalogue; dates re-parsed in Python | Trusting model output | Prevents hallucinated visit or patient IDs (tested in `test_hallucinated_ids_are_dropped`). |
| Date handling | Own deterministic parser with fixed `PCA_TODAY` | `dateparser` library; LLM | Reproducible, explainable, handles Indian DD/MM and "not Tuesday" negation. |
| Response generation | Templates filled with verified values | LLM-generated replies | No unverifiable claims; consistent wording for tests. Trade-off: less varied language. |
| Mock back end | In-process services over JSON files, with a `ServiceHealth` outage switch | SQLite; a separate REST service | Simple to run and inspect; outage simulation makes failure handling demonstrable. The write is idempotent per session and verified by read-back. |
| Interface | Streamlit (chat + live state panel) and CLI | Gradio; Flask | Streamlit shows state, NLU and actions side by side for the video; the CLI works on any terminal. |
| Testing | pytest + scenario runner + NLU evaluation script | Manual testing only | Verifiable expected vs actual results, reproducible transcripts. |

**How the LLM backend works.** `LLMExtractor.extract` first runs the rule extractor. Safety-critical
or exact intents (emergency, confirm, ticket lookup, restart) are decided by rules alone. Otherwise
it sends a system prompt to `POST /api/chat` on the local Ollama server. The prompt lists the
allowed intents, departments and categories, says which slot the assistant just asked for, and
includes two examples. The request sets `format` to a JSON schema, which makes Ollama constrain
decoding to valid JSON with those enum values. The reply is merged: model category and intent are
preferred, rule values are kept for IDs, phones and dates, and anything unverifiable is dropped and
noted. Any exception (server down, timeout, bad JSON) falls back to the rule result, so the
conversation never breaks.

# 6. Implementation summary

| Area | Key code | Notes |
|---|---|---|
| Multi-slot extraction | `RuleExtractor.extract` | Regexes for `P####`, `V#####`, Indian mobile numbers and `CMP-YYYY-NNNN`; department aliases with "not X" negation; keyword scoring for 7 categories with secondary categories; ID phrases stripped from the stored description |
| Emergency vs past symptoms | `EMERGENCY_STRONG`, `EMERGENCY_SYMPTOM` + `PRESENT_TENSE` | "I can't breathe" escalates; "I came for chest pain last week and waited" does not |
| Validation | `apply_updates` | Unknown patient; invalid, future or > 90-day dates; visit of another patient; choice out of range |
| Visit resolution | `resolve_visit` | 1 match → set; >1 → numbered candidates; 0 → explain what was searched and list recent visits |
| Corrections | `apply_updates`, `_log_correction`, `_ask_what_to_change` | Date or department change clears the resolved visit; "no" at confirmation → "what would you like to change?" |
| Confirmation gate and write | `_submit` | Re-checks missing slots, creates the ticket (1 auto-retry, idempotency key = session ID), verifies by read-back, and reports "NOT filed" on outage |
| Ticket review | `_check_ticket` | Lookup by number; refuses to show another patient's ticket |
| Audit | `_finish` | Per-turn JSONL log with NLU output and actions |

**Screenshots.** **[FILL IN: insert screenshots from BITS Prayogshala: (1) `pip install` / startup,
(2) Streamlit UI with the state panel during UC3, (3) `python -m pytest` showing 61 passed,
(4) `python scripts/run_scenarios.py` showing 5 PASS, (5) the Ollama run, if used.]**

# 7. Evaluation metrics

| Metric | Why it matters for this application | How it is measured |
|---|---|---|
| Task success rate | The user's goal is a correctly filed ticket for the right visit | `scripts/run_scenarios.py` checks the final state for each use case |
| Unconfirmed writes | Filing without consent is the worst failure | Tests T06, T17 assert an empty ticket store before "yes" |
| Hallucinated IDs | An invented visit ID would file a complaint against the wrong doctor | `evaluate_nlu.py` + `test_hallucinated_ids_are_dropped` |
| Intent accuracy and slot accuracy | NLU quality drives the number of turns and errors | `scripts/evaluate_nlu.py` on `data/nlu_eval.jsonl` (28 labelled utterances) |
| Correction success | Explicitly required by the brief | UC3, UC4, T14, T20 |
| Turns to completion | Efficiency for the patient | Counted in the transcripts (UC1: 3, UC3: 4, UC5: 5, UC2: 7, UC4: 7 user turns) |
| Latency p50 / p95 | Usability on a laptop CPU | `evaluate_nlu.py --repeats 3` |

**Results (rules backend, Python 3.13, `PCA_TODAY=2026-12-09`, 3 repeats):**

| Metric | Value |
|---|---|
| Intent accuracy | 27/28 = 96% |
| Department / date / patient ID / visit ID / contact / correction accuracy | 100% each |
| Category accuracy | 11/12 = 92% |
| Hallucinated IDs | 0 |
| Latency p50 / p95 | 0.3 ms / 0.5 ms |

The two rule errors are paraphrases that the keyword lists do not cover ("go ahead and submit it"
read as provide_info; "the staff were so dismissive…" left unclassified). This motivates the LLM backend.

**LLM backend results.** **[FILL IN by running `LLM_BACKEND=ollama python scripts/evaluate_nlu.py
--repeats 3` and `LLM_BACKEND=ollama python scripts/run_scenarios.py`; copy the tables from
`transcripts/ollama/`. Record the Ollama version (`ollama --version`), the model tag and digest
(`ollama list`), CPU/GPU and RAM.]**

**Reproducibility record.** Python 3.13 (3.11+ supported); `requests`, `streamlit`, `pytest` (see
`requirements.txt`); `PCA_TODAY=2026-12-09`; tickets isolated per scenario run; Ollama options
`temperature=0, seed=42`; model `qwen3:4b` (Q4_K_M default quantisation in Ollama); batch size 1
(one message per request); workload = 28 NLU utterances × 3 repeats and 5 scripted use cases.

# 8. Conversation transcripts

The transcripts below were produced by `python scripts/run_scenarios.py` (rules backend). The service
actions taken in each turn are in the `.md` files in `transcripts/rules/`.

**[The five transcripts are inserted here from transcripts/rules/UC1–UC5.md. See the appendix.]**

# 9. Test cases and results

All 61 automated tests pass (`python -m pytest -v`; output saved in `transcripts/rules/pytest_output.txt`).
The main functional tests are listed below. T07–T12 and T21 are negative or edge cases.

| ID | Test (file::function) | Input | Expected | Actual | Result |
|---|---|---|---|---|---|
| T01 | UC1 `test_use_cases.py` | One-message complaint | Ticket V20005, billing, ≤3 turns | V20005, billing, 3 turns | Pass |
| T02 | UC2 | Vague start, phone ID, 2 visits on Tue | Asks which visit; ticket V20002, hygiene | As expected | Pass |
| T03 | UC3 | "actually it was Thursday, not Tuesday" | Visit re-resolved to V20011, correction logged | V20011, "visit date: Tue 8 Dec 2026 → Thu 3 Dec 2026" | Pass |
| T04 | UC4 | Unknown ID, no-match date, outage | Errors explained; 1 ticket after retry | 1 ticket, V20008 | Pass |
| T05 | UC5 | Medical advice, then complaint, then status | Refusal; ticket; status card | "status: OPEN" shown | Pass |
| T06 | `test_T06_no_write_before_confirmation` | Full details + contact | Status confirming, 0 tickets until "yes" | 0 then 1 (CMP-2026-0001) | Pass |
| T07 | `test_T07_unknown_patient_id_negative` | "my id is P9999" | "couldn't find patient ID P9999", no patient set | As expected | Pass |
| T08 | `test_T08_future_date_rejected_negative` | "20 Dec 2026" | "in the future", date not stored | As expected | Pass |
| T09 | `test_T09_invalid_calendar_date_negative` | "31/02/2026" | "isn't a valid date" | As expected | Pass |
| T10 | `test_T10_visit_of_another_patient_rejected_negative` | P1001 + V20004 (belongs to P1002) | Rejected, visit not set | As expected | Pass |
| T11 | `test_T11_outage_reported_honestly_negative` | "yes" during outage | "NOT been filed", 0 tickets; retry gives 1 | As expected | Pass |
| T12 | `test_T12_lookup_outage_keeps_answers` | Visit lookup during outage | Apology; department kept; later resolves V20001 | As expected | Pass |
| T13 | `test_T13_submit_is_idempotent` | Repeat create with the same session | Same ticket ID, 1 ticket | As expected | Pass |
| T14 | `test_T14_department_correction_rechecks_visit` | "I meant the lab, not cardiology" | V20001 → V20002, correction logged | As expected | Pass |
| T15 | `test_T15_ambiguous_visit_asks_which_one` | "it was on Tuesday", "the second one" | 2 candidates listed; V20002 | As expected | Pass |
| T16 | `test_T16_emergency_escalates_and_keeps_draft` | "I am having chest pain right now" | 112 message, draft kept | As expected | Pass |
| T17 | `test_T17_cancel_writes_nothing` | "cancel" at confirmation | Cancelled, 0 tickets | As expected | Pass |
| T18 | `test_T18_out_of_scope_then_continue` | "can you diagnose my headache?" | Refusal + continues task | As expected | Pass |
| T19 | `test_T19_category_menu_when_unclassified` | Vague description, then "2" | Menu shown; staff_behaviour | As expected | Pass |
| T20 | `test_T20_change_flow_after_deny` | "no" → "the contact method" → "phone" | Asks what to change; contact updated | As expected | Pass |
| T21 | `test_T21_unknown_ticket_lookup_negative` | "status of CMP-2026-0999" | "couldn't find a ticket" | As expected | Pass |
| T22 | `test_T22_state_round_trip` | Save and load state | Same visit and category after reload | As expected | Pass |

Other automated tests: 15 date-parser tests (`test_dates.py`), 18 NLU rule tests (`test_nlu_rules.py`,
including emergency vs past-symptom and out-of-scope vs complaint-about-care), and 6 LLM-extractor
tests with a fake model (`test_llm_extractor.py`: hallucinated IDs dropped, invalid enums ignored,
fallback on errors, model cannot override emergency).

**Defects found and fixed during development and testing:**

1. "actually it was Thursday, **not Tuesday**" picked Tuesday (the last date mentioned). Fixed: negated dates are ignored.
2. "I meant the lab, **not cardiology**" picked cardiology. Fixed: negated departments are ignored.
3. "I want to complain about my visit" was stored as the complaint description. Fixed: generic openers are detected.
4. The stored description contained "I'm P1002." Fixed: ID phrases are stripped (`clean_description`).
5. A failed lookup re-ran the visit search on every later turn and repeated the error. Fixed: the search runs only when visit inputs change.
6. A correction message such as "it's more about the doctor's behaviour" replaced the full description. Fixed: short corrections change the category only.

# 10. Limitations

* **Rule NLU coverage:** keyword lists miss paraphrases (2 of 28 errors in evaluation). The LLM backend
  addresses this but is slower (seconds per turn on CPU).
* **LLM backend not benchmarked in the development sandbox:** it was exercised with a mock model in
  tests. Real accuracy and latency must be measured on the target machine (Section 7).
* **Dates:** weekday names map to the last 7 days; dates without a year map to the most recent past
  date; times of day are ignored.
* **Identity:** a patient ID or phone number is enough to file. There is no OTP or authentication
  (planned for Phase II).
* **Storage:** JSON files with an in-process lock. This is not safe for several server processes.
  The Streamlit session is lost on browser refresh (the state file stays on disk).
* **Language:** English only, with simple Indian date formats. No Hindi or code-mixed input.
* **Single primary category:** secondary issues are recorded but routed only to the primary team.
* **Filed tickets cannot be edited or withdrawn** through the assistant.

# 11. Individual contribution matrix

| Member | Registration No. | Technical contribution (module) | Files / functions | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|---|
| Naveen Soni | [FILL IN] | M1: NLU (rules, dates, local LLM, grounding) | `src/pca/nlu/*.py`; `RuleExtractor.extract`, `parse_date`, `LLMExtractor._merge`, `OllamaClient` | [mm:ss–mm:ss] | Runs `evaluate_nlu.py`; shows multi-slot extraction in `--debug` | [commit links] |
| Naveen Soni | [FILL IN] | M2: Dialogue manager and state | `src/pca/dialogue/manager.py`, `state.py`; `apply_updates`, `resolve_visit`, `_next_question` | [mm:ss–mm:ss] | Runs UC3 (correction) in Streamlit with the state panel | [commit links] |
| Naveen Soni | [FILL IN] | M3: Mock services and error handling | `src/pca/services/*.py`; `TicketService.create`, `ServiceHealth`; `_submit` | [mm:ss–mm:ss] | Runs UC4 with the outage switch | [commit links] |
| Naveen Soni | [FILL IN] | M4: Interface, responses, tests, evaluation | `app_streamlit.py`, `src/pca/cli.py`, `responses.py`, `tests/`, `scripts/` | [mm:ss–mm:ss] | Runs `pytest` (61 passed) and `run_scenarios.py` | [commit links] |

**Technical challenge and resolution (one per module):**

* **M1:** Telling a current emergency apart from a complaint that mentions past symptoms. Resolved by
  splitting keywords into "always escalate" and "escalate only with present-tense cues" (tests in `test_nlu_rules.py`).
* **M2:** Applying a corrected date without leaving a stale visit ID. Resolved by modelling slot
  dependencies (`clear_visit`) and re-running the lookup only when visit inputs change.
* **M3:** Avoiding duplicate tickets when the user retries after an outage. Resolved with an
  idempotency key (the session ID) and read-back verification.
* **M4:** Making demos and tests reproducible with relative dates. Resolved with a fixed `PCA_TODAY`
  and isolated ticket stores for each scenario run.

# 12. Proposed Phase II extensions

1. Run an LLM-backend evaluation across several local models (qwen3:4b, llama3.2:3b, gemma) and
   compare accuracy, latency and size.
2. Use retrieval (RAG) over a sample complaint-handling policy, so answers about response times and
   escalation cite the policy section.
3. Add security: OTP verification of the phone number, PII redaction in logs, prompt-injection
   tests, and rate limiting.
4. Add AgentOps: structured traces, dashboards of task success and fallbacks, and alerting on outage rates.
5. Add ticket updates and withdrawal, multi-issue tickets, and a staff-side triage view.
6. Add multilingual input (Hindi / Hinglish) and voice.

# 13. AI assistance disclosure

An AI assistant (Anthropic Claude) was used to help draft parts of the code, tests, diagrams and this
report. The author reviewed every file, ran all tests and scenarios on BITS Prayogshala, fixed and
adapted the code, and can explain and reproduce each module. The results reported here come from
real runs of the submitted code. **[FILL IN: describe in your own words which parts you changed or
wrote yourself.]**

# 14. References

1. Jurafsky, D. & Martin, J. H. *Speech and Language Processing* (3rd ed. draft), Ch. 15 "Chatbots & Dialogue Systems" (frame-based dialogue and slot filling).
2. Ollama documentation: Structured outputs (`format` with JSON schema) and the `/api/chat` endpoint. https://github.com/ollama/ollama/blob/main/docs/api.md
3. Qwen Team. Qwen3 model family (model card). https://ollama.com/library/qwen3
4. Hugging Face `transformers` text-generation pipeline documentation. https://huggingface.co/docs/transformers
5. Streamlit chat elements documentation. https://docs.streamlit.io/develop/api-reference/chat
6. pytest documentation. https://docs.pytest.org
7. Course material: Conversational AI (S1-26_AIMLCZG521), BITS Pilani WILP.

# Appendix A: Conversation transcripts
