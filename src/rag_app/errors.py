"""Classement des erreurs de l'API (P7.3, ADR-0064) : à chaque cause, sa réponse.

    BadRequest   → 400 : la requête du visiteur est invalide ; son message est fait pour être montré.
    Unavailable  → 503 + Retry-After : un service dont dépend l'API (Bedrock, S3 Vectors) est limité, lent,
                   indisponible ou refuse l'accès (coupe-circuit budgétaire). Ce n'est pas un défaut du code :
                   le visiteur peut réessayer, et l'exploitant le distingue d'une vraie panne (journal dédié).
    toute autre  → 500 : défaut interne ; le détail reste dans les journaux, jamais dans la réponse.

Une erreur de configuration (variable absente, réglage invalide) n'est donc plus jamais prise pour une erreur
du visiteur : avant, `ValueError` servait aux deux, et un message interne pouvait sortir en 400.
"""

import urllib.error
from dataclasses import dataclass

from botocore.exceptions import ClientError, ConnectTimeoutError, EndpointConnectionError, ReadTimeoutError


class BadRequest(Exception):
    """Requête invalide du visiteur (400). Le message est destiné au visiteur."""


class ToolUnavailable(Exception):
    """Un outil de la Gateway a échoué (P8.5a). La Gateway masque la cause (« An internal error occurred ») :
    c'est presque toujours un service amont (Bedrock pour l'embedding, S3 Vectors). Ce n'est PAS un message pour
    le LLM : il conclurait « ce n'est pas dans la Constitution » alors que le service est en panne."""


@dataclass(frozen=True)
class Unavailable:
    """Service amont momentanément indisponible (503)."""

    reason: str  # pour les journaux et la métrique : throttled, unavailable, paused, timeout
    message: str  # pour le visiteur
    retry_after: int  # secondes
    code: str  # code d'erreur AWS ou classe d'exception, pour le diagnostic


THROTTLED = {"ThrottlingException", "TooManyRequestsException", "ServiceQuotaExceededException"}
UNAVAILABLE = {"ServiceUnavailableException", "ModelNotReadyException", "ModelTimeoutException", "InternalServerException"}
TIMEOUTS = (ReadTimeoutError, ConnectTimeoutError, EndpointConnectionError)
# Accès refusé : coupe-circuit budgétaire (politique rag-*-deny-bedrock, ADR-0054) ou accès suspendu par AWS.
PAUSED_MESSAGE = "Access to Bedrock models is not allowed"


def causes(exc: BaseException):
    """L'exception et ses causes (LangChain enveloppe parfois l'erreur du SDK)."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        yield exc
        exc = exc.__cause__ or exc.__context__


def classify_upstream(exc: BaseException) -> Unavailable | None:
    """Une erreur d'un service amont, classée ; None si c'est un défaut interne (500)."""
    for error in causes(exc):
        if isinstance(error, ClientError):
            code = error.response.get("Error", {}).get("Code", "")
            text = error.response.get("Error", {}).get("Message", "")
            if code in THROTTLED:
                return Unavailable("throttled", "Le service est très sollicité : réessayez dans une minute.", 60, code)
            if code in UNAVAILABLE:
                return Unavailable("unavailable", "Le service est momentanément indisponible. Réessayez plus tard.", 30, code)
            if code == "AccessDeniedException" or PAUSED_MESSAGE in text:
                return Unavailable("paused", "Le service est en pause. Réessayez plus tard.", 3600, code)
        if isinstance(error, TIMEOUTS + (TimeoutError,)):  # TimeoutError : la Gateway, appelée par urllib
            return Unavailable("timeout", "Le service ne répond pas assez vite. Réessayez.", 10, type(error).__name__)
        if isinstance(error, ToolUnavailable) or (isinstance(error, urllib.error.HTTPError) and error.code >= 500):
            code = f"HTTP{error.code}" if isinstance(error, urllib.error.HTTPError) else "ToolError"
            return Unavailable("unavailable", "Le service est momentanément indisponible. Réessayez plus tard.", 30, code)
    return None
