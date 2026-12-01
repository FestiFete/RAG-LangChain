"""Mesure de la recherche (scripts/evaluate_retrieval.py) : le calcul des rangs et des indicateurs, sans AWS."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_retrieval.py"
_spec = importlib.util.spec_from_file_location("evaluate_retrieval", SCRIPT)
er = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(er)

C, CHARTE = "Constitution de 1958", "Charte de l'environnement"


def p(article, texte=C):
    return {"texte": texte, "article": article}


def test_rank_is_the_first_passage_of_an_expected_article_of_the_constitution():
    assert er.first_hit_rank([p("11"), p("12"), p("12")], ["12"]) == 2
    assert er.first_hit_rank([p("7"), p("8")], ["8", "7"]) == 1  # plusieurs articles acceptés


def test_same_number_in_another_text_is_not_a_hit():
    assert er.first_hit_rank([p("1", CHARTE), p("1")], ["1"]) == 2
    assert er.first_hit_rank([p("1", CHARTE)], ["1"]) is None


def test_article_numbers_are_compared_as_text():
    assert er.first_hit_rank([{"texte": C, "article": 89}], ["89"]) == 1


def test_summary_separates_what_a_reranker_could_recover_from_what_is_missing():
    r = er.summarize(["a", "b", "c", "d"], ranks_k=[1, 3, None, None], ranks_deep=[1, 3, 9, None], k=4)
    assert (r.n, r.hit1, r.hitk) == (4, 1, 2)
    assert r.mrr == (1 + 1 / 3) / 4
    assert r.recoverable == ["c"]  # hors des 4 premiers, mais au rang 9 : un reranker pourrait le remonter
    assert r.missing == ["d"]  # absent des 20 premiers : aucun reranker n'y peut rien
