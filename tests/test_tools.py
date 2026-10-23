"""Outils hors de l'agent (P8.1) : doublures des clients S3 Vectors et Bedrock, aucun appel réseau."""

import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from rag_tools import handler as tools_handler
from rag_tools.tools import (InvalidArguments, KEYS_TTL_S, Tools, VectorIndex, article_keys,
                             normalize, validate_number)

KEYS = [
    "constitution-de-1958--article-49--alineas-5-6",
    "constitution-de-1958--article-49--alineas-1-4",
    "constitution-de-1958--article-4--alineas-1-3",
    "constitution-de-1958--article-34-1--alineas-1-2",
    "constitution-de-1958--article-1--alineas-1-2",
    "charte-de-l-environnement-de-2004--article-1--alineas-1",
]


def metadata(key: str) -> dict:
    article = key.split("--article-")[1].split("--")[0]
    return {"_page_content": f"texte de {key}", "texte": "Constitution de 1958", "article": article,
            "alineas": key.rsplit("--alineas-", 1)[1], "page": 10, "pages": "10"}


class FakeS3Vectors:
    def __init__(self, keys=KEYS, page_size=2):
        self.keys, self.page_size, self.calls = keys, page_size, []

    def list_vectors(self, **kwargs):
        self.calls.append(("list_vectors", kwargs))
        start = int(kwargs.get("nextToken", 0))
        page = {"vectors": [{"key": k} for k in self.keys[start:start + self.page_size]]}
        if start + self.page_size < len(self.keys):
            page["nextToken"] = str(start + self.page_size)
        return page

    def get_vectors(self, **kwargs):
        self.calls.append(("get_vectors", kwargs))
        return {"vectors": [{"key": k, "metadata": metadata(k)} for k in reversed(kwargs["keys"])]}  # ordre quelconque

    def query_vectors(self, **kwargs):
        self.calls.append(("query_vectors", kwargs))
        return {"vectors": [{"key": k, "metadata": metadata(k), "distance": 0.1 * i} for i, k in enumerate(self.keys)]}


class FakeBedrock:
    def __init__(self):
        self.calls = []

    def invoke_model(self, **kwargs):
        self.calls.append(kwargs)
        return {"body": io.BytesIO(json.dumps({"embeddings": {"float": [[3.0, 4.0]]}}).encode())}


@pytest.fixture
def s3v():
    return FakeS3Vectors()


@pytest.fixture
def bedrock():
    return FakeBedrock()


@pytest.fixture
def tools(s3v, bedrock):
    return Tools(s3v, bedrock, VectorIndex("rag-dev-vectors", "constitution-articles"), "eu.cohere.embed-v4:0", k=2)


# --- get_article -------------------------------------------------------------------------------------------
def test_article_keys_does_not_confuse_4_with_49():
    assert article_keys(KEYS, "4") == ["constitution-de-1958--article-4--alineas-1-3"]


def test_article_keys_sorted_by_alinea():
    assert article_keys(KEYS, "49") == ["constitution-de-1958--article-49--alineas-1-4",
                                        "constitution-de-1958--article-49--alineas-5-6"]


def test_get_article_reads_by_key_without_bedrock(tools, s3v, bedrock):
    result = tools.get_article("49")
    assert [p["alineas"] for p in result["passages"]] == ["1-4", "5-6"]  # dans l'ordre, malgré GetVectors
    assert bedrock.calls == []  # aucun embedding : get_article fonctionne même Bedrock suspendu
    get = [kw for name, kw in s3v.calls if name == "get_vectors"][0]
    assert get["returnData"] is False and get["returnMetadata"] is True


def test_get_article_49_3_falls_back_to_49(tools):
    assert [p["article"] for p in tools.get_article("49.3")["passages"]] == ["49", "49"]


def test_get_article_real_sub_article_found_first(tools):
    assert [p["article"] for p in tools.get_article("34-1")["passages"]] == ["34-1"]


def test_get_article_premier_is_constitution_not_charte(tools):
    passages = tools.get_article("premier")["passages"]
    assert [p["texte"] for p in passages] == ["Constitution de 1958"]


def test_get_article_unknown_tells_agent_what_to_do(tools):
    result = tools.get_article("999")
    assert result["passages"] == [] and "search_constitution" in result["message"]


@pytest.mark.parametrize("number", ["", "abc", "49; DROP", "1" * 30, 49, None])
def test_invalid_numbers_are_refused(number):
    with pytest.raises(InvalidArguments):
        validate_number(number)


def test_keys_are_listed_once_then_cached_until_ttl(s3v, bedrock):
    now = [0.0]
    tools = Tools(s3v, bedrock, VectorIndex("b", "i"), "m", clock=lambda: now[0])
    tools.get_article("49")
    tools.get_article("1")
    pages = len([c for c in s3v.calls if c[0] == "list_vectors"])
    assert pages == 3  # 6 clés, pages de 2 : une seule liste complète pour deux appels
    now[0] = KEYS_TTL_S + 1
    tools.get_article("1")
    assert len([c for c in s3v.calls if c[0] == "list_vectors"]) == 2 * pages  # liste rafraîchie après le délai


# --- search_constitution -----------------------------------------------------------------------------------
def test_search_embeds_like_ingestion_and_keeps_k(tools, s3v, bedrock):
    result = tools.search_constitution("qui vote\nles lois ?")
    body = json.loads(bedrock.calls[0]["body"])
    assert body == {"input_type": "search_query", "texts": ["qui vote les lois ?"]}  # comme BedrockEmbeddings
    query = [kw for name, kw in s3v.calls if name == "query_vectors"][0]
    assert query["queryVector"] == {"float32": [0.6, 0.8]}  # norme 1, comme à l'ingestion
    assert query["topK"] == 4  # k=2, suréchantillonné ×2
    assert len(result["passages"]) == 2 and "distance" in result["passages"][0]


def test_normalize_gives_unit_vector():
    assert normalize([3.0, 4.0]) == [0.6, 0.8]


@pytest.mark.parametrize("query", ["", "   ", "x" * 501, None])
def test_invalid_queries_are_refused(tools, query):
    with pytest.raises(InvalidArguments):
        tools.search_constitution(query)


# --- handler : format d'une cible Lambda de la Gateway -----------------------------------------------------
def context(tool: str | None):
    custom = {"bedrockAgentCoreToolName": tool} if tool else None
    return SimpleNamespace(client_context=SimpleNamespace(custom=custom))


@pytest.fixture
def handler(monkeypatch, tools):
    monkeypatch.setattr(tools_handler, "_tools", tools)
    return tools_handler.handler


def test_handler_strips_target_prefix(handler):
    assert [p["article"] for p in handler({"number": "1"}, context("rag-tools___get_article"))["passages"]] == ["1"]


def test_handler_unknown_tool(handler):
    assert "Outil inconnu" in handler({}, context("rag-tools___delete_everything"))["error"]
    assert "Outil inconnu" in handler({}, SimpleNamespace(client_context=None))["error"]


def test_handler_returns_invalid_arguments_to_agent(handler):
    assert "invalide" in handler({"number": "abc"}, context("t___get_article"))["error"]


def test_handler_lets_upstream_errors_raise(handler, tools, monkeypatch):
    def boom(**kwargs):
        raise RuntimeError("S3 Vectors indisponible")

    monkeypatch.setattr(tools._s3v, "query_vectors", boom)
    with pytest.raises(RuntimeError):
        handler({"query": "qui vote les lois"}, context("t___search_constitution"))


# La description des outils vit dans un JSON que Terraform lit pour la Gateway (P8.2) : une seule source.
TOOL_SCHEMAS = json.loads((Path(__file__).parents[1] / "src" / "rag_tools" / "tool_schemas.json").read_text())


def test_schemas_match_handler_arguments():
    assert {s["name"]: s["inputSchema"]["required"] for s in TOOL_SCHEMAS} == {
        "search_constitution": ["query"], "get_article": ["number"]}


def test_schemas_fit_the_gateway_inline_format():
    """Terraform traduit chaque propriété en bloc « property » : seulement name, type, description, required."""
    for schema in TOOL_SCHEMAS:
        assert set(schema) == {"name", "description", "inputSchema"}
        assert schema["inputSchema"]["type"] == "object"
        for prop in schema["inputSchema"]["properties"].values():
            assert set(prop) <= {"type", "description"} and prop["type"] == "string"


# La politique Cedar de get_article (P8.4) autorise une LISTE d'articles, tirée de l'index par scripts/list_articles.py.
ARTICLES = json.loads((Path(__file__).parents[1] / "infra" / "layers" / "gateway" / "policies" / "articles.json").read_text())


def test_policy_articles_are_numbers_the_lambda_accepts():
    """Un numéro autorisé par Cedar mais refusé par la Lambda serait une incohérence ; l'inverse est voulu (« 1er »)."""
    assert ARTICLES and all(validate_number(n) == n for n in ARTICLES)


def test_policy_articles_are_unique_and_include_the_usual_ones():
    assert len(ARTICLES) == len(set(ARTICLES))
    assert {"1", "16", "34-1", "49", "88-7", "89"} <= set(ARTICLES)
    assert not {"78", "86", "49-3"} & set(ARTICLES)  # abrogés, ou un alinéa et non un article
