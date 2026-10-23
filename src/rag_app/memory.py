"""La mémoire courte de la conversation, dans AgentCore Memory (P8.7, ADR-0084).

Une conversation = une session (l'identifiant envoyé par la page, un par onglet). Chaque échange réussi (question,
réponse) devient un ÉVÉNEMENT de la session. Avant de répondre, l'agent relit les derniers échanges de la session.

Ce que l'on promet au visiteur (avertissement sur la page) :
- AWS garde les événements 7 jours au moins (minimum du service), puis les efface ;
- l'agent ne relit que la DERNIÈRE HEURE de la session : au-delà, il a oublié ;
- « Nouvelle conversation » efface tout de suite les événements de la session (forget).

Pas de mémoire longue (stratégies d'extraction) : rien n'est résumé ni retenu d'une session à l'autre (ADR-0070).
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

ACTOR_ID = "visitor"  # visiteurs anonymes : la session suffit à séparer les conversations

logger = logging.getLogger("rag_app")


@dataclass
class SessionMemory:
    client: object  # boto3 « bedrock-agentcore »
    memory_id: str
    window: timedelta = timedelta(hours=1)
    max_turns: int = 5  # au plus 5 échanges relus : la fenêtre de contexte du modèle reste bornée

    def _events(self, session_id: str, payloads: bool = True) -> list[dict]:
        events, token = [], None
        while True:
            page = self.client.list_events(memoryId=self.memory_id, sessionId=session_id, actorId=ACTOR_ID,
                                           includePayloads=payloads, maxResults=100,
                                           **({"nextToken": token} if token else {}))
            events += page.get("events", [])
            if not (token := page.get("nextToken")):
                return events

    def history(self, session_id: str, now: datetime | None = None) -> list[BaseMessage]:
        """Les derniers échanges de la session, dans la dernière heure, du plus ancien au plus récent."""
        since = (now or datetime.now(UTC)) - self.window
        recent = sorted((e for e in self._events(session_id) if e["eventTimestamp"] >= since),
                        key=lambda e: e["eventTimestamp"])[-self.max_turns:]
        messages: list[BaseMessage] = []
        for event in recent:
            for part in event.get("payload", []):
                turn = part.get("conversational", {})
                text = turn.get("content", {}).get("text", "")
                messages.append(HumanMessage(text) if turn.get("role") == "USER" else AIMessage(text))
        return messages

    def remember(self, session_id: str, question: str, answer: str, now: datetime | None = None) -> None:
        """Un échange réussi = un événement (la question, puis la réponse)."""
        self.client.create_event(
            memoryId=self.memory_id, actorId=ACTOR_ID, sessionId=session_id,
            eventTimestamp=now or datetime.now(UTC),
            payload=[{"conversational": {"content": {"text": question}, "role": "USER"}},
                     {"conversational": {"content": {"text": answer}, "role": "ASSISTANT"}}])

    def forget(self, session_id: str) -> int:
        """« Nouvelle conversation » : efface tous les événements de la session, tout de suite."""
        events = self._events(session_id, payloads=False)
        for event in events:
            self.client.delete_event(memoryId=self.memory_id, sessionId=session_id, eventId=event["eventId"],
                                     actorId=ACTOR_ID)
        return len(events)


def build_memory(settings) -> SessionMemory | None:
    """La mémoire de la session si RAG_MEMORY_ID est défini (Runtime), sinon aucune (Lambda, tests)."""
    if not settings.memory_id:
        return None
    import boto3

    from rag_app.providers import aws_client_config

    session = boto3.Session(region_name=settings.aws_region, profile_name=settings.aws_profile)
    client = session.client("bedrock-agentcore", config=aws_client_config(settings))
    return SessionMemory(client, settings.memory_id, timedelta(seconds=settings.memory_window_s), settings.memory_max_turns)
