import pytest

from rag_app.agent import REFUSAL, ask, build_agent, first_tool_call, is_refusal, local_tools, validate_question
from rag_app.errors import BadRequest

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
    with pytest.raises(BadRequest):
        validate_question("   ", settings)
    with pytest.raises(BadRequest):
        validate_question("x" * (settings.max_question_chars + 1), settings)


def test_agent_end_to_end_with_fakes(settings):
    store = FakeStore({"49": [make_doc("49", 16, "1-4", "[alinéa 3] Le Premier ministre peut…")]})
    graph = build_agent(FakeChatModel(), local_tools(store, settings), settings)
    result = ask(graph, "Que dit le 49.3 ?", settings)
    assert store.calls == [("get_article", "49")]          # premier appel imposé : le bon outil
    assert [d.metadata["article"] for d in result.documents] == ["49"]
    assert result.tool_calls == ["get_article({'number': '49'})"]
    assert result.answer == "Réponse de test (page 16)."


@pytest.mark.parametrize("reply", [
    REFUSAL + "\n\nJe suis un assistant spécialisé dans la Constitution : votre question porte sur la cuisine.",
    f"« {REFUSAL} »",
])
def test_refusal_is_normalized_and_has_no_sources(settings, reply):
    store = FakeStore({"67": [make_doc("67", 20, "1-3")]})
    graph = build_agent(FakeChatModel(reply=reply), local_tools(store, settings), settings)
    result = ask(graph, "Quelle est la recette de la tarte tatin ?", settings)
    assert store.calls  # les outils ont bien été consultés…
    assert result.refused and result.answer == REFUSAL
    assert result.documents == []  # …mais leurs extraits ne sont pas présentés comme sources


def test_refusal_followed_by_sourced_correction_is_kept(settings):
    """Question piège (« pourquoi sept ans ? ») : la correction sourcée qui suit le refus est utile."""
    reply = REFUSAL + "\n\nLe Président est élu pour **cinq ans** (article 6), non sept ans."
    graph = build_agent(FakeChatModel(reply=reply), local_tools(FakeStore({"6": [make_doc("6", 3, "1-2")]}), settings), settings)
    result = ask(graph, "Pourquoi le mandat du Président est-il de sept ans ?", settings)
    assert not result.refused and result.answer == reply and result.documents


@pytest.mark.parametrize("text, expected", [
    (REFUSAL, True),
    (REFUSAL + " Je ne traite que la Constitution.", True),
    (REFUSAL + " Voir toutefois l'article 6.", False),
    (REFUSAL + " Le texte (page 3) prévoit cinq ans.", False),
    ("Selon l'article 35 (page 12), le Parlement autorise la guerre.", False),
])
def test_is_refusal(text, expected):
    assert is_refusal(text) is expected


def test_answer_mentioning_refusal_later_is_kept(settings):
    reply = "Le Parlement autorise la guerre (page 12). " + REFUSAL
    graph = build_agent(FakeChatModel(reply=reply), local_tools(FakeStore({"35": [make_doc("35", 12, "1-4")]}), settings), settings)
    result = ask(graph, "Qui déclare la guerre ?", settings)
    assert not result.refused and result.answer == reply and result.documents


def test_parallel_tool_calls_are_capped(settings):
    """PERF-F9 : ToolNode exécute en parallèle les appels d'un même tour ; ask() les borne au plafond configuré."""
    from langchain_core.messages import AIMessage

    from rag_app.agent import ask

    seen = {}

    class Graph:
        def invoke(self, state, config):
            seen.update(config)
            return {"messages": [*state["messages"], AIMessage(content="Réponse (page 16).")]}

    ask(Graph(), "Que dit l'article 49 ?", settings)
    assert seen["max_concurrency"] == settings.max_tool_concurrency == 2
