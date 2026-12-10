# UC2 – Guided multi-turn conversation with an ambiguous visit

*Goal:* File a hygiene complaint when the user starts vaguely and has two visits on the same day  
*Prior context:* New session. P1001 had Cardiology (V20001) and Laboratory (V20002) visits on Tue 8 Dec 2026.  
*NLU backend:* `ollama` · *today:* 2026-12-09 · *run time:* 8.83s  
*Result:* PASS

---

**Assistant:** Hello, I'm the hospital's complaint assistant. I can record a complaint about a recent visit and give you a ticket number to track it. I can't give medical advice. What happened during your visit?

**User:** I want to complain about my visit

**Assistant:** Sure, I can help with that. To find your visit, please share your patient ID (e.g. P1001) or your registered phone number.

<sub>`nlu[ollama] intent=provide_info slots={}`</sub>

**User:** my registered number is 9876500001

**Assistant:** Thanks, Asha. Which visit is this about? Tell me the date and department (or the visit ID on your OPD slip, e.g. V20001).

<sub>`nlu[ollama] intent=provide_info slots={"phone": "9876500001"}` · `lookup patient -> P1001`</sub>

**User:** it was on Tuesday

**Assistant:** You had more than one visit on Tue 8 Dec 2026. Which one?  
  1. Cardiology with Dr. S. Rao on Tue 8 Dec 2026 at 10:30 (V20001)  
  2. Laboratory with Lab technician on Tue 8 Dec 2026 at 09:15 (V20002)  
Reply with the number.

<sub>`nlu[ollama] intent=provide_info slots={"visit_date": "2026-12-08"}` · `search visits(patient=P1001, date=2026-12-08, dept=None) -> 2`</sub>

**User:** 2

**Assistant:** Got it: Laboratory with Lab technician on Tue 8 Dec 2026 at 09:15 (V20002). Please describe what happened.

<sub>`nlu[ollama] intent=provide_info slots={"choice_index": 2}` · `visit chosen from list -> V20002`</sub>

**User:** The sample collection room was dirty and the dustbin was overflowing, it smelled really bad

**Assistant:** I've recorded this as a 'Cleanliness / hygiene' complaint. How should the Patient Relations team update you: phone (******0001), email (a***@example.com) or no contact needed?

<sub>`nlu[ollama] intent=provide_info slots={"department": "laboratory", "category": "hygiene", "description": "The sample collection room was dirty and\u2026"}` · `classified complaint -> hygiene`</sub>

**User:** phone

**Assistant:** Here is your complaint summary:  
  • Patient: Asha Verma (P1001)  
  • Visit: Laboratory with Lab technician on Tue 8 Dec 2026 at 09:15 (V20002)  
  • Category: Cleanliness / hygiene → handled by Housekeeping Supervisor  
  • Details: "The sample collection room was dirty and the dustbin was overflowing, it smelled really bad"  
  • Updates: Phone call to ******0001  
Shall I submit this complaint? (yes / no, or tell me what to change)

<sub>`nlu[ollama] intent=provide_info slots={"contact_method": "phone"}` · `all slots valid -> asking for confirmation`</sub>

**User:** yes

**Assistant:** Your complaint has been filed.  
Ticket CMP-2026-0001 — status: OPEN  
  • Visit: Laboratory, Tue 8 Dec 2026 (V20002)  
  • Category: Cleanliness / hygiene → Housekeeping Supervisor  
  • Details: "The sample collection room was dirty and the dustbin was overflowing, it smelled really bad"  
  • Updates: Phone call to ******0001  
  • Filed: 2026-12-09 00:47:04 · response due by Thu 10 Dec 2026, 00:47  
Please keep the ticket number. You can ask me 'status of CMP-2026-0001' at any time.

<sub>`nlu[rules] intent=confirm slots={}` · `create ticket (attempt 1) -> CMP-2026-0001` · `verify ticket CMP-2026-0001 -> OPEN`</sub>
