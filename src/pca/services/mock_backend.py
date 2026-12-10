"""Mock hospital back-end services (synthetic data only).

* PatientService  - lookup by patient ID or registered phone number   (read)
* VisitService    - lookup of OPD/department visits                     (read)
* TicketService   - create and fetch complaint tickets                  (write, persisted to JSON)

`ServiceHealth` lets a demo or a test switch a simulated outage on, so we can show the
assistant reporting a real failure instead of pretending the action worked.
"""

from __future__ import annotations

import datetime as dt
import json
import threading
from dataclasses import dataclass
from pathlib import Path


class ServiceUnavailable(Exception):
    """Raised when the (mock) back-end is down."""


class NotFound(Exception):
    pass


@dataclass
class ServiceHealth:
    outage: bool = False

    def check(self, service: str) -> None:
        if self.outage:
            raise ServiceUnavailable(f"{service} is temporarily unavailable (simulated outage)")


class PatientService:
    def __init__(self, data_dir: Path, health: ServiceHealth):
        self._patients = json.loads((data_dir / "patients.json").read_text(encoding="utf-8"))
        self.health = health

    def get(self, patient_id: str) -> dict:
        self.health.check("Patient registry")
        rec = self._patients.get(patient_id.upper())
        if not rec:
            raise NotFound(patient_id)
        return {"patient_id": patient_id.upper(), **rec}

    def find_by_phone(self, phone: str) -> dict:
        self.health.check("Patient registry")
        for pid, rec in self._patients.items():
            if rec["phone"] == phone:
                return {"patient_id": pid, **rec}
        raise NotFound(phone)


class VisitService:
    def __init__(self, data_dir: Path, health: ServiceHealth):
        self._visits = json.loads((data_dir / "visits.json").read_text(encoding="utf-8"))
        self.health = health

    def get(self, visit_id: str) -> dict:
        self.health.check("Visit records")
        for v in self._visits:
            if v["visit_id"] == visit_id.upper():
                return dict(v)
        raise NotFound(visit_id)

    def search(self, patient_id: str, date: dt.date | None = None, department: str | None = None) -> list[dict]:
        self.health.check("Visit records")
        out = []
        for v in self._visits:
            if v["patient_id"] != patient_id:
                continue
            if date and v["date"] != date.isoformat():
                continue
            if department and v["department"] != department:
                continue
            out.append(dict(v))
        return sorted(out, key=lambda v: (v["date"], v["time"]), reverse=True)


class TicketService:
    """Writes tickets to a JSON file. Idempotent per session: a retry never creates a duplicate."""

    _lock = threading.Lock()

    def __init__(self, tickets_file: Path, health: ServiceHealth, clock=dt.datetime.now):
        self.path = Path(tickets_file)
        self.health = health
        self.clock = clock
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _read(self) -> dict:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def create(self, payload: dict, idempotency_key: str) -> dict:
        self.health.check("Complaint ticketing")
        with self._lock:
            data = self._read()
            for t in data.values():
                if t.get("idempotency_key") == idempotency_key:
                    return t
            year = self.clock().year
            seq = 1 + sum(1 for k in data if k.startswith(f"CMP-{year}-"))
            ticket_id = f"CMP-{year}-{seq:04d}"
            ticket = {
                "ticket_id": ticket_id,
                "status": "OPEN",
                "created_at": self.clock().isoformat(timespec="seconds"),
                "idempotency_key": idempotency_key,
                **payload,
            }
            data[ticket_id] = ticket
            self._write(data)
            return ticket

    def get(self, ticket_id: str) -> dict:
        self.health.check("Complaint ticketing")
        t = self._read().get(ticket_id.upper())
        if not t:
            raise NotFound(ticket_id)
        return t


class Backend:
    """Bundle of all mock services sharing one health switch."""

    def __init__(self, data_dir: Path, tickets_file: Path, clock=dt.datetime.now):
        self.health = ServiceHealth()
        self.patients = PatientService(data_dir, self.health)
        self.visits = VisitService(data_dir, self.health)
        self.tickets = TicketService(tickets_file, self.health, clock=clock)
