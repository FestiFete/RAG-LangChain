"""Classement des erreurs (ADR-0064) : chaque cause produit la bonne réponse, sans réseau."""

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from rag_app.config import Settings
from rag_app.errors import classify_upstream
from rag_app.providers import aws_client_config


def client_error(code: str, message: str = "") -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": message}}, "Converse")


@pytest.mark.parametrize("error, reason, retry_after", [
    (client_error("ThrottlingException"), "throttled", 60),
    (client_error("ServiceUnavailableException"), "unavailable", 30),
    (client_error("ModelTimeoutException"), "unavailable", 30),
    (client_error("AccessDeniedException"), "paused", 3600),  # coupe-circuit budgétaire (ADR-0054)
    (client_error("ValidationException", "Error 002: Access to Bedrock models is not allowed for this account"),
     "paused", 3600),  # accès suspendu par AWS (constaté en octobre 2026)
    (ReadTimeoutError(endpoint_url="https://bedrock-runtime"), "timeout", 10),
])
def test_upstream_errors_are_classified(error, reason, retry_after):
    unavailable = classify_upstream(error)
    assert unavailable.reason == reason and unavailable.retry_after == retry_after


def test_wrapped_upstream_error_is_found():
    """LangChain enveloppe parfois l'erreur du SDK : la cause est retrouvée."""
    try:
        try:
            raise client_error("ThrottlingException")
        except ClientError as cause:
            raise RuntimeError("Error raised by inference endpoint") from cause
    except RuntimeError as wrapped:
        assert classify_upstream(wrapped).reason == "throttled"


@pytest.mark.parametrize("error", [RuntimeError("bogue"), client_error("ValidationException", "malformed input")])
def test_internal_defects_are_not_classified(error):
    assert classify_upstream(error) is None


def test_aws_client_config_is_explicit_and_bounded():
    config = aws_client_config(Settings(_env_file=None))
    assert (config.connect_timeout, config.read_timeout) == (3, 10)
    assert config.retries == {"mode": "standard", "total_max_attempts": 2}
