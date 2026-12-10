# UC4 – Failures: unknown patient, no matching visit, service outage

*Goal:* Recover from wrong input and report a failed write honestly, then retry  
*Prior context:* New session. P1004 visited Emergency on Mon 30 Nov 2026 (V20008), not on 1 Dec. The ticketing service goes down before the first submit.  
*NLU backend:* `ollama` · *today:* 2026-12-09 · *run time:* 7.35s  
*Result:* PASS

---

**Assistant:** Hello, I'm the hospital's complaint assistant. I can record a complaint about a recent visit and give you a ticket number to track it. I can't give medical advice. What happened during your visit?

**User:** P1009

**Assistant:** I couldn't find patient ID P1009 in our records. Please check it and try again. To find your visit, please share your patient ID (e.g. P1001) or your registered phone number.

<sub>`nlu[ollama] intent=provide_info slots={"patient_id": "P1009"}` · `lookup patient -> not found (P1009)`</sub>

**User:** sorry, it's P1004

**Assistant:** Thanks, Arjun. Which visit is this about? Tell me the date and department (or the visit ID on your OPD slip, e.g. V20001).

<sub>`nlu[ollama] intent=provide_info slots={"patient_id": "P1004"}` · `lookup patient -> P1004`</sub>

**User:** the emergency department on 1 Dec, the nurse ignored me and was very rude

**Assistant:** I've recorded this as a 'Staff behaviour' complaint. I couldn't find an Emergency visit on Tue 1 Dec 2026 in Arjun Nair's records. Which visit is this about?  
  1. Cardiology with Dr. S. Rao on Thu 3 Dec 2026 at 15:00 (V20009)  
  2. Emergency with Dr. R. Gupta on Mon 30 Nov 2026 at 23:10 (V20008)  
Reply with the number.

<sub>`nlu[ollama] intent=provide_info slots={"visit_date": "2026-12-01", "department": "emergency", "category": "staff_behaviour", "description": "The emergency department on 1 Dec, the n\u2026"}` · `classified complaint -> staff_behaviour` · `search visits(patient=P1004, date=2026-12-01, dept=emergency) -> 0`</sub>

**User:** oh sorry, it was 30 November

**Assistant:** I found your visit: Emergency with Dr. R. Gupta on Mon 30 Nov 2026 at 23:10 (V20008). How should the Patient Relations team update you: phone (******0004), email (a***@example.com) or no contact needed?

<sub>`nlu[ollama] intent=provide_info slots={"visit_date": "2026-11-30"}` · `search visits(patient=P1004, date=2026-11-30, dept=emergency) -> 1`</sub>

**User:** no contact needed

**Assistant:** Here is your complaint summary:  
  • Patient: Arjun Nair (P1004)  
  • Visit: Emergency with Dr. R. Gupta on Mon 30 Nov 2026 at 23:10 (V20008)  
  • Category: Staff behaviour → handled by Patient Relations Officer  
  • Details: "The emergency department on 1 Dec, the nurse ignored me and was very rude"  
  • Updates: No follow-up contact needed  
  • Changes you made: visit date: Tue 1 Dec 2026 → Mon 30 Nov 2026  
Shall I submit this complaint? (yes / no, or tell me what to change)

<sub>`nlu[ollama] intent=provide_info slots={"contact_method": "none"}` · `all slots valid -> asking for confirmation`</sub>

> ⚙️ *Simulated outage switched ON*

**User:** yes

**Assistant:** Sorry, the complaint system is unavailable right now, so your complaint has NOT been filed yet. Your details are saved. Say 'yes' to try again, or 'cancel'.

<sub>`nlu[rules] intent=confirm slots={}` · `create ticket (attempt 1) -> ERROR Complaint ticketing is temporarily unavailable (simulated outage)` · `create ticket (attempt 2) -> ERROR Complaint ticketing is temporarily unavailable (simulated outage)`</sub>

> ⚙️ *Simulated outage switched OFF*

**User:** yes

**Assistant:** Your complaint has been filed.  
Ticket CMP-2026-0001 — status: OPEN  
  • Visit: Emergency, Mon 30 Nov 2026 (V20008)  
  • Category: Staff behaviour → Patient Relations Officer  
  • Details: "The emergency department on 1 Dec, the nurse ignored me and was very rude"  
  • Updates: No follow-up contact needed  
  • Filed: 2026-12-09 00:47:16 · response due by Fri 11 Dec 2026, 00:47  
Please keep the ticket number. You can ask me 'status of CMP-2026-0001' at any time.

<sub>`nlu[rules] intent=confirm slots={}` · `create ticket (attempt 1) -> CMP-2026-0001` · `verify ticket CMP-2026-0001 -> OPEN`</sub>
