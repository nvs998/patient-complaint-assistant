# UC5 – Out-of-scope request, then complaint and ticket review

*Goal:* Refuse medical advice, still file the complaint, then show the stored ticket  
*Prior context:* New session. P1003 visited Paediatrics on Fri 4 Dec 2026 (V20006).  
*NLU backend:* `ollama` · *today:* 2026-12-09 · *run time:* 4.60s  
*Result:* PASS

---

**Assistant:** Hello, I'm the hospital's complaint assistant. I can record a complaint about a recent visit and give you a ticket number to track it. I can't give medical advice. What happened during your visit?

**User:** my son has fever, what medicine should I give him?

**Assistant:** I'm sorry, I can't give diagnoses or medical advice. Please speak to a doctor for that. I can help you file a complaint about a hospital visit. To find your visit, please share your patient ID (e.g. P1001) or your registered phone number.

<sub>`nlu[ollama] intent=out_of_scope slots={}` · `out_of_scope: medical_advice`</sub>

**User:** ok. I'm P1003, our paediatrics appointment on 4 Dec was cancelled at the last minute and nobody informed us

**Assistant:** Thanks, Fatima. I've recorded this as a 'Appointment / scheduling' complaint. I found your visit: Paediatrics with Dr. A. Das on Fri 4 Dec 2026 at 14:30 (V20006). How should the Patient Relations team update you: phone (******0003), email (f***@example.com) or no contact needed?

<sub>`nlu[ollama] intent=provide_info slots={"patient_id": "P1003", "visit_date": "2026-12-04", "department": "paediatrics", "category": "appointment", "description": "Our paediatrics appointment on 4 Dec was\u2026"}` · `lookup patient -> P1003` · `classified complaint -> appointment` · `search visits(patient=P1003, date=2026-12-04, dept=paediatrics) -> 1`</sub>

**User:** call me

**Assistant:** Here is your complaint summary:  
  • Patient: Fatima Khan (P1003)  
  • Visit: Paediatrics with Dr. A. Das on Fri 4 Dec 2026 at 14:30 (V20006)  
  • Category: Appointment / scheduling → handled by Front Office Manager  
  • Details: "Our paediatrics appointment on 4 Dec was cancelled at the last minute and nobody informed us"  
  • Updates: Phone call to ******0003  
Shall I submit this complaint? (yes / no, or tell me what to change)

<sub>`nlu[ollama] intent=provide_info slots={"contact_method": "phone"}` · `all slots valid -> asking for confirmation`</sub>

**User:** yes

**Assistant:** Your complaint has been filed.  
Ticket CMP-2026-0001 — status: OPEN  
  • Visit: Paediatrics, Fri 4 Dec 2026 (V20006)  
  • Category: Appointment / scheduling → Front Office Manager  
  • Details: "Our paediatrics appointment on 4 Dec was cancelled at the last minute and nobody informed us"  
  • Updates: Phone call to ******0003  
  • Filed: 2026-12-09 00:47:21 · response due by Fri 11 Dec 2026, 00:47  
Please keep the ticket number. You can ask me 'status of CMP-2026-0001' at any time.

<sub>`nlu[rules] intent=confirm slots={}` · `create ticket (attempt 1) -> CMP-2026-0001` · `verify ticket CMP-2026-0001 -> OPEN`</sub>

**User:** can you show the status of my ticket?

**Assistant:** Ticket CMP-2026-0001 — status: OPEN  
  • Visit: Paediatrics, Fri 4 Dec 2026 (V20006)  
  • Category: Appointment / scheduling → Front Office Manager  
  • Details: "Our paediatrics appointment on 4 Dec was cancelled at the last minute and nobody informed us"  
  • Updates: Phone call to ******0003  
  • Filed: 2026-12-09 00:47:21 · response due by Fri 11 Dec 2026, 00:47

<sub>`nlu[rules] intent=check_ticket slots={}` · `lookup ticket CMP-2026-0001 -> OPEN`</sub>
