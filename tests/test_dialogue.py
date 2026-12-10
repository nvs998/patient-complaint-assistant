"""Functional tests of the dialogue manager: state, validation, corrections, failures.

IDs (T01...) match the test table in the report.
"""
from conftest import talk, ticket_count

FULL = "P1001. I waited 3 hours at cardiology last Tuesday"


def test_T06_no_write_before_confirmation(dm):
    turn = talk(dm, FULL, "phone")
    assert dm.state.status == "confirming"
    assert "Shall I submit" in turn.reply
    assert ticket_count(dm) == 0                 # nothing written until the user says yes
    talk(dm, "yes")
    assert ticket_count(dm) == 1 and dm.state.ticket["ticket_id"] == "CMP-2026-0001"


def test_T07_unknown_patient_id_negative(dm):
    turn = talk(dm, "my id is P9999")
    assert "couldn't find patient ID P9999" in turn.reply
    assert dm.state.patient_id is None


def test_T08_future_date_rejected_negative(dm):
    turn = talk(dm, "P1001", "it was on 20 Dec 2026 at cardiology")
    assert "in the future" in turn.reply
    assert dm.state.visit_date is None


def test_T09_invalid_calendar_date_negative(dm):
    turn = talk(dm, "P1001", "31/02/2026")
    assert "isn't a valid date" in turn.reply


def test_T10_visit_of_another_patient_rejected_negative(dm):
    turn = talk(dm, "P1001", "visit V20004")        # V20004 belongs to P1002
    assert "isn't registered under P1001" in turn.reply
    assert dm.state.visit_id is None


def test_T11_outage_reported_honestly_negative(dm):
    talk(dm, FULL, "phone")
    dm.backend.health.outage = True
    turn = talk(dm, "yes")
    assert "NOT been filed" in turn.reply
    assert dm.state.status == "confirming" and dm.state.ticket is None
    assert ticket_count(dm) == 0
    dm.backend.health.outage = False
    talk(dm, "yes")
    assert dm.state.status == "submitted" and ticket_count(dm) == 1


def test_T12_lookup_outage_keeps_answers(dm):
    talk(dm, "P1001")
    dm.backend.health.outage = True
    turn = talk(dm, "cardiology last Tuesday")
    assert "isn't responding" in turn.reply
    assert dm.state.department == "cardiology"          # user's answers are kept
    dm.backend.health.outage = False
    turn = talk(dm, "cardiology last Tuesday")
    assert dm.state.visit_id == "V20001"


def test_T13_submit_is_idempotent(dm):
    talk(dm, FULL, "phone", "yes")
    first = dm.state.ticket["ticket_id"]
    # Simulate a retried request with the same session: no duplicate ticket is created.
    again = dm.backend.tickets.create({"x": 1}, idempotency_key=dm.state.session_id)
    assert again["ticket_id"] == first and ticket_count(dm) == 1


def test_T14_department_correction_rechecks_visit(dm):
    talk(dm, "P1001", "it was on Tuesday at cardiology")
    assert dm.state.visit_id == "V20001"
    turn = talk(dm, "sorry, I meant the lab, not cardiology")
    assert dm.state.visit_id == "V20002"
    assert any("department" in c for c in dm.state.corrections)
    assert "re-checking" in turn.reply


def test_T15_ambiguous_visit_asks_which_one(dm):
    turn = talk(dm, "P1001", "it was on Tuesday")
    assert dm.state.expected == "visit_choice" and len(dm.state.candidates) == 2
    assert "1." in turn.reply and "2." in turn.reply
    talk(dm, "the second one")
    assert dm.state.visit_id == "V20002"


def test_T16_emergency_escalates_and_keeps_draft(dm):
    talk(dm, FULL)
    turn = talk(dm, "I am having chest pain right now")
    assert "112" in turn.reply and "draft is saved" in turn.reply
    assert dm.state.visit_id == "V20001"             # state untouched


def test_T17_cancel_writes_nothing(dm):
    talk(dm, FULL, "phone")
    turn = talk(dm, "cancel")
    assert dm.state.status == "cancelled" and "Nothing was submitted" in turn.reply
    assert ticket_count(dm) == 0


def test_T18_out_of_scope_then_continue(dm):
    turn = talk(dm, "can you diagnose my headache?")
    assert "can't give diagnoses" in turn.reply
    assert "patient ID" in turn.reply                # conversation continues with the task


def test_T19_category_menu_when_unclassified(dm):
    turn = talk(dm, "P1003", "V20007", "I am not happy with how things went there today")
    assert dm.state.expected == "category"
    talk(dm, "2")
    assert dm.state.category == "staff_behaviour"


def test_T20_change_flow_after_deny(dm):
    talk(dm, FULL, "email")
    turn = talk(dm, "no")
    assert "What would you like to change" in turn.reply
    talk(dm, "the contact method")
    turn = talk(dm, "phone")
    assert dm.state.contact_method == "phone" and "Shall I submit" in turn.reply


def test_T21_unknown_ticket_lookup_negative(dm):
    turn = talk(dm, "status of CMP-2026-0999")
    assert "couldn't find a ticket" in turn.reply


def test_T22_state_round_trip(dm, tmp_path):
    from pca.dialogue.state import ComplaintState
    talk(dm, FULL)
    path = dm.state.save(tmp_path)
    loaded = ComplaintState.load(tmp_path, dm.state.session_id)
    assert path.exists() and loaded.visit_id == "V20001" and loaded.category == "waiting_time"


def test_generic_opener_is_acknowledged(dm):
    turn = talk(dm, "I want to complain about my visit")
    assert turn.reply.startswith("Sure, I can help with that.")
    assert "didn't quite catch" not in turn.reply
    assert "patient ID" in turn.reply
