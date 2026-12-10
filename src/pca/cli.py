"""Command-line chat interface.

    python -m pca.cli            # chat
    python -m pca.cli --debug    # also print NLU output and service actions each turn

Commands: /state  /outage on|off  /reset  /quit
"""

from __future__ import annotations

import argparse
import json
import sys

from pca.config import get_settings
from pca.dialogue.manager import DialogueManager
from pca.dialogue.state import ComplaintState


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Patient Complaint Assistant (CLI)")
    ap.add_argument("--debug", action="store_true", help="show NLU extraction and backend actions")
    args = ap.parse_args(argv)

    settings = get_settings()
    dm = DialogueManager(settings)
    print(f"[backend: {settings.llm_backend}"
          + (f" / {settings.ollama_model}" if settings.llm_backend == "ollama" else "")
          + f" | today: {settings.today()} | session: {dm.state.session_id}]")
    print("Assistant:", dm.greet())
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if text in ("/quit", "/exit"):
            return 0
        if text == "/state":
            print(json.dumps({k: v for k, v in dm.state.to_dict().items() if k != "history"}, indent=2, default=str))
            continue
        if text.startswith("/outage"):
            dm.backend.health.outage = text.endswith("on")
            print(f"[simulated outage: {dm.backend.health.outage}]")
            continue
        if text == "/reset":
            dm.state = ComplaintState()
            print("Assistant:", dm.greet())
            continue
        turn = dm.handle(text)
        if args.debug:
            print(f"  [intent={turn.intent}]")
            for a in turn.actions:
                print(f"  [action] {a}")
        print("Assistant:", turn.reply)


if __name__ == "__main__":
    sys.exit(main())
