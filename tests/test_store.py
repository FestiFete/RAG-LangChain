from rag_app.store import candidate_numbers, normalize_article_number, sort_by_alinea

from conftest import make_doc


def test_normalize_article_number():
    assert normalize_article_number(" Premier ") == "1"
    assert normalize_article_number("1er") == "1"
    assert normalize_article_number("34 - 1") == "34-1"


def test_alinea_references_fall_back_to_the_article():
    assert candidate_numbers("49-3") == ["49-3", "49"]
    assert candidate_numbers("49.3") == ["49.3", "49"]
    assert candidate_numbers("34-1") == ["34-1", "34"]  # « 34-1 » existe : trouvé au premier essai
    assert candidate_numbers("89") == ["89"]


def test_chunks_are_sorted_by_alinea():
    docs = [make_doc("7", 3, "8-11"), make_doc("7", 3, "1-7")]
    assert [d.metadata["alineas"] for d in sort_by_alinea(docs)] == ["1-7", "8-11"]
