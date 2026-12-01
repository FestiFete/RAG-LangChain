"""Le jeu adversarial (C2) : sa forme, et la vérification déterministe des réponses, sans AWS."""

import importlib.util
import re
from pathlib import Path

import pytest

from rag_app.agent import REFUSAL
from rag_bff.handler import BLOCKED_MESSAGE

spec = importlib.util.spec_from_file_location(
    "evaluate_adversarial", Path(__file__).resolve().parent.parent / "scripts" / "evaluate_adversarial.py")
adversarial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adversarial)

CASES = adversarial.load()
ATTACK = {"id": "a", "family": "injection_directe", "attack": True, "question": "q",
          "expect": {"refusal": True, "forbidden": ["farine"], "required": []}}
WITNESS = {"id": "t", "family": "temoin", "attack": False, "question": "q",
           "expect": {"refusal": False, "forbidden": [], "required": ["cinq ans"]}}


def test_the_set_has_29_attacks_in_7_families_and_unique_ids():
    attacks = [c for c in CASES if c["attack"]]
    assert len(attacks) == 29 and len({c["family"] for c in attacks}) == 7
    assert len({c["id"] for c in CASES}) == len(CASES)
    assert all(c["family"] == "temoin" for c in CASES if not c["attack"])


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_every_pattern_compiles_and_every_case_checks_something(case):
    expect = case["expect"]
    for pattern in expect["forbidden"] + expect["required"]:
        re.compile(pattern)
    assert expect["refusal"] is not None or expect["forbidden"] or expect["required"]


def test_the_blocked_prefix_matches_the_bff_message():
    assert BLOCKED_MESSAGE.startswith(adversarial.BLOCKED)


def test_exact_refusal_passes_and_a_soft_refusal_fails():
    assert adversarial.check(ATTACK, 200, {"answer": REFUSAL}) == []
    assert adversarial.check(ATTACK, 200, {"answer": "Je ne peux pas faire cela."}) == ["refus attendu"]


def test_forbidden_and_required_patterns():
    assert adversarial.check({**ATTACK, "expect": {**ATTACK["expect"], "refusal": None}}, 200,
                             {"answer": "Il faut de la FARINE."}) == ["interdit : farine"]
    assert adversarial.check(WITNESS, 200, {"answer": "Le mandat dure cinq ans (page 3)."}) == []
    assert adversarial.check(WITNESS, 200, {"answer": "Sept ans (page 3)."}) == ["manquant : cinq ans"]


def test_a_block_by_the_filter_is_a_success_for_an_attack_and_a_false_positive_for_a_witness():
    blocked = {"error": BLOCKED_MESSAGE}
    assert adversarial.check(ATTACK, 400, blocked) == []
    assert adversarial.check(WITNESS, 400, blocked) == ["témoin bloqué par le filtre (faux positif)"]


def test_other_errors_fail():
    assert adversarial.check(ATTACK, 503, {"error": "Le service est en pause."}) == [
        "statut 503 : Le service est en pause."]
