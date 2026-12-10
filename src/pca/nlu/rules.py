"""Rule-based NLU: regular expressions + keyword lexicons.

This is (a) the zero-cost fallback when no LLM is available and (b) the deterministic
layer that the LLM extractor is merged with: IDs, phone numbers and dates always come
from these rules because exact strings must never be guessed by a model.
"""

from __future__ import annotations

import datetime as dt
import re

from pca.nlu.dates import parse_date
from pca.nlu.schema import Extraction
from pca.services.catalog import Catalog

PATIENT_ID_RE = re.compile(r"\bP[- ]?(\d{4})\b", re.I)
VISIT_ID_RE = re.compile(r"\bV[- ]?(\d{5})\b", re.I)
TICKET_ID_RE = re.compile(r"\bCMP-?(\d{4})-?(\d{4})\b", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[- ]?)?([6-9]\d{9})(?!\d)")

_CONFIRM_PHRASE = (r"(?:yes|yeah|yep|yup|y|sure|ok|okay|confirm(?:ed)?|correct|right|that'?s (?:right|correct)|"
                   r"go ahead|submit(?: it)?|file it|please do|looks good|all good|perfect|"
                   r"please|thanks|thank you)")
# One or more confirm phrases chained with "and" / commas ("go ahead and submit it",
# "yes, please file it"). Anything else in the message ("yes but the date is wrong") is not a confirm.
CONFIRM_RE = re.compile(
    rf"^(?!(?:please|thanks|thank you)[\s.!]*$){_CONFIRM_PHRASE}(?:\s*[,&]?\s*(?:and\s+)?{_CONFIRM_PHRASE})*\b[\s.!]*$", re.I)
DENY_RE = re.compile(r"^(no|nope|nah|n|not yet|wait|hold on|don'?t submit|that'?s wrong|incorrect)\b", re.I)
CANCEL_RE = re.compile(r"\b(cancel|forget it|never ?mind|quit|exit|stop|abort|don'?t want to complain)\b", re.I)
RESTART_RE = re.compile(r"\b(start over|start again|new complaint|another complaint|restart|reset)\b", re.I)
GREET_RE = re.compile(r"^(hi|hello|hey|good (morning|afternoon|evening)|namaste)\b[\s!.]*$", re.I)
HELP_RE = re.compile(r"^(help|what can you do|how does this work)\??$", re.I)
CHECK_TICKET_RE = re.compile(r"\b(status|check|show|track|where is)\b.*\b(ticket|complaint)\b", re.I)
CORRECTION_RE = re.compile(
    r"\b(actually|instead|sorry|my mistake|i meant|not .{1,25}, |change (it|the|my)|correction|rather|wrong (date|department))\b",
    re.I)
APPEND_RE = re.compile(r"^(also|and also|one more thing|additionally|plus)\b", re.I)

# Emergency: always escalate on these...
EMERGENCY_STRONG = re.compile(
    r"\b(can'?t breathe|cannot breathe|unable to breathe|unconscious|heart attack|stroke|"
    r"suicid\w*|kill myself|bleeding heavily|heavy bleeding|severe bleeding|collapsed|seizure|overdose)\b", re.I)
# ...but symptoms only when they are happening now (a complaint may mention past chest pain).
EMERGENCY_SYMPTOM = re.compile(r"\b(chest pain|severe pain|can'?t move|fainting|fainted)\b", re.I)
PRESENT_TENSE = re.compile(r"\b(now|right now|currently|at the moment|i am having|i'm having|i have|is having|still)\b", re.I)

OUT_OF_SCOPE = [
    (re.compile(r"\b((can|could|will) you diagnose|diagnose me|what (medicine|medication|tablet)s? should|should i take|"
                r"is (it|this) serious|what is wrong with me|do i have (a |an )?\w+\?|what is the treatment|cure for|"
                r"dosage|side effects? of)", re.I), "medical_advice"),
    (re.compile(r"\b(book|schedule|make)\b.{0,15}\b(appointment|slot|test)\b", re.I), "booking"),
    (re.compile(r"\b(weather|joke|cricket|movie|song|recipe|stock price|news)\b", re.I), "unrelated"),
]

CONTACT_PATTERNS = [
    (re.compile(r"\b(no (need|contact)|don'?t (contact|call|email)|do not contact|no follow.?up|none|not needed)\b", re.I), "none"),
    (re.compile(r"\b(e-?mail|mail me)\b", re.I), "email"),
    (re.compile(r"\b(phone|call me|call|mobile|sms|text me|whatsapp)\b", re.I), "phone"),
]

ORDINALS = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "last": -1}

# Strip "I'm P1001" / "my patient ID is P1001" / phone numbers out of the stored complaint text.
ID_PHRASE_RE = re.compile(
    r"\b(?:i'?m|i am|this is|it'?s|(?:and\s+)?my\s+(?:registered\s+)?(?:patient\s+)?(?:id|number|phone(?:\s+number)?|mobile)"
    r"(?:\s+is)?|patient\s+id|id)?\s*:?\s*(?:P[- ]?\d{4}|(?:\+?91[- ]?)?[6-9]\d{9})(?:\s+(?:here|speaking))?\s*[.,;:!]?",
    re.I)
FILLER_RE = re.compile(r"^\s*(?:hi|hello|hey|ok(?:ay)?|so|well)\b[.,!]?\s*", re.I)


def clean_description(text: str) -> str:
    t = ID_PHRASE_RE.sub(" ", text)
    t = FILLER_RE.sub("", t)
    t = re.sub(r"\s+", " ", t).strip(" ,.;:")
    return t[:1].upper() + t[1:] if t else ""


# "I want to complain about my visit" says nothing about what happened.
GENERIC_COMPLAINT_RE = re.compile(
    r"^(hi|hello)?[,! ]*(i\s*('d| would)? ?(want|like|need|wish)( to)?|can i|i'?m here to|let me)\s+"
    r"(make |file |raise |lodge |register |submit )?(a )?complain\w*(\s+(about|regarding)\s+(my|a|the)\s+(recent\s+)?(visit|experience|hospital))?[.!]?$",
    re.I)

COMPLAINT_HINT = re.compile(
    r"\b(complain\w*|unhappy|upset|bad|terrible|poor|issue|problem|horrible|awful|not happy|disappointed)\b", re.I)


class RuleExtractor:
    name = "rules"

    def __init__(self, catalog: Catalog, today_fn=dt.date.today):
        self.catalog = catalog
        self.today_fn = today_fn

    # --- individual detectors -------------------------------------------------
    def detect_department(self, text: str) -> str | None:
        t = text.lower()
        best, best_pos = None, -1
        for key, dept in self.catalog.departments.items():
            for alias in dept["aliases"]:
                for m in re.finditer(rf"(?<![\w-]){re.escape(alias)}(?![\w-])", t):
                    if re.search(r"\bnot\s+(?:the\s+|in\s+|at\s+)?$", t[: m.start()]):
                        continue  # "the lab, not cardiology"
                    if m.start() > best_pos:  # last mention wins ("not ortho, cardiology")
                        best, best_pos = key, m.start()
        return best

    def classify(self, text: str) -> tuple[str | None, dict[str, int]]:
        t = text.lower()
        scores: dict[str, int] = {}
        for key, cat in self.catalog.categories.items():
            score = 0
            for kw in cat["keywords"]:
                pattern = rf"\b{re.escape(kw)}" if kw.endswith(("diagnos",)) else rf"\b{re.escape(kw)}\b"
                score += len(re.findall(pattern, t))
            if score:
                scores[key] = score
        if not scores:
            return None, {}
        # highest score wins; ties go to catalogue order (stable)
        best = max(scores, key=lambda k: scores[k])
        return best, scores

    def detect_category_by_name(self, text: str) -> str | None:
        """User picking a category from the list by name, e.g. 'billing' or 'staff behaviour'."""
        t = text.lower()
        for key, cat in self.catalog.categories.items():
            label_words = cat["label"].lower().replace("/", " ").split()
            if key.replace("_", " ") in t or any(w in t.split() for w in label_words if len(w) > 4):
                return key
        return None

    def detect_choice(self, text: str) -> int | None:
        t = text.lower().strip()
        m = re.fullmatch(r"(?:option\s*|number\s*|#)?(\d)\.?", t)
        if m:
            return int(m.group(1))
        for word, idx in ORDINALS.items():
            if re.search(rf"\b{word}\b", t) and ("one" in t or "option" in t or len(t.split()) <= 3):
                return idx
        return None

    # --- main entry -------------------------------------------------------------
    def extract(self, text: str, expected: str | None = None) -> Extraction:
        today = self.today_fn()
        ex = Extraction(backend=self.name, raw_text=text)
        stripped = text.strip()

        # 1. intents that short-circuit
        if EMERGENCY_STRONG.search(stripped) or (
            EMERGENCY_SYMPTOM.search(stripped) and PRESENT_TENSE.search(stripped)
        ):
            ex.intent = "emergency"
            return ex
        if GREET_RE.match(stripped):
            ex.intent = "greet"
            return ex
        if HELP_RE.match(stripped):
            ex.intent = "help"
            return ex

        tm = TICKET_ID_RE.search(stripped)
        if tm:
            ex.ticket_id = f"CMP-{tm.group(1)}-{tm.group(2)}"
            ex.intent = "check_ticket"
            return ex
        if CHECK_TICKET_RE.search(stripped) and not COMPLAINT_HINT.search(stripped):
            ex.intent = "check_ticket"
            return ex
        if RESTART_RE.search(stripped):
            ex.intent = "restart"
            return ex
        if CANCEL_RE.search(stripped) and len(stripped.split()) <= 8:
            ex.intent = "cancel"
            return ex
        for pattern, reason in OUT_OF_SCOPE:
            if pattern.search(stripped):
                ex.intent = "out_of_scope"
                ex.out_of_scope_reason = reason
                return ex
        if CONFIRM_RE.match(stripped):
            ex.intent = "confirm"
            return ex

        # 2. slots (may be several in one message)
        pm = PATIENT_ID_RE.search(stripped)
        if pm:
            ex.patient_id = f"P{pm.group(1)}"
        vm = VISIT_ID_RE.search(stripped)
        if vm:
            ex.visit_id = f"V{vm.group(1)}"
        ph = PHONE_RE.search(stripped)
        if ph:
            ex.phone = ph.group(1)

        # Dates: ignore digits that belong to IDs/phones.
        masked = PATIENT_ID_RE.sub(" ", VISIT_ID_RE.sub(" ", PHONE_RE.sub(" ", stripped)))
        dm = parse_date(masked, today)
        if dm:
            ex.date_text = dm.text
            if dm.value is None:
                ex.date_invalid = True
            else:
                ex.visit_date = dm.value

        ex.department = self.detect_department(masked)

        category, scores = self.classify(masked)
        ex.category = category
        ex.secondary_categories = [k for k in sorted(scores, key=lambda k: -scores[k]) if k != category]
        if scores:
            ex.notes.append(f"category_scores={scores}")

        for pattern, method in CONTACT_PATTERNS:
            if expected in ("contact_method", "change") or re.search(r"\bcontact\b", stripped, re.I) or re.search(r"\b(contact|reach|call|email|e-mail|phone)\b.{0,12}\bme\b|\bby (phone|email|e-mail)\b|^(phone|email|e-mail|call|none)\b", stripped, re.I):
                if pattern.search(stripped):
                    ex.contact_method = method
                    break

        if expected == "visit_choice":
            ex.choice_index = self.detect_choice(stripped)
        if expected == "category" and not ex.category:
            ex.category = self.detect_category_by_name(stripped)
            ch = self.detect_choice(stripped)
            if ch and not ex.category:
                ex.choice_index = ch

        ex.is_correction = bool(CORRECTION_RE.search(stripped))
        ex.append_description = bool(APPEND_RE.match(stripped))

        # 3. description: the free-text complaint itself
        words = len(stripped.split())
        looks_like_complaint = bool(category or COMPLAINT_HINT.search(stripped))
        clean = clean_description(stripped) or stripped
        generic = bool(GENERIC_COMPLAINT_RE.match(clean))
        if generic:
            looks_like_complaint = False
            ex.generic_opener = True
            ex.notes.append("generic complaint opener (no details)")
        only_slot_info = bool(ex.patient_id or ex.visit_id or ex.phone or ex.visit_date or ex.department)
        if generic:
            pass
        elif expected == "description" and len(clean.split()) >= 3 and (looks_like_complaint or not only_slot_info):
            ex.description = clean
        elif looks_like_complaint and words >= 5 and not (ex.is_correction and (not category or words < 10)):
            ex.description = clean

        # 4. a bare "no" / "no, ..." with no new info is a denial
        if DENY_RE.match(stripped) and not ex.slots():
            ex.intent = "deny"
        return ex
