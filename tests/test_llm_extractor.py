"""LLM extractor tests with a fake model (no network needed)."""
import pytest

from conftest import TODAY
from pca.config import Settings
from pca.nlu.llm import LLMExtractor
from pca.nlu.rules import RuleExtractor
from pca.services.catalog import Catalog


class FakeClient:
    name = "fake-llm"

    def __init__(self, response=None, error=None):
        self.response, self.error = response, error

    def complete_json(self, system, user, schema):
        if self.error:
            raise self.error
        return self.response


def make(client):
    cat = Catalog(Settings().data_dir)
    return LLMExtractor(cat, RuleExtractor(cat, today_fn=lambda: TODAY), client)


def test_hallucinated_ids_are_dropped():
    ex = make(FakeClient({"intent": "provide_info", "visit_id": "V99999", "patient_id": "P1001",
                          "is_correction": False})).extract("the nurse was rude to me")
    assert ex.visit_id is None and ex.patient_id is None
    assert any("dropped_ungrounded" in n for n in ex.notes)


def test_llm_classification_used_and_dates_reparsed():
    ex = make(FakeClient({"intent": "provide_info", "category": "staff_behaviour", "department": "Cardiology",
                          "date_text": "last tuesday", "description": "nurse was dismissive",
                          "is_correction": False})).extract("the cardiology nurse was dismissive last tuesday")
    assert ex.category == "staff_behaviour" and ex.department == "cardiology"
    assert ex.visit_date.isoformat() == "2026-12-08"


def test_invalid_enum_from_model_is_ignored():
    ex = make(FakeClient({"intent": "provide_info", "category": "made_up_category", "department": "Mars clinic",
                          "is_correction": False})).extract("something happened")
    assert ex.category is None and ex.department is None


@pytest.mark.parametrize("error", [ConnectionError("ollama down"), ValueError("bad json")])
def test_fallback_to_rules_when_model_fails(error):
    ex = make(FakeClient(error=error)).extract("I'm P1002, overcharged at pharmacy on Monday")
    assert ex.patient_id == "P1002" and ex.category == "billing"
    assert any("llm_fallback" in n for n in ex.notes)


def test_model_cannot_override_emergency():
    ex = make(FakeClient({"intent": "provide_info", "is_correction": False})).extract("I can't breathe")
    assert ex.intent == "emergency"


def test_model_cannot_turn_list_choice_into_restart():
    ex = make(FakeClient({"intent": "restart", "is_correction": False})).extract("2", "visit_choice")
    assert ex.intent == "provide_info" and ex.choice_index == 2


def test_model_cannot_turn_contact_answer_into_help():
    ex = make(FakeClient({"intent": "help", "contact_method": "phone", "is_correction": False})).extract(
        "phone", "contact_method")
    assert ex.intent == "provide_info" and ex.contact_method == "phone"


def test_model_can_still_flag_out_of_scope():
    ex = make(FakeClient({"intent": "out_of_scope", "is_correction": False})).extract(
        "which painkiller is best for a migraine")
    assert ex.intent == "out_of_scope"
