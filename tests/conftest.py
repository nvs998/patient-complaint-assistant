import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from pca.config import Settings  # noqa: E402
from pca.dialogue.manager import DialogueManager  # noqa: E402

TODAY = dt.date(2026, 12, 9)  # Wednesday; all relative dates in tests are computed from this


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("PCA_TODAY", TODAY.isoformat())
    monkeypatch.setenv("LLM_BACKEND", "rules")
    s = Settings()
    s.tickets_file = tmp_path / "tickets.json"
    return s


@pytest.fixture
def dm(settings):
    m = DialogueManager(settings, persist=False)
    m.greet()
    return m


def talk(dm, *messages):
    """Send several user messages; return the last Turn."""
    turn = None
    for msg in messages:
        turn = dm.handle(msg)
    return turn


def ticket_count(dm) -> int:
    import json
    p = dm.backend.tickets.path
    return len(json.loads(p.read_text())) if p.exists() else 0
