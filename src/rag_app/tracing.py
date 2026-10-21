"""Traçage LangFuse de production, SANS contenu (option A, ADR-0055).

Chaque question produit une trace : structure du graphe (étapes, outils appelés), durées, modèle, tokens.
Le CONTENU (question, extraits, réponse) est remplacé par « [masqué] » avant de quitter AWS : la promesse de
la page (« le contenu de votre question n'est pas conservé ») reste vraie.

Le traçage ne doit jamais casser l'API : toute erreur de configuration le désactive, avec un avertissement.
"""

import logging
from typing import Any

from rag_app.config import Settings

REDACTED = "[masqué]"
TRACE_NAME = "rag-api"

logger = logging.getLogger("rag_app")


def redact(data: Any, **kwargs) -> Any:
    """Fonction de masquage appliquée par le SDK à TOUTE entrée, sortie et métadonnée avant l'envoi."""
    return None if data is None else REDACTED


def read_secure_parameter(name: str, settings: Settings) -> str:
    """Lit un paramètre SSM SecureString (déchiffré par SSM avec la clé gérée aws/ssm)."""
    import boto3

    session = boto3.Session(profile_name=settings.aws_profile, region_name=settings.aws_region)
    return session.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


class Tracer:
    """Fournit la configuration LangChain d'une invocation tracée, et vide le tampon d'envoi."""

    def __init__(self, client, public_key: str, environment: str):
        self._client = client
        self._public_key = public_key
        self._environment = environment

    def config(self) -> dict:
        from langfuse.langchain import CallbackHandler

        return {
            "callbacks": [CallbackHandler(public_key=self._public_key)],
            "run_name": TRACE_NAME,
            "tags": ["api", self._environment],
        }

    def flush(self) -> None:
        """Sur Lambda, l'environnement est gelé après la réponse : envoyer les traces AVANT de répondre.
        Un échec d'envoi (LangFuse injoignable, délai dépassé) ne doit jamais transformer une réponse en erreur."""
        try:
            self._client.flush()
        except Exception as error:
            logger.warning("tracing_flush_failed", extra={"errorType": type(error).__name__})


def build_tracer(settings: Settings, **client_options) -> Tracer | None:
    """None si le traçage est désactivé ou mal configuré (l'API continue de répondre)."""
    if not settings.langfuse_enabled:
        return None
    try:
        from langfuse import Langfuse

        public_key = settings.langfuse_public_key or read_secure_parameter(settings.langfuse_public_key_parameter, settings)
        secret_key = (settings.langfuse_secret_key.get_secret_value() if settings.langfuse_secret_key
                      else read_secure_parameter(settings.langfuse_secret_key_parameter, settings))
        client = Langfuse(public_key=public_key, secret_key=secret_key, base_url=settings.langfuse_base_url,
                          environment=settings.langfuse_environment, mask=redact,
                          timeout=settings.langfuse_timeout_s, **client_options)
        return Tracer(client, public_key, settings.langfuse_environment)
    except Exception as error:  # clés absentes, SSM inaccessible, SDK…
        logger.warning("tracing_disabled", extra={"errorType": type(error).__name__})
        return None
