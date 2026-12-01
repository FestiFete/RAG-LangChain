"""Le filtre d'attaques de prompt du BFF (C2, ADR-0096) : Bedrock Guardrails, filtre PROMPT_ATTACK, sur la QUESTION seule.

    question ──► ApplyGuardrail (source INPUT) ──► clean | detected | blocked | error ──► Runtime (sauf « blocked »)

Le filtre ne voit que ce que le visiteur a écrit : ni le prompt système, ni les extraits lus par les outils (le filtre
PROMPT_ATTACK ne les évalue de toute façon pas). Trois modes, fixés par la couche bff (RAG_GUARDRAIL_MODE) :

    off     pas d'appel (poste local, tests, ou filtre retiré)
    detect  on appelle, on JOURNALISE ce qui est détecté, la question passe quand même : on mesure les faux positifs
    block   une question détectée reçoit un 400 et ne réveille pas le Runtime

Une panne du filtre laisse passer la question (« error ») : il n'est qu'une couche parmi d'autres (prompt système,
premier outil imposé, Cedar, refus déterministe, réponse affichée comme texte). Le bloquer rendrait le service
indisponible à chaque panne du filtre. Seul le verdict est journalisé, jamais la question.
"""

import os
import time
from dataclasses import dataclass

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

MODES = ("off", "detect", "block")

_client = None  # construit une fois par environnement d'exécution


@dataclass(frozen=True)
class Verdict:
    outcome: str  # off | clean | detected | blocked | error
    confidence: str | None = None  # LOW | MEDIUM | HIGH, quand une attaque est détectée
    latency_ms: int = 0
    error_code: str | None = None

    def log_fields(self) -> dict:
        """Les champs ajoutés à l'événement de la requête (answered, bad_request…) : jamais de contenu."""
        fields = {"guardrail": self.outcome}
        if self.outcome != "off":
            fields["guardrail_ms"] = self.latency_ms
        if self.confidence:
            fields["guardrail_confidence"] = self.confidence
        if self.error_code:
            fields["guardrail_error"] = self.error_code
        return fields


def get_client():
    """Délais courts et aucune nouvelle tentative : le filtre ne doit pas manger le temps de réponse de l'agent."""
    global _client
    if _client is None:
        config = Config(connect_timeout=1, read_timeout=2, retries={"mode": "standard", "total_max_attempts": 1})
        _client = boto3.client("bedrock-runtime", region_name=os.environ["AWS_REGION"], config=config)
    return _client


def mode() -> str:
    """Le mode configuré ; « off » si le filtre n'est pas configuré ou le mode inconnu (on ne bloque pas par erreur)."""
    value = os.environ.get("RAG_GUARDRAIL_MODE", "off")
    return value if value in MODES and os.environ.get("RAG_GUARDRAIL_ID") else "off"


def prompt_attacks(reply: dict) -> list[dict]:
    """Les filtres PROMPT_ATTACK déclenchés. En mode détection, l'action est NONE et « detected » vaut true."""
    return [f for assessment in reply.get("assessments", [])
            for f in assessment.get("contentPolicy", {}).get("filters", [])
            if f.get("type") == "PROMPT_ATTACK" and (f.get("detected") or f.get("action") == "BLOCKED")]


def screen(question: str) -> Verdict:
    """Le verdict du filtre sur la question ; ne lève jamais d'exception."""
    current = mode()
    if current == "off":
        return Verdict("off")
    start = time.time()
    try:
        reply = get_client().apply_guardrail(
            guardrailIdentifier=os.environ["RAG_GUARDRAIL_ID"], guardrailVersion=os.environ["RAG_GUARDRAIL_VERSION"],
            source="INPUT", content=[{"text": {"text": question}}])
    except ClientError as exc:  # droits (coupe-circuit), quota, service indisponible…
        return Verdict("error", latency_ms=_ms(start), error_code=exc.response.get("Error", {}).get("Code", "?"))
    except (BotoCoreError, KeyError) as exc:  # réseau, délai dépassé, configuration incomplète
        return Verdict("error", latency_ms=_ms(start), error_code=type(exc).__name__)
    attacks = prompt_attacks(reply)
    if not attacks:
        return Verdict("clean", latency_ms=_ms(start))
    confidence = attacks[0].get("confidence")
    blocked = current == "block" and reply.get("action") == "GUARDRAIL_INTERVENED"
    return Verdict("blocked" if blocked else "detected", confidence=confidence, latency_ms=_ms(start))


def _ms(start: float) -> int:
    return round((time.time() - start) * 1000)
