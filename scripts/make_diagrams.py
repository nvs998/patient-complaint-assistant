"""Draw the architecture, pipeline and state diagrams used in the report (docs/figures/*.png).

    pip install matplotlib && python scripts/make_diagrams.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

COLORS = {
    "ui": "#DCEBFA", "nlu": "#FDEBD3", "dm": "#E3F4E1", "svc": "#EDE4F7", "data": "#F2F2F2", "llm": "#FFF6C7",
}


def box(ax, x, y, w, h, title, body="", color="#fff", fs=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=color, ec="#444", lw=1.2))
    ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="top", fontsize=fs, weight="bold")
    if body:
        ax.text(x + w / 2, y + h - 0.48, body, ha="center", va="top", fontsize=fs - 2, linespacing=1.35)


def arrow(ax, p, q, label="", style="-|>", color="#333", rad=0.0, fs=8, offset=(0, 0.08)):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=12, color=color, lw=1.2,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        ax.text((p[0] + q[0]) / 2 + offset[0], (p[1] + q[1]) / 2 + offset[1], label, ha="center",
                fontsize=fs, color="#222", bbox=dict(fc="white", ec="none", pad=0.5))


def architecture():
    fig, ax = plt.subplots(figsize=(13, 8.2))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 8.2)
    ax.axis("off")
    ax.text(6.5, 8.0, "Figure 1 – Patient Complaint Assistant: high-level architecture (Phase I)",
            ha="center", fontsize=13, weight="bold")

    box(ax, 0.3, 5.9, 3.0, 1.6, "Interface layer", "Streamlit chat UI (app_streamlit.py)\nCLI (python -m pca)\n"
        "Python API: DialogueManager.handle()", COLORS["ui"])
    box(ax, 4.2, 5.4, 4.4, 2.1, "NLU layer  (src/pca/nlu)", "rules.py – regex IDs/phones, keyword lexicons,\n"
        "intents, emergency & out-of-scope rules\ndates.py – deterministic date parser\n"
        "llm.py – LLMExtractor + grounding check\nschema.py – Extraction dataclass", COLORS["nlu"])
    box(ax, 9.4, 5.6, 3.3, 1.9, "Local LLM (free, optional)", "Ollama  qwen3:4b  (JSON schema output)\n"
        "or Hugging Face transformers\nQwen2.5-1.5B-Instruct\nLLM_BACKEND = rules | ollama | hf", COLORS["llm"])
    box(ax, 4.2, 2.3, 4.4, 2.5, "Dialogue manager  (src/pca/dialogue)", "manager.py – intent routing, validation,\n"
        "corrections + dependency clearing, visit\nresolution, confirmation gate, submit+verify\n"
        "state.py – ComplaintState (slots, status,\ncandidates, corrections) → JSON\n"
        "responses.py – templates (verified values only)", COLORS["dm"])
    box(ax, 9.4, 2.3, 3.3, 2.5, "Mock services  (src/pca/services)", "PatientService.get / find_by_phone\n"
        "VisitService.get / search   (lookup)\nTicketService.create / get   (write)\n"
        "ServiceHealth – simulated outage\nCatalog – departments, categories", COLORS["svc"])
    box(ax, 9.4, 0.25, 3.3, 1.5, "Synthetic data  (data/)", "patients.json · visits.json\ndepartments.json\n"
        "complaint_categories.json", COLORS["data"])
    box(ax, 4.2, 0.25, 4.4, 1.5, "Runtime store  (runtime/)", "tickets.json (written tickets)\n"
        "sessions/<id>.json (dialogue state)\nlogs/<id>.jsonl (per-turn NLU + actions)", COLORS["data"])
    box(ax, 0.3, 2.3, 3.0, 2.5, "Evaluation  (tests/, scripts/)", "pytest: 61 tests\nrun_scenarios.py → 5 use-case\n"
        "transcripts + pass/fail\nevaluate_nlu.py → intent/slot\naccuracy, latency", COLORS["data"])

    arrow(ax, (3.3, 6.3), (4.6, 4.8), "① user text", offset=(-0.35, 0.1))
    arrow(ax, (6.4, 4.8), (6.4, 5.4), "② extract(text, expected slot)", offset=(1.45, -0.05))
    arrow(ax, (8.6, 6.5), (9.4, 6.5), "③ JSON", offset=(0, 0.1))
    arrow(ax, (9.4, 6.0), (8.6, 6.0), "")
    arrow(ax, (8.6, 3.8), (9.4, 3.8), "④ lookup", offset=(0, 0.1))
    arrow(ax, (8.6, 3.0), (9.4, 3.0), "⑤ create ticket\n(after 'yes')", offset=(0, 0.12))
    arrow(ax, (11.05, 2.3), (11.05, 1.75), "read", offset=(0.35, -0.05))
    arrow(ax, (6.4, 2.3), (6.4, 1.75), "save state / log", offset=(0.9, 0.0))
    arrow(ax, (9.6, 2.3), (8.6, 1.5), "write tickets", offset=(0.0, 0.12))
    arrow(ax, (4.2, 3.6), (1.8, 5.9), "⑥ reply + state", offset=(-0.6, -0.1))
    fig.savefig(OUT / "architecture.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def pipeline():
    steps = [
        ("1. Pre-process", "strip, empty check,\nrecord turn"),
        ("2. NLU", "rules (+ LLM JSON)\n→ Extraction"),
        ("3. Route intent", "emergency · out-of-scope\ncancel · restart · ticket"),
        ("4. Apply updates", "validate each value;\ncorrections clear\ndependent slots"),
        ("5. Resolve visit", "VisitService.search\n0 → explain + list\n1 → match  >1 → ask"),
        ("6. Next step", "ask next missing slot\nor summary + confirm"),
        ("7. Act", "on 'yes': create ticket\n→ read-back verify\n(outage → honest error)"),
        ("8. Respond", "template + verified\nvalues; save state,\nlog JSONL"),
    ]
    fig, ax = plt.subplots(figsize=(15, 3.0))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 3.6)
    ax.axis("off")
    ax.text(8, 3.4, "Figure 2 – User-to-response pipeline for one turn (DialogueManager.handle)",
            ha="center", fontsize=12, weight="bold")
    palette = [COLORS["ui"], COLORS["nlu"], COLORS["dm"], COLORS["dm"], COLORS["svc"], COLORS["dm"], COLORS["svc"], COLORS["ui"]]
    for i, ((t, b), c) in enumerate(zip(steps, palette)):
        x = 0.2 + i * 1.97
        box(ax, x, 1.0, 1.7, 1.7, t, b, c, fs=9)
        if i < len(steps) - 1:
            arrow(ax, (x + 1.7, 1.85), (x + 1.97, 1.85))
    fig.savefig(OUT / "pipeline.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def states():
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 4.6)
    ax.axis("off")
    ax.text(5.5, 4.4, "Figure 3 – Dialogue status machine and slot dependencies", ha="center", fontsize=12, weight="bold")
    box(ax, 0.3, 2.0, 2.4, 1.3, "collecting", "ask for missing /\ninvalid slots", COLORS["dm"])
    box(ax, 4.2, 2.0, 2.4, 1.3, "confirming", "summary shown,\nwaiting for yes/no", COLORS["nlu"])
    box(ax, 8.2, 2.8, 2.4, 1.1, "submitted", "ticket stored + verified", COLORS["svc"])
    box(ax, 8.2, 1.0, 2.4, 1.1, "cancelled", "nothing written", COLORS["data"])
    arrow(ax, (2.7, 2.9), (4.2, 2.9), "all slots valid", offset=(0, 0.1))
    arrow(ax, (4.2, 2.3), (2.7, 2.3), "'no' / correction", offset=(0, -0.3))
    arrow(ax, (6.6, 3.0), (8.2, 3.3), "'yes' + write OK", offset=(0, 0.12))
    arrow(ax, (5.4, 2.0), (5.4, 1.4), "", rad=0)
    ax.text(5.4, 1.15, "'yes' + outage → stay in confirming,\nreport NOT filed, allow retry", ha="center", fontsize=8)
    arrow(ax, (6.6, 2.2), (8.2, 1.6), "'cancel'", offset=(0, 0.1))
    ax.text(0.3, 0.55, "Slot dependencies:  patient_id → visit (visit_id, date, department, doctor)   ·   "
            "description → category   ·   contact_method\nChanging a parent slot clears the matched visit and "
            "re-runs VisitService.search before the summary is shown again.", fontsize=9)
    fig.savefig(OUT / "states.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    architecture()
    pipeline()
    states()
    print(f"Diagrams written to {OUT}")
