"""Traçage LangFuse SANS contenu : vérifié hors ligne, sans réseau ni compte LangFuse."""

import json

import pytest

# Groupe « langfuse » : incompatible avec « runtime », installé par défaut (ADR-0085). La CI les rejoue à part :
#   uv run --no-default-groups --group dev --group langfuse pytest tests/test_tracing.py
pytest.importorskip("langfuse")

from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

from rag_app import tracing  # noqa: E402
from rag_app.agent import ask, build_agent, local_tools  # noqa: E402
from rag_app.config import Settings  # noqa: E402

from conftest import FakeChatModel, FakeStore, make_doc  # noqa: E402

MARKER = "texte-confidentiel-du-visiteur"


def test_redact_replaces_any_content():
    assert tracing.redact("Qui vote la loi ?") == tracing.REDACTED
    assert tracing.redact({"messages": ["…"]}) == tracing.REDACTED
    assert tracing.redact(None) is None


def test_disabled_by_default():
    assert tracing.build_tracer(Settings(_env_file=None)) is None


def test_misconfiguration_disables_tracing_without_breaking(monkeypatch, caplog):
    def unreachable(name, settings):
        raise RuntimeError("SSM inaccessible")
    monkeypatch.setattr(tracing, "read_secure_parameter", unreachable)
    settings = Settings(_env_file=None, langfuse_enabled=True, langfuse_public_key_parameter="/x/public",
                        langfuse_secret_key_parameter="/x/secret")
    with caplog.at_level("WARNING", logger="rag_app"):
        assert tracing.build_tracer(settings) is None
    assert any(r.getMessage() == "tracing_disabled" for r in caplog.records)


@pytest.fixture
def exported_spans():
    """Un vrai client LangFuse, mais un exportateur EN MÉMOIRE : on lit ce qui serait envoyé."""
    exporter = InMemorySpanExporter()
    settings = Settings(_env_file=None, langfuse_enabled=True, langfuse_public_key="pk-lf-test",
                        langfuse_secret_key="sk-lf-test", langfuse_base_url="http://127.0.0.1:9",
                        langfuse_environment="test")
    tracer = tracing.build_tracer(settings, span_exporter=exporter)
    assert tracer is not None
    store = FakeStore({"35": [make_doc("35", 12, "1-4", f"Le Parlement autorise la guerre. {MARKER}")]})
    graph = build_agent(FakeChatModel(reply=f"Le Parlement (page 12). {MARKER}"), local_tools(store, settings), settings)
    ask(graph, f"Qui déclare la guerre ? {MARKER}", settings, tracer.config())
    tracer.flush()
    return exporter.get_finished_spans()


def test_trace_keeps_structure_but_no_content(exported_spans):
    assert exported_spans, "aucune trace produite"
    dump = json.dumps([{"name": s.name, "attributes": dict(s.attributes or {})} for s in exported_spans],
                      ensure_ascii=False, default=str)
    assert MARKER not in dump  # ni la question, ni les extraits, ni la réponse
    assert tracing.REDACTED in dump  # le contenu a bien été masqué (et non simplement absent)
    names = {s.name for s in exported_spans}
    assert "search_constitution" in names  # la structure (outils appelés) reste visible
