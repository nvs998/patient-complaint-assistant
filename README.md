# Patient Complaint Assistant (Group 149, Conversational AI, Assignment 1, Phase I)

A task-oriented conversational assistant that helps a hospital patient **file a complaint about a visit**.
It collects visit details and the complaint, classifies it, asks for anything missing or invalid,
handles corrections, looks the visit up in mock hospital records, and creates a **mock complaint
ticket** that the patient can review, but only after the patient confirms it.

* Free and local only: the NLU runs either on rules (no model) or on a **local LLM through Ollama**
  (default `qwen3:4b`) or Hugging Face `transformers`. No paid API and no API key are needed.
* All data is synthetic (`data/`). No real patient information is used.

## Quick start

```bash
git clone <this-repo-url> && cd patient-complaint-assistant
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                      # optional: choose the backend here

# 1) Chat in the terminal (rules backend, works offline with no model)
python chat.py --debug

# 2) Chat in the browser (sidebar shows live state, NLU output and service actions)
streamlit run app_streamlit.py

# 3) Run all tests (61)
python -m pytest

# 4) Run the 5 use cases end to end and write transcripts to transcripts/<backend>/
python scripts/run_scenarios.py

# 5) Measure NLU accuracy and latency
python scripts/evaluate_nlu.py --repeats 3
```

### Using the free local LLM (Ollama)

```bash
# install Ollama from https://ollama.com/download, then:
ollama pull qwen3:4b              # ~2.5 GB; or: llama3.2:3b / qwen2.5:1.5b on weaker machines
LLM_BACKEND=ollama python chat.py --debug     # or set LLM_BACKEND=ollama in .env
LLM_BACKEND=ollama python scripts/run_scenarios.py
LLM_BACKEND=ollama python scripts/evaluate_nlu.py --repeats 3
```

If Ollama is not running, the assistant logs `llm_fallback` and carries on with the rule-based NLU,
so the demo never breaks.

### CLI commands
`/state` shows the dialogue state · `/outage on|off` simulates a back-end failure · `/reset` starts a new complaint · `/quit` exits.

### Synthetic test data (today is fixed to Wed 9 Dec 2026 by `PCA_TODAY`)

| Patient | Phone | Visits |
|---|---|---|
| P1001 Asha Verma | 9876500001 | V20001 Cardiology, Tue 8 Dec · V20002 Laboratory, Tue 8 Dec · V20011 Cardiology, Thu 3 Dec · V20003 Orthopaedics, Wed 2 Dec |
| P1002 Rohan Mehta | 9876500002 | V20004 General Medicine, Mon 7 Dec · V20005 Pharmacy, Mon 7 Dec |
| P1003 Fatima Khan | 9876500003 | V20006 Paediatrics, Fri 4 Dec · V20007 Radiology, Wed 9 Dec |
| P1004 Arjun Nair | 9876500004 | V20008 Emergency, Mon 30 Nov · V20009 Cardiology, Thu 3 Dec |
| P1005 Meera Iyer | 9876500005 | V20010 General Medicine, Sat 5 Dec |

Try: `P1001. I waited 3 hours at cardiology last Tuesday`, then `phone`, then `actually it was Thursday`, then `yes`.

## Architecture

![architecture](docs/figures/architecture.png)

| Module | Files | Responsibility |
|---|---|---|
| M1 NLU | `src/pca/nlu/rules.py`, `dates.py`, `llm.py`, `schema.py` | Intent detection, slot extraction (several slots per message), complaint classification, emergency and out-of-scope detection, local LLM with a grounding check |
| M2 Dialogue manager | `src/pca/dialogue/manager.py`, `state.py` | Multi-turn state, validation, corrections that clear dependent slots, visit disambiguation, confirmation gate |
| M3 Mock services | `src/pca/services/mock_backend.py`, `catalog.py` | Patient and visit lookup, ticket creation (idempotent, persisted), simulated outage |
| M4 Interface and evaluation | `src/pca/cli.py`, `app_streamlit.py`, `src/pca/dialogue/responses.py`, `scripts/`, `tests/` | UI, response templates, transcripts, tests, NLU metrics |

Key design rule: **the LLM only reads; Python decides and acts.** The model turns text into JSON.
Python code owns the state, validation, service calls and the wording of replies, which is built from
verified values only. Model-proposed IDs are dropped unless they appear in the user's text.

## Repository layout

```
data/                 synthetic patients, visits, departments, categories, NLU eval set
src/pca/              application package (nlu/, dialogue/, services/, cli.py, scenarios.py)
app_streamlit.py      web chat UI
tests/                pytest suite (unit, functional, use-case, LLM-mock)
scripts/              run_scenarios.py, evaluate_nlu.py, make_diagrams.py
transcripts/          generated transcripts and evaluation results
docs/                 report, video script, figures
runtime/              tickets.json, sessions/, logs/ (created at run time, git-ignored)
```

## Phase I tag
The submitted snapshot is tagged `assignment-1`.

## AI assistance
Parts of this project were drafted with help from an AI assistant (Claude). All code was reviewed, run
and tested by the author, and the author can explain every module. See the report's "AI assistance" section.
