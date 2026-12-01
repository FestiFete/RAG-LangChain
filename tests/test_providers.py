"""Profils d'inférence d'application (C1b, ADR-0094) : l'ARN ne dit pas quel modèle il sert."""

import pytest

from rag_app.config import Settings
from rag_app.providers import application_profile, build_chat_model

ARN = "arn:aws:bedrock:eu-west-3:123456789012:application-inference-profile/abcd1234efgh"
BASE = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"


def bedrock(**overrides) -> Settings:
    return Settings(_env_file=None, model_provider="bedrock", aws_region="eu-west-3", **overrides)


def test_a_profile_id_needs_nothing_more():
    assert application_profile(bedrock(llm_model=BASE)) == {}


def test_an_arn_without_its_base_model_is_refused():
    with pytest.raises(ValueError, match="RAG_LLM_BASE_MODEL"):
        application_profile(bedrock(llm_model=ARN))


def test_an_arn_is_built_with_the_base_model_and_its_provider(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")  # aucun appel réseau : le client est seulement construit
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    llm = build_chat_model(bedrock(llm_model=ARN, llm_base_model=BASE))
    assert (llm.model_id, llm.base_model_id, llm.provider) == (ARN, BASE, "anthropic")
