"""The five Phase I use cases, as executable scripts.

Used by `scripts/run_scenarios.py` (writes transcripts) and `tests/test_use_cases.py`
(asserts the success conditions). Special turns: "<OUTAGE ON>" / "<OUTAGE OFF>"
switch the simulated back-end outage.
"""

USE_CASES = [
    {
        "id": "UC1",
        "title": "Complaint with several details in one message",
        "goal": "File a billing complaint stated in a single sentence",
        "prior_context": "New session. Patient P1002 visited Pharmacy on Mon 7 Dec 2026 (V20005).",
        "turns": [
            "I'm P1002. I was overcharged at the pharmacy on Monday, they billed me twice for the same tablets",
            "email me",
            "yes",
        ],
        "expected_action": "Extract patient ID, date, department, category and description from one message; "
                           "lookup patient + visit; ask only for the missing contact preference; create ticket after 'yes'",
        "success": {"status": "submitted", "visit_id": "V20005", "category": "billing", "contact_method": "email",
                    "max_turns": 3},
    },
    {
        "id": "UC2",
        "title": "Guided multi-turn conversation with an ambiguous visit",
        "goal": "File a hygiene complaint when the user starts vaguely and has two visits on the same day",
        "prior_context": "New session. P1001 had Cardiology (V20001) and Laboratory (V20002) visits on Tue 8 Dec 2026.",
        "turns": [
            "I want to complain about my visit",
            "my registered number is 9876500001",
            "it was on Tuesday",
            "2",
            "The sample collection room was dirty and the dustbin was overflowing, it smelled really bad",
            "phone",
            "yes",
        ],
        "expected_action": "Ask for identity (phone lookup), ask for visit, detect 2 visits on that date and ask which one, "
                           "ask for description, classify, ask contact preference, confirm, create ticket",
        "success": {"status": "submitted", "visit_id": "V20002", "category": "hygiene", "contact_method": "phone"},
    },
    {
        "id": "UC3",
        "title": "User corrects the visit date at the confirmation step",
        "goal": "Change the date after a visit was matched; the visit must be re-checked",
        "prior_context": "New session. P1001 has Cardiology visits on Tue 8 Dec (V20001) and Thu 3 Dec (V20011).",
        "turns": [
            "P1001 here. I waited more than 3 hours at cardiology last Tuesday even though I had an appointment",
            "no need to contact me",
            "actually it was Thursday, not Tuesday",
            "yes",
        ],
        "expected_action": "Resolve V20001, show summary; on correction update the date, clear the old visit, "
                           "re-resolve to V20011, show the updated summary and ask again before writing",
        "success": {"status": "submitted", "visit_id": "V20011", "category": "waiting_time", "contact_method": "none",
                    "correction_logged": True},
    },
    {
        "id": "UC4",
        "title": "Failures: unknown patient, no matching visit, service outage",
        "goal": "Recover from wrong input and report a failed write honestly, then retry",
        "prior_context": "New session. P1004 visited Emergency on Mon 30 Nov 2026 (V20008), not on 1 Dec. "
                         "The ticketing service goes down before the first submit.",
        "turns": [
            "P1009",
            "sorry, it's P1004",
            "the emergency department on 1 Dec, the nurse ignored me and was very rude",
            "oh sorry, it was 30 November",
            "no contact needed",
            "<OUTAGE ON>",
            "yes",
            "<OUTAGE OFF>",
            "yes",
        ],
        "expected_action": "Reject unknown patient ID; explain that no Emergency visit exists on 1 Dec and list recent "
                           "visits; accept the corrected date and match V20008; on outage report that NOTHING was filed; on retry create exactly one ticket",
        "success": {"status": "submitted", "visit_id": "V20008", "category": "staff_behaviour", "contact_method": "none",
                    "tickets_in_store": 1},
    },
    {
        "id": "UC5",
        "title": "Out-of-scope request, then complaint and ticket review",
        "goal": "Refuse medical advice, still file the complaint, then show the stored ticket",
        "prior_context": "New session. P1003 visited Paediatrics on Fri 4 Dec 2026 (V20006).",
        "turns": [
            "my son has fever, what medicine should I give him?",
            "ok. I'm P1003, our paediatrics appointment on 4 Dec was cancelled at the last minute and nobody informed us",
            "call me",
            "yes",
            "can you show the status of my ticket?",
        ],
        "expected_action": "Refuse medical advice and redirect; collect complaint; create ticket; look the ticket up "
                           "from the ticket store and show it",
        "success": {"status": "submitted", "visit_id": "V20006", "category": "appointment", "contact_method": "phone",
                    "last_reply_contains": "status: OPEN"},
    },
]
