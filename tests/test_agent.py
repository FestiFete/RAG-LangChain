import pytest

from rag_app.agent import ask, build_agent, first_tool_call, validate_question

from conftest import FakeChatModel, FakeStore, make_doc


@pytest.mark.parametrize("question, tool, args", [
    ("Que permet l'article 49 alinéa 3 ?", "get_article", {"number": "49"}),
    ("Que dit le 49.3 ?", "get_article", {"number": "49"}),
    ("Que dit l'article premier ?", "get_article", {"number": "premier"}),
    ("Que prévoit l'article 34-1 ?", "get_article", {"number": "34-1"}),
    ("Le mandat dure-t-il 5.5 ans ?", "search_constitution", {"query": "Le mandat dure-t-il 5.5 ans ?"}),
    ("Qui autorise la déclaration de guerre ?", "search_constitution", {"query": "Qui autorise la déclaration de guerre ?"}),
])
def test_first_tool_call_routes_article_references(question, tool, args):
    call = first_tool_call(question)
    assert (call["name"], call["args"]) == (tool, args)


def test_question_limits(settings):
    assert validate_question("  Qui vote la loi ?  ", settings) == "Qui vote la loi ?"
    with pytest.raises(ValueError):
        validate_question("   ", settings)
    with pytest.raises(ValueError):
        validate_question("x" * (settings.max_question_chars + 1), settings)


def test_agent_end_to_end_with_fakes(settings):
    store = FakeStore({"49": [make_doc("49", 16, "1-4", "[alinéa 3] Le Premier ministre peut…")]})
    graph = build_agent(FakeChatModel(), store, settings)
    result = ask(graph, "Que dit le 49.3 ?", settings)
    assert store.calls == [("get_article", "49")]          # premier appel imposé : le bon outil
    assert [d.metadata["article"] for d in result.documents] == ["49"]
    assert result.tool_calls == ["get_article({'number': '49'})"]
    assert result.answer == "Réponse de test (page 16)."
