"""Streamlit chat UI for the Patient Complaint Assistant.

Run:  streamlit run app_streamlit.py
The sidebar shows the live dialogue state, the NLU output and service actions for each
turn (useful for the demo video), and a switch to simulate a back-end outage.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from pca.config import get_settings  # noqa: E402
from pca.dialogue.manager import DialogueManager  # noqa: E402

st.set_page_config(page_title="Patient Complaint Assistant", page_icon="🏥")
settings = get_settings()


def new_session() -> None:
    dm = DialogueManager(settings)
    st.session_state.dm = dm
    st.session_state.messages = [{"role": "assistant", "content": dm.greet()}]
    st.session_state.last_turn = None


if "dm" not in st.session_state:
    new_session()
dm: DialogueManager = st.session_state.dm

st.title("🏥 Patient Complaint Assistant")
st.caption(f"NLU backend: **{settings.llm_backend}**"
           + (f" ({settings.ollama_model})" if settings.llm_backend == "ollama" else "")
           + f" · today = {settings.today()} · session {dm.state.session_id} · synthetic data only")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"].replace("\n", "  \n"))

if prompt := st.chat_input("Type your message…"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.spinner("Thinking…"):
        turn = dm.handle(prompt)
    st.session_state.messages.append({"role": "assistant", "content": turn.reply})
    st.session_state.last_turn = turn
    st.rerun()

with st.sidebar:
    st.header("Controls")
    if st.button("New complaint"):
        new_session()
        st.rerun()
    dm.backend.health.outage = st.toggle("Simulate back-end outage", value=dm.backend.health.outage)

    st.header("Dialogue state")
    state = {k: v for k, v in dm.state.to_dict().items() if k not in ("history",)}
    st.code(json.dumps(state, indent=2, default=str), language="json")

    turn = st.session_state.get("last_turn")
    if turn:
        st.header("Last turn")
        st.write(f"Intent: `{turn.intent}`")
        st.write("Actions:")
        for a in turn.actions:
            st.code(a)
        with st.expander("NLU extraction"):
            st.code(json.dumps(turn.extraction, indent=2, default=str), language="json")
