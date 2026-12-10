# UC3 – User corrects the visit date at the confirmation step

*Goal:* Change the date after a visit was matched; the visit must be re-checked  
*Prior context:* New session. P1001 has Cardiology visits on Tue 8 Dec (V20001) and Thu 3 Dec (V20011).  
*NLU backend:* `ollama` · *today:* 2026-12-09 · *run time:* 4.31s  
*Result:* PASS

---

**Assistant:** Hello, I'm the hospital's complaint assistant. I can record a complaint about a recent visit and give you a ticket number to track it. I can't give medical advice. What happened during your visit?

**User:** P1001 here. I waited more than 3 hours at cardiology last Tuesday even though I had an appointment

**Assistant:** Thanks, Asha. I've recorded this as a 'Waiting time / delay' complaint (you also mentioned: Appointment / scheduling; tell me if another category fits better). I found your visit: Cardiology with Dr. S. Rao on Tue 8 Dec 2026 at 10:30 (V20001). How should the Patient Relations team update you: phone (******0001), email (a***@example.com) or no contact needed?

<sub>`nlu[ollama] intent=provide_info slots={"patient_id": "P1001", "visit_date": "2026-12-08", "department": "cardiology", "category": "waiting_time", "description": "I waited more than 3 hours at cardiology\u2026"}` · `lookup patient -> P1001` · `classified complaint -> waiting_time` · `search visits(patient=P1001, date=2026-12-08, dept=cardiology) -> 1`</sub>

**User:** no need to contact me

**Assistant:** Here is your complaint summary:  
  • Patient: Asha Verma (P1001)  
  • Visit: Cardiology with Dr. S. Rao on Tue 8 Dec 2026 at 10:30 (V20001)  
  • Category: Waiting time / delay → handled by Patient Flow Team  
  • Details: "I waited more than 3 hours at cardiology last Tuesday even though I had an appointment"  
  • Updates: No follow-up contact needed  
Shall I submit this complaint? (yes / no, or tell me what to change)

<sub>`nlu[ollama] intent=provide_info slots={"contact_method": "none"}` · `all slots valid -> asking for confirmation`</sub>

**User:** actually it was Thursday, not Tuesday

**Assistant:** Updated the visit date to Thu 3 Dec 2026; re-checking your visit records. I found your visit: Cardiology with Dr. S. Rao on Thu 3 Dec 2026 at 11:00 (V20011). Here is your complaint summary:  
  • Patient: Asha Verma (P1001)  
  • Visit: Cardiology with Dr. S. Rao on Thu 3 Dec 2026 at 11:00 (V20011)  
  • Category: Waiting time / delay → handled by Patient Flow Team  
  • Details: "I waited more than 3 hours at cardiology last Tuesday even though I had an appointment"  
  • Updates: No follow-up contact needed  
  • Changes you made: visit date: Tue 8 Dec 2026 → Thu 3 Dec 2026  
Shall I submit this complaint? (yes / no, or tell me what to change)

<sub>`nlu[ollama] intent=provide_info slots={"visit_date": "2026-12-03"}` · `search visits(patient=P1001, date=2026-12-03, dept=cardiology) -> 1` · `all slots valid -> asking for confirmation`</sub>

**User:** yes

**Assistant:** Your complaint has been filed.  
Ticket CMP-2026-0001 — status: OPEN  
  • Visit: Cardiology, Thu 3 Dec 2026 (V20011)  
  • Category: Waiting time / delay → Patient Flow Team  
  • Details: "I waited more than 3 hours at cardiology last Tuesday even though I had an appointment"  
  • Updates: No follow-up contact needed  
  • Filed: 2026-12-09 00:47:09 · response due by Sat 12 Dec 2026, 00:47  
Please keep the ticket number. You can ask me 'status of CMP-2026-0001' at any time.

<sub>`nlu[rules] intent=confirm slots={}` · `create ticket (attempt 1) -> CMP-2026-0001` · `verify ticket CMP-2026-0001 -> OPEN`</sub>
