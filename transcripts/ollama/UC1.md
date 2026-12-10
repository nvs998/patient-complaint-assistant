# UC1 – Complaint with several details in one message

*Goal:* File a billing complaint stated in a single sentence  
*Prior context:* New session. Patient P1002 visited Pharmacy on Mon 7 Dec 2026 (V20005).  
*NLU backend:* `ollama` · *today:* 2026-12-09 · *run time:* 2.83s  
*Result:* PASS

---

**Assistant:** Hello, I'm the hospital's complaint assistant. I can record a complaint about a recent visit and give you a ticket number to track it. I can't give medical advice. What happened during your visit?

**User:** I'm P1002. I was overcharged at the pharmacy on Monday, they billed me twice for the same tablets

**Assistant:** Thanks, Rohan. I've recorded this as a 'Billing / charges' complaint. I found your visit: Pharmacy with Pharmacist on Mon 7 Dec 2026 at 12:45 (V20005). How should the Patient Relations team update you: phone (******0002), email (r***@example.com) or no contact needed?

<sub>`nlu[ollama] intent=provide_info slots={"patient_id": "P1002", "visit_date": "2026-12-07", "department": "pharmacy", "category": "billing", "description": "I was overcharged at the pharmacy on Mon\u2026"}` · `lookup patient -> P1002` · `classified complaint -> billing` · `search visits(patient=P1002, date=2026-12-07, dept=pharmacy) -> 1`</sub>

**User:** email me

**Assistant:** Here is your complaint summary:  
  • Patient: Rohan Mehta (P1002)  
  • Visit: Pharmacy with Pharmacist on Mon 7 Dec 2026 at 12:45 (V20005)  
  • Category: Billing / charges → handled by Billing Grievance Cell  
  • Details: "I was overcharged at the pharmacy on Monday, they billed me twice for the same tablets"  
  • Updates: Email to r***@example.com  
Shall I submit this complaint? (yes / no, or tell me what to change)

<sub>`nlu[ollama] intent=provide_info slots={"contact_method": "email"}` · `all slots valid -> asking for confirmation`</sub>

**User:** yes

**Assistant:** Your complaint has been filed.  
Ticket CMP-2026-0001 — status: OPEN  
  • Visit: Pharmacy, Mon 7 Dec 2026 (V20005)  
  • Category: Billing / charges → Billing Grievance Cell  
  • Details: "I was overcharged at the pharmacy on Monday, they billed me twice for the same tablets"  
  • Updates: Email to r***@example.com  
  • Filed: 2026-12-09 00:46:56 · response due by Mon 14 Dec 2026, 00:46  
Please keep the ticket number. You can ask me 'status of CMP-2026-0001' at any time.

<sub>`nlu[rules] intent=confirm slots={}` · `create ticket (attempt 1) -> CMP-2026-0001` · `verify ticket CMP-2026-0001 -> OPEN`</sub>
