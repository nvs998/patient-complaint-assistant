"""Response templates (natural-language generation).

Replies are built from templates filled with *verified* values from the state and the
mock services, so the assistant can never state a fact that is not in the data.
"""

from __future__ import annotations

import datetime as dt

from pca.services.catalog import Catalog

GREETING = (
    "Hello, I'm the hospital's complaint assistant. I can record a complaint about a recent visit "
    "and give you a ticket number to track it. I can't give medical advice."
)

HELP = (
    "I can: (1) record a complaint about a hospital visit, (2) find the visit in your records, "
    "(3) file a complaint ticket after you confirm, and (4) look up an existing ticket (e.g. 'status of CMP-2026-0001'). "
    "You can correct anything at any time, e.g. 'actually it was Thursday'."
)

EMERGENCY = (
    "This sounds like it could be a medical emergency. Please call 112 (or 108 for an ambulance) "
    "or go to the nearest Emergency department now. I'm only a complaint assistant and can't help with urgent care."
)

OUT_OF_SCOPE = {
    "medical_advice": "I'm sorry, I can't give diagnoses or medical advice. Please speak to a doctor for that.",
    "booking": "I can't book appointments, but the hospital's appointment desk can help with that.",
    "unrelated": "That's outside what I can help with.",
    "llm": "That's outside what I can help with.",
}
SCOPE_REMINDER = "I can help you file a complaint about a hospital visit."


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "?"
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b %Y')}"


def mask_phone(phone: str | None) -> str:
    return f"******{phone[-4:]}" if phone else "?"


def mask_email(email: str | None) -> str:
    if not email or "@" not in email:
        return "?"
    user, domain = email.split("@", 1)
    return f"{user[0]}***@{domain}"


def visit_line(v: dict, catalog: Catalog) -> str:
    return (f"{catalog.department_name(v['department'])} with {v.get('doctor', '?')} on "
            f"{fmt_date(v['date'])} at {v.get('time', '?')} ({v['visit_id']})")


def category_menu(catalog: Catalog) -> str:
    return "\n".join(f"  {i}. {c['label']}" for i, c in enumerate(catalog.categories.values(), 1))


def contact_label(state) -> str:
    return {
        "phone": f"Phone call to {mask_phone(state.patient_phone)}",
        "email": f"Email to {mask_email(state.patient_email)}",
        "none": "No follow-up contact needed",
    }.get(state.contact_method, "?")


def summary(state, catalog: Catalog) -> str:
    cat = catalog.categories.get(state.category, {})
    lines = [
        "Here is your complaint summary:",
        f"  • Patient: {state.patient_name} ({state.patient_id})",
        f"  • Visit: {catalog.department_name(state.department)} with {state.visit_doctor} on "
        f"{fmt_date(state.visit_date)} at {state.visit_time} ({state.visit_id})",
        f"  • Category: {cat.get('label', '?')} → handled by {cat.get('routed_to', '?')}",
        f"  • Details: \"{state.description}\"",
        f"  • Updates: {contact_label(state)}",
    ]
    if state.corrections:
        lines.append("  • Changes you made: " + "; ".join(state.corrections))
    return "\n".join(lines)


def ticket_card(t: dict, catalog: Catalog) -> str:
    due = dt.datetime.fromisoformat(t["created_at"]) + dt.timedelta(hours=t.get("sla_hours", 72))
    return "\n".join([
        f"Ticket {t['ticket_id']} — status: {t['status']}",
        f"  • Visit: {catalog.department_name(t['department'])}, {fmt_date(t['visit_date'])} ({t['visit_id']})",
        f"  • Category: {t['category_label']} → {t['routed_to']}",
        f"  • Details: \"{t['description']}\"",
        f"  • Updates: {t['contact_label']}",
        f"  • Filed: {t['created_at'].replace('T', ' ')} · response due by {due.strftime('%a %d %b %Y, %H:%M')}",
    ])
