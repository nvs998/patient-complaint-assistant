"""Dialogue state: everything the assistant knows about the complaint so far.

Slots and their dependencies:

    patient_id ──► visit (visit_id, date, department, doctor)  ──► summary/confirmation
    description ──► category
    contact_method

If the user corrects a slot, every slot that depends on it is cleared and re-checked
(e.g. changing the date clears a visit that was *resolved* from the old date).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

STATUSES = ("collecting", "confirming", "submitted", "cancelled")


@dataclass
class ComplaintState:
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: str = "collecting"
    expected: str | None = None           # what the assistant last asked for

    # patient (validated against PatientService)
    patient_id: str | None = None
    patient_name: str | None = None
    patient_phone: str | None = None
    patient_email: str | None = None

    # visit (validated against VisitService)
    visit_date: str | None = None         # ISO date the user stated (or from the record)
    department: str | None = None         # department key
    visit_id: str | None = None           # set only once matched to a real record
    visit_doctor: str | None = None
    visit_time: str | None = None
    visit_source: str | None = None       # "user_id" (user gave V-number) or "resolved" (from date/department)
    pending_visit_id: str | None = None   # visit ID given before we knew the patient
    candidates: list[dict] = field(default_factory=list)

    # complaint
    description: str | None = None
    category: str | None = None
    secondary_categories: list[str] = field(default_factory=list)
    contact_method: str | None = None

    # outcome
    ticket: dict | None = None

    # bookkeeping
    turn: int = 0
    corrections: list[str] = field(default_factory=list)
    failed_attempts: dict[str, int] = field(default_factory=dict)
    history: list[dict] = field(default_factory=list)

    # --- dependency handling -------------------------------------------------
    def clear_visit(self, keep_user_values: bool = True) -> None:
        """Forget the matched visit record (keep what the user said unless told otherwise)."""
        self.visit_id = None
        self.visit_doctor = None
        self.visit_time = None
        self.visit_source = None
        self.candidates = []
        if not keep_user_values:
            self.visit_date = None
            self.department = None

    def set_visit(self, visit: dict, source: str) -> None:
        self.visit_id = visit["visit_id"]
        self.visit_date = visit["date"]
        self.department = visit["department"]
        self.visit_doctor = visit.get("doctor")
        self.visit_time = visit.get("time")
        self.visit_source = source
        self.candidates = []
        self.pending_visit_id = None

    def missing_slots(self) -> list[str]:
        order = [
            ("patient", self.patient_id),
            ("visit", self.visit_id),
            ("description", self.description),
            ("category", self.category),
            ("contact_method", self.contact_method),
        ]
        return [name for name, value in order if not value]

    def bump_failure(self, slot: str) -> int:
        self.failed_attempts[slot] = self.failed_attempts.get(slot, 0) + 1
        return self.failed_attempts[slot]

    # --- persistence -----------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ComplaintState":
        return cls(**data)

    def save(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.session_id}.json"
        path.write_text(json.dumps(self.to_dict(), indent=2, default=str), encoding="utf-8")
        return path

    @classmethod
    def load(cls, directory: Path, session_id: str) -> "ComplaintState":
        return cls.from_dict(json.loads((directory / f"{session_id}.json").read_text(encoding="utf-8")))
