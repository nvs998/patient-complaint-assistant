"""Dialogue manager: the policy that decides what the assistant does each turn.

Pipeline for one user message:

    text ─► NLU extractor (rules | Ollama | HF) ─► Extraction
         ─► intent routing (emergency / out-of-scope / cancel / ticket lookup ...)
         ─► apply_updates: validate each new value, apply corrections, clear dependants
         ─► resolve_visit: look the visit up in the mock records (lookup action)
         ─► next_step: ask for the next missing slot, or show summary + ask to confirm
         ─► on "yes": TicketService.create (write action) ─► read-back verification
         ─► reply built from templates with verified values only
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from dataclasses import dataclass, field

from pca.config import Settings, get_settings
from pca.dialogue import responses as R
from pca.dialogue.state import ComplaintState
from pca.nlu.llm import build_extractor
from pca.nlu.schema import Extraction
from pca.services.catalog import Catalog
from pca.services.mock_backend import Backend, NotFound, ServiceUnavailable

log = logging.getLogger(__name__)
MAX_FAILURES = 3


@dataclass
class Turn:
    user: str
    reply: str
    intent: str
    extraction: dict
    actions: list[str] = field(default_factory=list)
    state: dict = field(default_factory=dict)


class DialogueManager:
    def __init__(self, settings: Settings | None = None, extractor=None, backend: Backend | None = None,
                 state: ComplaintState | None = None, persist: bool = True):
        self.settings = settings or get_settings()
        self.catalog = Catalog(self.settings.data_dir)
        self.backend = backend or Backend(
            self.settings.data_dir, self.settings.tickets_file,
            clock=lambda: dt.datetime.combine(self.settings.today(), dt.datetime.now().time().replace(microsecond=0)),
        )
        self.extractor = extractor or build_extractor(self.settings, self.catalog)
        self.state = state or ComplaintState()
        self.persist = persist
        self.runtime_dir = self.settings.tickets_file.parent
        self._stated_date: str | None = None
        self._visit_inputs_changed = False

    # ------------------------------------------------------------------ public API
    def greet(self) -> str:
        reply = R.GREETING + " What happened during your visit?"
        self.state.expected = "description"
        self._record("assistant", reply)
        return reply

    def handle(self, text: str) -> Turn:
        s = self.state
        s.turn += 1
        self._record("user", text)
        actions: list[str] = []
        if not text or not text.strip():
            reply = "I didn't catch that. " + self._next_question(actions)
            return self._finish(text, reply, Extraction(intent="empty"), actions)

        ex = self.extractor.extract(text, s.expected)
        actions.append(f"nlu[{ex.backend}] intent={ex.intent} slots={_short(ex.slots())}")
        reply = self._route(ex, actions)
        return self._finish(text, reply, ex, actions)

    # ------------------------------------------------------------------ routing
    def _route(self, ex: Extraction, actions: list[str]) -> str:
        s = self.state
        if ex.intent == "emergency":
            actions.append("escalate: emergency message shown")
            tail = " Your complaint draft is saved; we can finish it later." if s.description or s.patient_id else ""
            return R.EMERGENCY + tail
        if ex.intent == "greet":
            return R.GREETING + " " + self._next_question(actions)
        if ex.intent == "help":
            return R.HELP + "\n" + self._next_question(actions)
        if ex.intent == "restart":
            self.state = ComplaintState()
            actions.append("state reset (new complaint)")
            return "Okay, let's start a new complaint. What happened during your visit?" + self._set_expected("description")
        if ex.intent == "check_ticket":
            return self._check_ticket(ex, actions)
        if ex.intent == "cancel":
            if s.status == "submitted":
                return (f"Ticket {s.ticket['ticket_id']} has already been filed, so I can't cancel it here. "
                        "The Patient Relations team can withdraw it if you contact them.")
            s.status = "cancelled"
            s.expected = None
            actions.append("complaint cancelled; nothing submitted")
            return "Okay, I've cancelled this complaint. Nothing was submitted. Say 'new complaint' if you want to start again."
        if ex.intent == "out_of_scope":
            actions.append(f"out_of_scope: {ex.out_of_scope_reason}")
            msg = R.OUT_OF_SCOPE.get(ex.out_of_scope_reason or "unrelated", R.OUT_OF_SCOPE["unrelated"])
            if s.status == "submitted":
                return msg
            return f"{msg} {R.SCOPE_REMINDER} " + self._next_question(actions)

        if s.status == "submitted":
            return (f"Your complaint is already filed as {s.ticket['ticket_id']}. "
                    "Say 'new complaint' to file another one, or ask for its status.")
        if s.status == "cancelled":
            self.state = s = ComplaintState()
            actions.append("new complaint started after cancellation")

        if s.status == "confirming":
            if ex.intent == "confirm":
                return self._submit(actions)
            if ex.intent == "deny" and not ex.slots():
                s.status = "collecting"
                return ("No problem, nothing has been submitted. What would you like to change? "
                        "(visit date, department, category, details or how we contact you)") + self._set_expected("change")

        if ex.intent == "confirm" and s.status == "collecting":
            return "Thanks. " + self._next_question(actions)
        if ex.intent == "deny" and not ex.slots():
            return "Okay. " + self._next_question(actions)

        if s.expected == "change" and not ex.slots():
            return self._ask_what_to_change(ex.raw_text, actions)

        if ex.intent == "provide_info" and ex.generic_opener and not ex.slots():
            return "Sure, I can help with that. " + self._next_question(actions)
        if ex.intent == "provide_info" and not ex.slots() and not ex.is_correction and not ex.date_invalid:
            return "Sorry, I didn't quite catch that. " + self._next_question(actions)

        notes = self.apply_updates(ex, actions)
        if self._visit_inputs_changed:
            notes += self.resolve_visit(actions)
        return _join(notes + [self._next_question(actions)])

    # ------------------------------------------------------------------ updates & validation
    def apply_updates(self, ex: Extraction, actions: list[str]) -> list[str]:
        s, notes = self.state, []
        was_confirming = s.status == "confirming"
        self._visit_inputs_changed = False

        # --- patient identity (lookup by ID or registered phone)
        if ex.patient_id or (ex.phone and not s.patient_id):
            try:
                rec = (self.backend.patients.get(ex.patient_id) if ex.patient_id
                       else self.backend.patients.find_by_phone(ex.phone))
                actions.append(f"lookup patient -> {rec['patient_id']}")
                if s.patient_id and s.patient_id != rec["patient_id"]:
                    self._log_correction("patient", s.patient_id, rec["patient_id"])
                    s.clear_visit()
                    notes.append("I've switched to the new patient record, so I'll re-check the visit.")
                self._visit_inputs_changed = self._visit_inputs_changed or s.patient_id != rec["patient_id"]
                s.patient_id, s.patient_name = rec["patient_id"], rec["name"]
                s.patient_phone, s.patient_email = rec["phone"], rec["email"]
                if not was_confirming:
                    notes.append(f"Thanks, {rec['name'].split()[0]}.")
            except NotFound as e:
                actions.append(f"lookup patient -> not found ({e})")
                n = s.bump_failure("patient")
                what = f"patient ID {ex.patient_id}" if ex.patient_id else f"phone number {R.mask_phone(ex.phone)}"
                if n >= MAX_FAILURES:
                    notes.append(f"I still can't find {what}. Please contact the front desk to check your registration; "
                                 "I can't file a complaint without a matching patient record.")
                else:
                    notes.append(f"I couldn't find {what} in our records. Please check it and try again.")
            except ServiceUnavailable as e:
                actions.append(f"lookup patient -> ERROR {e}")
                notes.append("Sorry, the patient registry isn't responding right now, so I couldn't verify that. Please try again in a moment.")

        # --- explicit visit ID
        if ex.visit_id:
            if s.visit_id and s.visit_id != ex.visit_id:
                self._log_correction("visit_id", s.visit_id, ex.visit_id)
            s.clear_visit()
            s.pending_visit_id = ex.visit_id
            self._visit_inputs_changed = True
            if ex.visit_date:
                s.visit_date = None  # the record's date is the truth; mismatch reported in resolve_visit
                self._stated_date = ex.visit_date.isoformat()

        # --- date
        if ex.date_invalid:
            notes.append(f"\"{ex.date_text}\" isn't a valid date. Could you give the date again?")
        elif ex.visit_date and not ex.visit_id:
            today = self.settings.today()
            if ex.visit_date > today:
                notes.append(f"{R.fmt_date(ex.visit_date.isoformat())} is in the future. Complaints can only be about past visits.")
            elif (today - ex.visit_date).days > self.settings.max_complaint_age_days:
                notes.append(f"Visits older than {self.settings.max_complaint_age_days} days can't be filed through this "
                             "assistant. Please write to the Patient Relations Office.")
            else:
                new = ex.visit_date.isoformat()
                if s.visit_date and s.visit_date != new:
                    self._log_correction("visit_date", s.visit_date, new)
                    if s.visit_id:
                        notes.append(f"Updated the visit date to {R.fmt_date(new)}; re-checking your visit records.")
                        s.clear_visit()
                self._visit_inputs_changed = self._visit_inputs_changed or s.visit_date != new or not s.visit_id
                s.visit_date = new
                if s.candidates:
                    s.candidates = []

        # --- department
        if ex.department and not ex.visit_id:
            if s.department and s.department != ex.department:
                self._log_correction("department", s.department, ex.department)
                if s.visit_id:
                    notes.append(f"Updated the department to {self.catalog.department_name(ex.department)}; re-checking your visit records.")
                    s.clear_visit()
            self._visit_inputs_changed = self._visit_inputs_changed or s.department != ex.department or not s.visit_id
            s.department = ex.department
            if s.candidates:
                s.candidates = []

        # --- picking a visit from a list
        if ex.choice_index is not None and s.expected == "visit_choice" and s.candidates:
            idx = ex.choice_index
            if idx == -1:
                idx = len(s.candidates)
            if 1 <= idx <= len(s.candidates):
                chosen = s.candidates[idx - 1]
                s.set_visit(chosen, "user_choice")
                actions.append(f"visit chosen from list -> {chosen['visit_id']}")
                notes.append(f"Got it: {R.visit_line(chosen, self.catalog)}.")
            else:
                notes.append(f"Please choose a number between 1 and {len(s.candidates)}.")

        # --- description and category
        if ex.description:
            if not s.description or s.expected == "description":
                s.description = ex.description
            elif ex.append_description:
                s.description = f"{s.description} {ex.description}"
                notes.append("I've added that to your complaint details.")
            elif ex.is_correction:
                self._log_correction("description", s.description, ex.description)
                s.description = ex.description
                notes.append("I've updated your complaint details.")

        category = ex.category
        if not category and ex.choice_index and s.expected == "category":
            keys = list(self.catalog.categories)
            if 1 <= ex.choice_index <= len(keys):
                category = keys[ex.choice_index - 1]
        if category:
            if not s.category or s.expected in ("category", "change") or ex.is_correction:
                if s.category and s.category != category:
                    self._log_correction("category", s.category, category)
                    notes.append(f"Changed the category to {self.catalog.category_label(category)}.")
                if not s.category and s.expected not in ("category",):
                    msg = f"I've recorded this as a '{self.catalog.category_label(category)}' complaint"
                    others = [self.catalog.category_label(c) for c in ex.secondary_categories if c != category]
                    if others:
                        msg += f" (you also mentioned: {', '.join(others)}; tell me if another category fits better)"
                    notes.append(msg + ".")
                    s.secondary_categories = [c for c in ex.secondary_categories if c != category]
                s.category = category
                actions.append(f"classified complaint -> {category}")

        # --- contact preference
        if ex.contact_method:
            if s.contact_method and s.contact_method != ex.contact_method:
                self._log_correction("contact_method", s.contact_method, ex.contact_method)
                notes.append("Updated how we'll contact you.")
            s.contact_method = ex.contact_method

        # A correction during confirmation sends us back to re-validate and re-confirm.
        if was_confirming and (ex.slots() or ex.is_correction):
            s.status = "collecting"
        return notes

    def resolve_visit(self, actions: list[str]) -> list[str]:
        """Match what the user said to exactly one real visit record (lookup action)."""
        s, notes = self.state, []
        if not s.patient_id or s.visit_id:
            return notes
        try:
            if s.pending_visit_id:
                vid = s.pending_visit_id
                s.pending_visit_id = None
                try:
                    v = self.backend.visits.get(vid)
                except NotFound:
                    actions.append(f"lookup visit {vid} -> not found")
                    notes.append(f"I couldn't find visit {vid}. Please check the ID on your OPD slip, or tell me the date and department instead.")
                    return notes
                if v["patient_id"] != s.patient_id:
                    actions.append(f"lookup visit {vid} -> belongs to another patient")
                    notes.append(f"Visit {vid} isn't registered under {s.patient_id}. Please check the ID, or tell me the date and department.")
                    return notes
                s.set_visit(v, "user_id")
                actions.append(f"lookup visit {vid} -> ok")
                stated = self._stated_date
                self._stated_date = None
                if stated and stated != v["date"]:
                    notes.append(f"Note: our records show {vid} was on {R.fmt_date(v['date'])}, not "
                                 f"{R.fmt_date(stated)}, so I've used the recorded date.")
                notes.append(f"Found it: {R.visit_line(v, self.catalog)}.")
                return notes

            if not (s.visit_date or s.department):
                return notes
            date = dt.date.fromisoformat(s.visit_date) if s.visit_date else None
            matches = self.backend.visits.search(s.patient_id, date, s.department)
            actions.append(f"search visits(patient={s.patient_id}, date={s.visit_date}, dept={s.department}) -> {len(matches)}")
            if len(matches) == 1:
                s.set_visit(matches[0], "resolved")
                notes.append(f"I found your visit: {R.visit_line(matches[0], self.catalog)}.")
            elif len(matches) > 1:
                s.candidates = matches[:5]
            else:
                notes.append(self._explain_no_match(s))
                recent = self.backend.visits.search(s.patient_id)[:4]
                if recent:
                    s.candidates = recent
        except ServiceUnavailable as e:
            actions.append(f"visit lookup -> ERROR {e}")
            notes.append("Sorry, the visit records system isn't responding, so I can't check your visit right now. "
                         "Please try again in a moment (your answers so far are kept).")
            s.expected = "visit"
        return notes

    def _explain_no_match(self, s: ComplaintState) -> str:
        what = []
        if s.department:
            name = self.catalog.department_name(s.department)
            what.append(f"{'an' if name[0] in 'AEIOU' else 'a'} {name} visit")
        else:
            what.append("a visit")
        if s.visit_date:
            what.append(f"on {R.fmt_date(s.visit_date)}")
        return f"I couldn't find {' '.join(what)} in {s.patient_name}'s records."

    CHANGE_TARGETS = [
        (("date", "day", "when"), "visit_date"),
        (("department", "dept", "clinic", "visit"), "department"),
        (("category", "type", "kind"), "category"),
        (("detail", "description", "text", "wording", "what happened"), "description"),
        (("contact", "phone", "email", "update"), "contact_method"),
    ]

    def _ask_what_to_change(self, text: str, actions: list[str]) -> str:
        s = self.state
        t = text.lower()
        for words, slot in self.CHANGE_TARGETS:
            if any(w in t for w in words):
                actions.append(f"user wants to change {slot}")
                if slot in ("visit_date", "department"):
                    return f"Sure. What is the correct {'date' if slot == 'visit_date' else 'department'}?" + self._set_expected("visit")
                if slot == "category":
                    return ("Sure. Which category fits best?\n" + R.category_menu(self.catalog)
                            + "\nReply with a number or a name.") + self._set_expected("category")
                if slot == "description":
                    return "Sure. Please describe what happened again." + self._set_expected("description")
                return (f"Sure. Phone ({R.mask_phone(s.patient_phone)}), email ({R.mask_email(s.patient_email)}) "
                        "or no contact needed?") + self._set_expected("contact_method")
        return ("Sorry, I didn't catch what to change. You can change the visit date, department, category, "
                "details or how we contact you.") + self._set_expected("change")

    # ------------------------------------------------------------------ asking
    def _next_question(self, actions: list[str]) -> str:
        s = self.state
        if s.status in ("submitted", "cancelled"):
            return ""
        if not s.patient_id:
            if s.failed_attempts.get("patient", 0) >= MAX_FAILURES:
                return self._set_expected("patient_id").strip() or "If you have a different patient ID, you can try it."
            return "To find your visit, please share your patient ID (e.g. P1001) or your registered phone number." + self._set_expected("patient_id")
        if s.candidates and not s.visit_id:
            options = "\n".join(f"  {i}. {R.visit_line(v, self.catalog)}" for i, v in enumerate(s.candidates, 1))
            lead = "Which visit is this about?" if s.visit_date or s.department else "Which visit is this about? Your recent visits:"
            if s.visit_date and s.department is None and len({v['date'] for v in s.candidates}) == 1:
                lead = f"You had more than one visit on {R.fmt_date(s.visit_date)}. Which one?"
            elif s.department and s.visit_date is None and len({v['department'] for v in s.candidates}) == 1:
                lead = f"You have more than one {self.catalog.department_name(s.department)} visit. Which one?"
            return f"{lead}\n{options}\nReply with the number." + self._set_expected("visit_choice")
        if not s.visit_id:
            return ("Which visit is this about? Tell me the date and department "
                    "(or the visit ID on your OPD slip, e.g. V20001).") + self._set_expected("visit")
        if not s.description:
            return "Please describe what happened." + self._set_expected("description")
        if not s.category:
            return ("Which of these best describes your complaint?\n" + R.category_menu(self.catalog)
                    + "\nReply with a number or a name.") + self._set_expected("category")
        if not s.contact_method:
            return (f"How should the Patient Relations team update you: phone ({R.mask_phone(s.patient_phone)}), "
                    f"email ({R.mask_email(s.patient_email)}) or no contact needed?") + self._set_expected("contact_method")
        s.status = "confirming"
        actions.append("all slots valid -> asking for confirmation")
        return (R.summary(s, self.catalog) + "\nShall I submit this complaint? (yes / no, or tell me what to change)"
                + self._set_expected("confirmation"))

    def _set_expected(self, slot: str) -> str:
        self.state.expected = slot
        return ""

    # ------------------------------------------------------------------ actions
    def _submit(self, actions: list[str]) -> str:
        s = self.state
        # Re-validate before writing: never submit unverified data.
        if s.missing_slots():
            s.status = "collecting"
            return "Some details still need checking. " + self._next_question(actions)
        cat = self.catalog.categories[s.category]
        payload = {
            "patient_id": s.patient_id,
            "patient_name": s.patient_name,
            "visit_id": s.visit_id,
            "visit_date": s.visit_date,
            "department": s.department,
            "doctor": s.visit_doctor,
            "category": s.category,
            "category_label": cat["label"],
            "routed_to": cat["routed_to"],
            "sla_hours": cat["sla_hours"],
            "description": s.description,
            "also_mentions": [self.catalog.category_label(c) for c in s.secondary_categories if c != s.category],
            "contact_method": s.contact_method,
            "contact_label": R.contact_label(s),
            "corrections": list(s.corrections),
        }
        ticket = None
        for attempt in (1, 2):  # one automatic retry; idempotency key prevents duplicates
            try:
                ticket = self.backend.tickets.create(payload, idempotency_key=s.session_id)
                actions.append(f"create ticket (attempt {attempt}) -> {ticket['ticket_id']}")
                break
            except ServiceUnavailable as e:
                actions.append(f"create ticket (attempt {attempt}) -> ERROR {e}")
        if not ticket:
            s.status = "confirming"
            s.expected = "confirmation"
            return ("Sorry, the complaint system is unavailable right now, so your complaint has NOT been filed yet. "
                    "Your details are saved. Say 'yes' to try again, or 'cancel'.")
        # Read-back verification: report only what the system actually stored.
        try:
            stored = self.backend.tickets.get(ticket["ticket_id"])
            actions.append(f"verify ticket {stored['ticket_id']} -> {stored['status']}")
        except (NotFound, ServiceUnavailable) as e:
            actions.append(f"verify ticket -> ERROR {e}")
            stored = ticket
        s.ticket = stored
        s.status = "submitted"
        s.expected = None
        return ("Your complaint has been filed.\n" + R.ticket_card(stored, self.catalog)
                + f"\nPlease keep the ticket number. You can ask me 'status of {stored['ticket_id']}' at any time.")

    def _check_ticket(self, ex: Extraction, actions: list[str]) -> str:
        s = self.state
        ticket_id = ex.ticket_id or (s.ticket or {}).get("ticket_id")
        if not ticket_id:
            return "Please give me the ticket number (it looks like CMP-2026-0001)."
        try:
            t = self.backend.tickets.get(ticket_id)
            actions.append(f"lookup ticket {ticket_id} -> {t['status']}")
        except NotFound:
            actions.append(f"lookup ticket {ticket_id} -> not found")
            return f"I couldn't find a ticket with number {ticket_id}. Please check the number."
        except ServiceUnavailable as e:
            actions.append(f"lookup ticket -> ERROR {e}")
            return "Sorry, the complaint system isn't responding, so I can't check that ticket right now."
        if s.patient_id and t["patient_id"] != s.patient_id:
            return f"Ticket {ticket_id} doesn't belong to {s.patient_id}, so I can't show its details."
        reply = R.ticket_card(t, self.catalog)
        if s.status in ("collecting", "confirming") and (s.description or s.patient_id):
            reply += "\n\nBack to your current complaint: " + self._next_question(actions)
        return reply

    # ------------------------------------------------------------------ bookkeeping
    def _log_correction(self, slot: str, old, new) -> None:
        fmt = {
            "visit_date": R.fmt_date,
            "department": self.catalog.department_name,
            "category": self.catalog.category_label,
        }.get(slot, lambda v: f"\"{v[:30]}…\"" if isinstance(v, str) and len(v) > 30 else str(v))
        label = slot.replace("_", " ")
        self.state.corrections.append(f"{label}: {fmt(old)} → {fmt(new)}")

    def _record(self, role: str, text: str) -> None:
        self.state.history.append({"role": role, "text": text})

    def _finish(self, text: str, reply: str, ex: Extraction, actions: list[str]) -> Turn:
        reply = reply.strip()
        self._record("assistant", reply)
        turn = Turn(user=text, reply=reply, intent=ex.intent, extraction=ex.to_dict(), actions=actions,
                    state={k: v for k, v in self.state.to_dict().items() if k != "history"})
        if self.persist:
            try:
                self.state.save(self.runtime_dir / "sessions")
                log_dir = self.runtime_dir / "logs"
                log_dir.mkdir(parents=True, exist_ok=True)
                with open(log_dir / f"{self.state.session_id}.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({"turn": self.state.turn, "user": text, "intent": ex.intent,
                                        "extraction": ex.to_dict(), "actions": actions, "reply": reply},
                                       default=str) + "\n")
            except OSError as e:  # logging must never break the conversation
                log.warning("could not persist session: %s", e)
        return turn


def _join(parts: list[str]) -> str:
    return " ".join(p.strip() for p in parts if p and p.strip())


def _short(d: dict) -> str:
    return json.dumps({k: (v[:40] + "…" if isinstance(v, str) and len(v) > 40 else v) for k, v in d.items()},
                      default=str)
