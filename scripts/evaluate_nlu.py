"""Evaluate the NLU extractor on a labelled set (data/nlu_eval.jsonl).

    python scripts/evaluate_nlu.py                       # rules
    LLM_BACKEND=ollama python scripts/evaluate_nlu.py --repeats 3

Metrics (see report, section "Evaluation metrics"):
  * intent accuracy                         - does the bot take the right path?
  * per-slot accuracy over labelled slots   - patient_id, visit_id, department, category, visit_date, contact, correction
  * hallucinated values                     - slot values produced that are NOT in the label (should be 0 for IDs)
  * latency p50 / p95 per message           - usability on a laptop CPU
Writes results to transcripts/<backend>/nlu_eval.md
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("PCA_TODAY", "2026-12-09")

from pca.config import get_settings  # noqa: E402
from pca.nlu.llm import build_extractor  # noqa: E402
from pca.services.catalog import Catalog  # noqa: E402

SLOTS = ["patient_id", "visit_id", "department", "category", "visit_date", "contact_method", "is_correction"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=1, help="repeat the whole set N times (latency stability)")
    args = ap.parse_args()
    settings = get_settings()
    extractor = build_extractor(settings, Catalog(settings.data_dir))
    rows = [json.loads(line) for line in (ROOT / "data" / "nlu_eval.jsonl").read_text().splitlines() if line.strip()]

    intent_ok, latencies, errors = 0, [], []
    slot_tot = {s: 0 for s in SLOTS}
    slot_ok = {s: 0 for s in SLOTS}
    hallucinated_ids = 0
    for rep in range(args.repeats):
        for row in rows:
            t0 = time.perf_counter()
            ex = extractor.extract(row["text"])
            latencies.append(time.perf_counter() - t0)
            if rep:
                continue  # accuracy from the first pass; later passes only for timing
            got = ex.to_dict()
            if ex.intent == row["intent"]:
                intent_ok += 1
            else:
                errors.append(f"intent | {row['text']!r}: expected {row['intent']}, got {ex.intent}")
            for s in SLOTS:
                if s in row:
                    slot_tot[s] += 1
                    if got.get(s) == row[s]:
                        slot_ok[s] += 1
                    else:
                        errors.append(f"{s} | {row['text']!r}: expected {row[s]}, got {got.get(s)}")
            for s in ("patient_id", "visit_id"):
                if got.get(s) and got.get(s) != row.get(s):
                    hallucinated_ids += 1

    n = len(rows)
    lat_ms = sorted(x * 1000 for x in latencies)
    p95 = lat_ms[min(len(lat_ms) - 1, int(0.95 * len(lat_ms)))]
    model = settings.ollama_model if settings.llm_backend == "ollama" else (
        settings.hf_model if settings.llm_backend == "hf" else "-")
    lines = [f"# NLU evaluation – backend `{settings.llm_backend}` (model: {model})", "",
             f"Utterances: {n} · repeats: {args.repeats} · today fixed to {os.environ['PCA_TODAY']}", "",
             "| Metric | Value |", "|---|---|",
             f"| Intent accuracy | {intent_ok}/{n} = {intent_ok / n:.0%} |"]
    for s in SLOTS:
        if slot_tot[s]:
            lines.append(f"| {s} accuracy | {slot_ok[s]}/{slot_tot[s]} = {slot_ok[s] / slot_tot[s]:.0%} |")
    lines += [f"| Hallucinated IDs | {hallucinated_ids} |",
              f"| Latency p50 | {statistics.median(lat_ms):.1f} ms |",
              f"| Latency p95 | {p95:.1f} ms |", "", "## Errors", ""]
    lines += [f"- {e}" for e in errors] or ["- none"]
    out = ROOT / "transcripts" / settings.llm_backend / "nlu_eval.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
