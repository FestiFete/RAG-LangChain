"""Les extraits enrichis (E2, ADR-0101) : contexte pour le vecteur, texte exact pour l'agent. Sans AWS."""

from types import SimpleNamespace

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage

from rag_app import contexts, ingest
from rag_app.config import Settings
from rag_app.store import vector_id


def chunk(article: str, text: str) -> Document:
    return Document(page_content=text, metadata={"source": "data/constitution.pdf", "texte": "Constitution de 1958",
                                                 "titre": "Titre II", "article": article, "alineas": "1",
                                                 "page": 4, "pages": "4"})


ART9 = chunk("9", "ARTICLE 9 [alinéa 1] Le Président de la République préside le conseil des ministres.")
ART21 = chunk("21", "ARTICLE 21 [alinéa 1] Le Premier ministre dirige l'action du Gouvernement.")


class FakeLLM:
    def __init__(self):
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return AIMessage(content="  Qui dirige les réunions du gouvernement ?  ")


class FakeStore:
    def __init__(self):
        self.client = SimpleNamespace(calls=[], put_vectors=lambda **kw: self.client.calls.append(kw))
        self.embedded = []
        self.embeddings = SimpleNamespace(embed_documents=self.embed)

    def embed(self, texts):
        self.embedded += texts
        return [[0.1, 0.2] for _ in texts]


def settings(tmp_path, data: dict) -> Settings:
    path = tmp_path / "contexts.json"
    contexts.save(str(path), data)
    return Settings(chunk_contexts=str(path), vector_store="s3vectors", s3_vector_bucket="b", s3_vector_index="i")


def test_only_missing_contexts_are_generated_and_trimmed():
    llm = FakeLLM()
    result = contexts.generate([ART9, ART21], llm, {vector_id(ART21): "déjà là"})
    assert result == {vector_id(ART21): "déjà là", vector_id(ART9): "Qui dirige les réunions du gouvernement ?"}
    assert len(llm.prompts) == 1 and "préside le conseil des ministres" in llm.prompts[0]


def test_the_vector_is_computed_on_context_then_exact_text():
    text = contexts.embedding_text(ART9, {vector_id(ART9): "Réunions du gouvernement."})
    assert text == "Réunions du gouvernement.\n\n" + ART9.page_content


def test_saved_contexts_are_sorted_for_readable_diffs(tmp_path):
    path = tmp_path / "c.json"
    contexts.save(str(path), {"b": "2", "a": "1"})
    assert list(contexts.load(str(path))) == ["a", "b"]
    assert contexts.load(str(tmp_path / "absent.json")) == {}


def test_enriched_ingestion_embeds_context_but_stores_the_exact_text(tmp_path):
    store = FakeStore()
    cfg = settings(tmp_path, {vector_id(ART9): "Réunions du gouvernement."})
    ingest.put_enriched(store, cfg, [ART9], [vector_id(ART9)])
    assert store.embedded == ["Réunions du gouvernement.\n\n" + ART9.page_content]
    (call,) = store.client.calls
    (record,) = call["vectors"]
    assert call["vectorBucketName"] == "b" and call["indexName"] == "i" and record["key"] == vector_id(ART9)
    assert record["metadata"]["_page_content"] == ART9.page_content  # ce que l'agent lira : la loi, rien d'autre
    assert record["metadata"]["article"] == "9" and "Réunions" not in str(record["metadata"])


def test_a_missing_context_stops_before_writing_anything(tmp_path):
    store = FakeStore()
    cfg = settings(tmp_path, {vector_id(ART9): "Réunions du gouvernement."})
    with pytest.raises(ValueError, match="sans contexte"):
        ingest.put_enriched(store, cfg, [ART9, ART21], [vector_id(ART9), vector_id(ART21)])
    assert store.embedded == [] and store.client.calls == []


def test_contexts_are_refused_with_chroma(monkeypatch):
    monkeypatch.setattr(ingest, "load_articles", lambda path: [ART9])
    with pytest.raises(ValueError, match="s3vectors"):
        ingest.ingest(Settings(chunk_contexts="data/chunk_contexts.json", vector_store="chroma"))
