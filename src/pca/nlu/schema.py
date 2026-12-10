"""The structured result every extractor (rules, Ollama, Hugging Face) must return."""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass, field

INTENTS = (
    "provide_info",   # gives complaint details (default)
    "confirm",        # yes / submit
    "deny",           # no / not yet
    "cancel",         # abandon the complaint
    "restart",        # start a new complaint
    "check_ticket",   # look up an existing ticket
    "out_of_scope",   # medical advice, booking, unrelated chit-chat
    "emergency",      # urgent medical situation right now
    "greet",
    "help",
)

CONTACT_METHODS = ("phone", "email", "none")


@dataclass
class Extraction:
    intent: str = "provide_info"
    patient_id: str | None = None
    phone: str | None = None
    visit_id: str | None = None
    visit_date: dt.date | None = None
    date_text: str | None = None          # raw phrase, kept for messages / audit
    date_invalid: bool = False            # a date was mentioned but is not a real date (31/02)
    department: str | None = None         # key from data/departments.json
    category: str | None = None           # key from data/complaint_categories.json
    secondary_categories: list[str] = field(default_factory=list)  # other issues mentioned
    description: str | None = None
    append_description: bool = False      # "also, the toilet was dirty"
    generic_opener: bool = False          # "I want to complain about my visit" (no details yet)
    contact_method: str | None = None
    choice_index: int | None = None       # "the second one" when picking from a list
    ticket_id: str | None = None
    is_correction: bool = False           # "actually", "instead", "change ..."
    out_of_scope_reason: str | None = None
    raw_text: str = ""
    backend: str = "rules"
    notes: list[str] = field(default_factory=list)

    def slots(self) -> dict:
        """Only the slot values that were actually found (for logging and merging)."""
        keys = ("patient_id", "phone", "visit_id", "visit_date", "department", "category",
                "description", "contact_method", "choice_index", "ticket_id")
        return {k: getattr(self, k) for k in keys if getattr(self, k) is not None}

    def to_dict(self) -> dict:
        d = asdict(self)
        if self.visit_date:
            d["visit_date"] = self.visit_date.isoformat()
        return d
