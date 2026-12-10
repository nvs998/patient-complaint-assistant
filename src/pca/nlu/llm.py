"""LLM-based NLU using a FREE local model (Ollama) or a Hugging Face model.

Design rule: the LLM only *reads* the user's message and returns JSON. It never decides
what the assistant does next, never calls services and never writes the reply. Python
(dialogue manager) owns state, validation and actions, so the model cannot invent a
ticket or claim an action that did not happen.

Safety net ("grounding check"): IDs and phone numbers proposed by the model are kept only
if they literally appear in the user's text; dates are re-parsed by our deterministic
parser; departments/categories must map to keys in the catalogue. Anything else is dropped.
If the model is unreachable or returns bad JSON we fall back to the rule extractor.
"""

from __future__ import annotations

import json
import logging
import re

import requests

from pca.nlu.dates import parse_date
from pca.nlu.rules import RuleExtractor
from pca.nlu.schema import CONTACT_METHODS, INTENTS, Extraction
from pca.services.catalog import Catalog

log = logging.getLogger(__name__)

# Intents the model is allowed to assign. emergency, confirm, restart, greet, help and
# check_ticket are decided only by the deterministic rules.
LLM_OVERRIDABLE_INTENTS = ("deny", "cancel", "out_of_scope")

SYSTEM_PROMPT = """You are the language-understanding module of a hospital patient-complaint assistant.
Read ONE user message and return ONLY a JSON object. Do not answer the user.
Fields (use null when the message does not contain the information; never guess IDs):
- intent: one of {intents}
- patient_id: like "P1001" if written by the user
- visit_id: like "V20001" if written by the user
- date_text: the exact words the user used for the visit date (e.g. "last Tuesday", "8 Dec"), or null
- department: one of {departments}, or null
- category: one of {categories}, or null. Classify the complaint.
- description: a one-sentence neutral summary of the complaint in the user's words, or null if no complaint is described
- contact_method: one of phone, email, none (only if the user says how to be contacted)
- is_correction: true if the user is changing something they said before ("actually", "instead", "not X but Y")
Intent guide: "emergency" only for an urgent medical situation happening now; "out_of_scope" for requests
for diagnosis, medical advice, appointment booking or unrelated topics; "confirm"/"deny" for yes/no answers;
"cancel" to abandon; "restart" for a new complaint; "check_ticket" to ask about an existing ticket.
Example: "P1002 here, overcharged at the pharmacy on Monday" ->
{{"intent":"provide_info","patient_id":"P1002","visit_id":null,"date_text":"Monday","department":"pharmacy",
"category":"billing","description":"Overcharged at the pharmacy","contact_method":null,"is_correction":false}}
Example: "no wait, it was the lab not cardiology" ->
{{"intent":"provide_info","patient_id":null,"visit_id":null,"date_text":null,"department":"laboratory",
"category":null,"description":null,"contact_method":null,"is_correction":true}}
{expected}"""


def _json_schema(catalog: Catalog) -> dict:
    def nullable(t, enum=None):
        inner = {"type": t, **({"enum": list(enum)} if enum else {})}
        return {"anyOf": [inner, {"type": "null"}]}

    return {
        "type": "object",
        "properties": {
            "intent": {"type": "string", "enum": list(INTENTS)},
            "patient_id": nullable("string"),
            "visit_id": nullable("string"),
            "date_text": nullable("string"),
            "department": nullable("string", catalog.departments.keys()),
            "category": nullable("string", catalog.categories.keys()),
            "description": nullable("string"),
            "contact_method": nullable("string", CONTACT_METHODS),
            "is_correction": {"type": "boolean"},
        },
        "required": ["intent", "is_correction"],
    }


class LLMExtractor:
    """Hybrid extractor: LLM for meaning (intent, category, department, summary) + rules for exact values."""

    def __init__(self, catalog: Catalog, rules: RuleExtractor, client):
        self.catalog = catalog
        self.rules = rules
        self.client = client
        self.name = client.name

    def _prompt(self, expected: str | None) -> str:
        exp = f"The assistant has just asked the user for: {expected}." if expected else ""
        return SYSTEM_PROMPT.format(
            intents=", ".join(INTENTS),
            departments=", ".join(self.catalog.departments),
            categories=", ".join(self.catalog.categories),
            expected=exp,
        )

    def extract(self, text: str, expected: str | None = None) -> Extraction:
        base = self.rules.extract(text, expected)
        # Safety-critical and exact intents are decided by rules, never overridden by the model.
        if base.intent in ("emergency", "check_ticket", "confirm", "restart", "greet", "help"):
            return base
        try:
            raw = self.client.complete_json(self._prompt(expected), text, _json_schema(self.catalog))
        except Exception as exc:  # network down, model missing, bad JSON...
            log.warning("LLM extraction failed (%s); using rules", exc)
            base.notes.append(f"llm_fallback: {type(exc).__name__}")
            return base
        return self._merge(base, raw, text)

    def _merge(self, base: Extraction, raw: dict, text: str) -> Extraction:
        ex = base
        ex.backend = self.name
        ex.notes.append(f"llm_raw={json.dumps(raw, default=str)[:400]}")

        # The model may only re-label an ordinary message as deny / cancel / out_of_scope.
        # Exact control intents stay with the rules (they already matched them above), and a
        # message where the rules found a concrete answer ("2" for a visit list, "phone" for
        # contact) stays provide_info: small models mislabel such bare answers as
        # restart/help, which would wipe or ignore what the user just said.
        intent = raw.get("intent")
        if (intent in LLM_OVERRIDABLE_INTENTS and base.intent == "provide_info"
                and not (base.slots() and intent != "out_of_scope")):
            ex.intent = intent
            if intent == "out_of_scope":
                ex.out_of_scope_reason = ex.out_of_scope_reason or "llm"

        # Grounding check: model-proposed IDs must appear verbatim in the user's text.
        for field in ("patient_id", "visit_id"):
            val = raw.get(field)
            if val and not getattr(ex, field):
                if re.search(re.escape(str(val)), text, re.I):
                    setattr(ex, field, str(val).upper())
                else:
                    ex.notes.append(f"dropped_ungrounded_{field}={val}")

        if not ex.visit_date and raw.get("date_text"):
            dm = parse_date(str(raw["date_text"]), self.rules.today_fn())
            if dm and dm.value:
                ex.visit_date, ex.date_text = dm.value, dm.text

        dept = self.catalog.normalise_department(raw.get("department"))
        if dept and (not ex.department or ex.department == dept):
            ex.department = dept
        elif dept and ex.department and dept != ex.department:
            ex.notes.append(f"department_conflict rules={ex.department} llm={dept}")  # keep the literal match

        cat = self.catalog.normalise_category(raw.get("category"))
        if cat:
            ex.category = cat  # the model is better than keywords at classification

        desc = raw.get("description")
        if desc and isinstance(desc, str) and len(desc.split()) >= 3 and (ex.description or ex.category or cat):
            ex.description = ex.description or text.strip()
            ex.notes.append(f"llm_summary={desc}")

        if raw.get("contact_method") in CONTACT_METHODS and not ex.contact_method:
            ex.contact_method = raw["contact_method"]
        if raw.get("is_correction") is True:
            ex.is_correction = True
        return ex


THINKING_MODELS = {"qwen3", "deepseek-r1", "gpt-oss", "magistral"}


class OllamaClient:
    """Calls a local Ollama server (free, offline). https://ollama.com"""

    name = "ollama"

    def __init__(self, url: str, model: str, timeout: float = 60):
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        resp = requests.post(
            f"{self.url}/api/chat",
            json={
                "model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "format": schema,          # constrained decoding to our JSON schema
                "stream": False,
                "options": {"temperature": 0, "seed": 42},
                # Reasoning models (qwen3, deepseek-r1, gpt-oss) are much faster with thinking off.
                **({"think": False} if self.model.split(":")[0] in THINKING_MODELS else {}),
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return json.loads(resp.json()["message"]["content"])


class HuggingFaceClient:
    """Runs a small instruct model locally through transformers (free; GPU optional)."""

    name = "hf"

    def __init__(self, model: str):
        from transformers import pipeline  # imported lazily: optional dependency

        self.pipe = pipeline("text-generation", model=model, device_map="auto")

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        messages = [
            {"role": "system", "content": system + "\nRespond with JSON only."},
            {"role": "user", "content": user},
        ]
        out = self.pipe(messages, max_new_tokens=256, do_sample=False)
        content = out[0]["generated_text"][-1]["content"]
        match = re.search(r"\{.*\}", content, re.S)
        if not match:
            raise ValueError("model did not return JSON")
        return json.loads(match.group(0))


def build_extractor(settings, catalog: Catalog):
    rules = RuleExtractor(catalog, today_fn=settings.today)
    if settings.llm_backend == "ollama":
        return LLMExtractor(catalog, rules, OllamaClient(settings.ollama_url, settings.ollama_model, settings.llm_timeout_s))
    if settings.llm_backend == "hf":
        return LLMExtractor(catalog, rules, HuggingFaceClient(settings.hf_model))
    return rules
