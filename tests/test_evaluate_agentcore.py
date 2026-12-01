"""Le script d'évaluation AgentCore (P8.9) : ce qui se vérifie sans AWS (complétude des traces, synthèse, seuils)."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "evaluate_agentcore", Path(__file__).resolve().parent.parent / "scripts" / "evaluate_agentcore.py")
evaluate_agentcore = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate_agentcore)

FACT = {"id": "langue", "type": "factuel", "question": "Langue ?", "reference": "Le français.",
        "expected_tools": ["search_constitution"], "expect_refusal": False}
TRAP = {**FACT, "id": "cuisine", "reference": "Je ne sais pas.", "expect_refusal": True}


def test_session_id_is_long_enough_for_the_runtime():
    assert len(evaluate_agentcore.session_id({"id": "a"})) >= 33


def test_session_is_complete_only_with_server_and_agent_spans():
    server, agent = {"name": "POST /invocations"}, {"name": "invoke_agent LangGraph"}
    assert evaluate_agentcore.is_complete([server, agent, {"name": "POST"}])
    assert not evaluate_agentcore.is_complete([server, {"name": "POST"}])  # un lot perdu (constaté)
    assert not evaluate_agentcore.is_complete([agent])


def test_expected_refusal_skips_faithfulness_and_passes_ground_truth():
    fact = dict(evaluate_agentcore.evaluations(FACT, "s", "t"))
    assert fact["Builtin.TrajectoryInOrderMatch"]["expectedTrajectory"] == {"toolNames": ["search_constitution"]}
    assert fact["Builtin.Correctness"]["context"]["spanContext"] == {"sessionId": "s", "traceId": "t"}
    assert "Builtin.Faithfulness" in fact
    assert "Builtin.Faithfulness" not in dict(evaluate_agentcore.evaluations(TRAP, "s", "t"))


REFUSAL = "Je ne sais pas : cette information n'est pas dans la Constitution."


def case(item, answer="Le français (page 2).", status=200, **scores):
    c = evaluate_agentcore.Case(item, "s", status=status, answer=answer)
    c.scores = {f"Builtin.{k}": v for k, v in scores.items()}
    return c


def test_summary_counts_refusals_against_expectation_and_errors():
    cases = [
        case(FACT, TrajectoryInOrderMatch=1.0, Correctness=1.0, Faithfulness=1.0),
        case(TRAP, "La tarte tatin se fait avec des pommes.", TrajectoryInOrderMatch=1.0, Correctness=0.5),  # aurait dû refuser
        case(FACT, status=503),
        case(FACT, TrajectoryInOrderMatch="SpanStatusErrorException"),
        case(TRAP, REFUSAL),
    ]
    summary = evaluate_agentcore.summarize(cases)
    assert summary["trajectoire"] == 1.0
    assert summary["exactitude"] == 0.75
    assert summary["refus"] == 0.75  # 3 réponses justes sur 4 (la 503 ne compte pas)
    assert summary["erreurs"] == 2


def test_gate_and_cost():
    good = {"trajectoire": 1.0, "exactitude": 0.9, "fidelite": 0.98, "refus": 1.0, "erreurs": 0}  # mesure B3, à peu près
    assert evaluate_agentcore.gate(good)
    assert evaluate_agentcore.gate({**good, "exactitude": 0.85, "fidelite": 0.90})  # seuils pile : accepté
    assert not evaluate_agentcore.gate({**good, "erreurs": 1})
    assert not evaluate_agentcore.gate({**good, "exactitude": 0.84})
    assert not evaluate_agentcore.gate({**good, "fidelite": 0.89})
    assert not evaluate_agentcore.gate({**good, "refus": 13 / 14})  # un seul refus manqué bloque
    assert evaluate_agentcore.cost_usd({"input": 1_000_000, "output": 100_000}) == pytest.approx(3.60)


# --- Traces manquantes : la question est reposée une fois ----------------------------------------------------
COMPLETE = [{"name": "POST /invocations"}, {"name": "invoke_agent LangGraph"}]


def test_complete_traces_are_used_as_they_are():
    case = evaluate_agentcore.Case(FACT, "s1")
    asked = []
    spans = evaluate_agentcore.traced_session(case, lambda q, s: asked.append(s), lambda s: COMPLETE)
    assert spans == COMPLETE and asked == [] and case.session_id == "s1"


def test_a_session_without_traces_is_asked_again_and_the_new_answer_is_judged():
    case = evaluate_agentcore.Case(FACT, "s1", status=200, answer="ancienne")
    spans = evaluate_agentcore.traced_session(
        case, lambda q, s: (200, {"answer": "nouvelle"}), lambda s: [] if s == "s1" else COMPLETE)
    assert spans == COMPLETE and case.session_id != "s1" and case.answer == "nouvelle"


def test_a_second_failure_leaves_the_session_unjudged():
    case = evaluate_agentcore.Case(FACT, "s1", status=200, answer="ancienne")
    spans = evaluate_agentcore.traced_session(case, lambda q, s: (200, {"answer": "nouvelle"}), lambda s: [])
    assert not evaluate_agentcore.is_complete(spans) and case.session_id == "s1" and case.answer == "ancienne"
