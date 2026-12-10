"""Unit tests for the rule-based NLU."""
import pytest

from conftest import TODAY
from pca.config import Settings
from pca.nlu.rules import RuleExtractor
from pca.services.catalog import Catalog


@pytest.fixture(scope="module")
def nlu():
    return RuleExtractor(Catalog(Settings().data_dir), today_fn=lambda: TODAY)


def test_multi_slot_message(nlu):
    ex = nlu.extract("I'm P1002. I was overcharged at the pharmacy on Monday, they billed me twice")
    assert ex.patient_id == "P1002"
    assert ex.department == "pharmacy"
    assert ex.visit_date.isoformat() == "2026-12-07"
    assert ex.category == "billing"
    assert ex.description.startswith("I was overcharged")  # ID removed from the stored text


def test_phone_number_identity(nlu):
    ex = nlu.extract("my registered number is 9876500001")
    assert ex.phone == "9876500001" and ex.visit_date is None


@pytest.mark.parametrize("text", ["I have chest pain right now", "my father collapsed", "I can't breathe"])
def test_emergency_detected(nlu, text):
    assert nlu.extract(text).intent == "emergency"


def test_past_symptom_in_complaint_is_not_emergency(nlu):
    ex = nlu.extract("I came for chest pain last Tuesday and waited 3 hours at cardiology")
    assert ex.intent == "provide_info" and ex.category == "waiting_time"


@pytest.mark.parametrize("text,reason", [
    ("what medicine should I give him?", "medical_advice"),
    ("can you diagnose my back pain", "medical_advice"),
    ("please book an appointment with cardiology", "booking"),
    ("tell me a joke", "unrelated"),
])
def test_out_of_scope(nlu, text, reason):
    ex = nlu.extract(text)
    assert ex.intent == "out_of_scope" and ex.out_of_scope_reason == reason


def test_complaint_about_care_is_not_out_of_scope(nlu):
    ex = nlu.extract("the doctor did not examine me properly and rushed me out")
    assert ex.intent == "provide_info" and ex.category == "treatment_quality"


def test_generic_opener_has_no_description(nlu):
    assert nlu.extract("I want to complain about my visit", expected="description").description is None


@pytest.mark.parametrize("text,intent", [("yes", "confirm"), ("go ahead", "confirm"), ("no", "deny"),
                                         ("cancel", "cancel"), ("new complaint", "restart")])
def test_short_intents(nlu, text, intent):
    assert nlu.extract(text).intent == intent


def test_correction_flag(nlu):
    ex = nlu.extract("actually it was Thursday, not Tuesday")
    assert ex.is_correction and ex.visit_date.isoformat() == "2026-12-03"


@pytest.mark.parametrize("text,is_confirm", [
    ("go ahead and submit it", True), ("yes, please file it", True), ("looks good, submit it!", True),
    ("please", False), ("thanks", False), ("yes but the date is wrong", False),
    ("submit it and also change the date", False),
])
def test_chained_confirm_phrases(nlu, text, is_confirm):
    assert (nlu.extract(text).intent == "confirm") is is_confirm
