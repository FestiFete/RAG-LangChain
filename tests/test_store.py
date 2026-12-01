from conftest import make_doc

from rag_app.store import candidate_numbers, normalize_article_number, sort_by_alinea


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


def test_vector_ids_are_deterministic_and_readable():
    from rag_app.store import vector_id
    doc = make_doc("49", 16, "1-4")
    assert vector_id(doc) == "constitution-de-1958--article-49--alineas-1-4"
    assert vector_id(doc) == vector_id(make_doc("49", 16, "1-4"))  # même chunk → même identifiant


def test_article_filter_uses_native_s3_vectors_syntax():
    from rag_app.store import article_filter
    assert article_filter("49") == {"$and": [{"article": {"$eq": "49"}}, {"texte": {"$eq": "Constitution de 1958"}}]}
