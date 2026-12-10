"""Run the five use cases end to end and write transcripts.

    python scripts/run_scenarios.py                 # rules backend (default)
    LLM_BACKEND=ollama python scripts/run_scenarios.py

Writes transcripts/<backend>/UC*.md and transcripts/<backend>/summary.md with pass/fail
against each use case's success condition. "Today" is fixed to 2026-12-09 unless
PCA_TODAY is set, so relative dates such as "last Tuesday" are reproducible.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("PCA_TODAY", "2026-12-09")

from pca.config import get_settings  # noqa: E402
from pca.dialogue.manager import DialogueManager  # noqa: E402
from pca.scenarios import USE_CASES  # noqa: E402


def run_case(case: dict, settings) -> tuple[DialogueManager, list[dict], float]:
    settings.tickets_file = Path(tempfile.mkdtemp()) / "tickets.json"  # isolated ticket store per case
    dm = DialogueManager(settings, persist=False)
    log = [{"role": "assistant", "text": dm.greet(), "actions": []}]
    t0 = time.perf_counter()
    for text in case["turns"]:
        if text == "<OUTAGE ON>":
            dm.backend.health.outage = True
            log.append({"role": "system", "text": "Simulated outage switched ON"})
            continue
        if text == "<OUTAGE OFF>":
            dm.backend.health.outage = False
            log.append({"role": "system", "text": "Simulated outage switched OFF"})
            continue
        turn = dm.handle(text)
        log.append({"role": "user", "text": text})
        log.append({"role": "assistant", "text": turn.reply, "actions": turn.actions})
    return dm, log, time.perf_counter() - t0


def check(case: dict, dm: DialogueManager, log: list[dict]) -> list[str]:
    """Return a list of failed success conditions (empty list = pass)."""
    s, exp, fails = dm.state, case["success"], []
    for key in ("status", "visit_id", "category", "contact_method"):
        if key in exp and getattr(s, key) != exp[key]:
            fails.append(f"{key}: expected {exp[key]!r}, got {getattr(s, key)!r}")
    if exp.get("correction_logged") and not s.corrections:
        fails.append("no correction recorded")
    if "tickets_in_store" in exp:
        import json
        store = json.loads(dm.backend.tickets.path.read_text()) if dm.backend.tickets.path.exists() else {}
        if len(store) != exp["tickets_in_store"]:
            fails.append(f"tickets in store: expected {exp['tickets_in_store']}, got {len(store)}")
    if "last_reply_contains" in exp:
        last = [m for m in log if m["role"] == "assistant"][-1]["text"]
        if exp["last_reply_contains"] not in last:
            fails.append(f"last reply missing {exp['last_reply_contains']!r}")
    user_turns = sum(1 for m in log if m["role"] == "user")
    if "max_turns" in exp and user_turns > exp["max_turns"]:
        fails.append(f"took {user_turns} user turns (max {exp['max_turns']})")
    return fails


def to_markdown(case: dict, log: list[dict], fails: list[str], seconds: float, backend: str) -> str:
    out = [f"# {case['id']} – {case['title']}", "",
           f"*Goal:* {case['goal']}  ", f"*Prior context:* {case['prior_context']}  ",
           f"*NLU backend:* `{backend}` · *today:* {os.environ['PCA_TODAY']} · *run time:* {seconds:.2f}s  ",
           f"*Result:* {'PASS' if not fails else 'FAIL – ' + '; '.join(fails)}", "", "---", ""]
    for m in log:
        if m["role"] == "system":
            out.append(f"> ⚙️ *{m['text']}*\n")
            continue
        who = "**User:**" if m["role"] == "user" else "**Assistant:**"
        text = m["text"].replace("\n", "  \n")
        out.append(f"{who} {text}\n")
        if m.get("actions"):
            out.append("<sub>" + " · ".join(f"`{a}`" for a in m["actions"]) + "</sub>\n")
    return "\n".join(out)


def main() -> int:
    settings = get_settings()
    out_dir = ROOT / "transcripts" / settings.llm_backend
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, all_ok = [], True
    for case in USE_CASES:
        dm, log, secs = run_case(case, settings)
        fails = check(case, dm, log)
        all_ok &= not fails
        (out_dir / f"{case['id']}.md").write_text(to_markdown(case, log, fails, secs, settings.llm_backend), encoding="utf-8")
        status = "PASS" if not fails else "FAIL"
        rows.append(f"| {case['id']} | {case['title']} | {status} | {secs:.2f}s | {'; '.join(fails) or '–'} |")
        print(f"{case['id']}: {status} ({secs:.2f}s) {'; '.join(fails)}")
    summary = ["# Use-case run summary", "", f"Backend: `{settings.llm_backend}`", "",
               "| ID | Use case | Result | Time | Notes |", "|---|---|---|---|---|", *rows]
    (out_dir / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(f"Transcripts written to {out_dir}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
