from rag_app.config import Settings


def test_defaults_are_local(settings):
    assert (settings.model_provider, settings.vector_store, settings.max_output_tokens) == ("ollama", "chroma", 800)


def test_environment_variables_override_defaults(monkeypatch):
    monkeypatch.setenv("RAG_MODEL_PROVIDER", "bedrock")
    monkeypatch.setenv("RAG_LLM_MODEL", "eu.anthropic.claude-haiku-5-5")
    s = Settings(_env_file=None)
    assert (s.model_provider, s.llm_model) == ("bedrock", "eu.anthropic.claude-haiku-5-5")
