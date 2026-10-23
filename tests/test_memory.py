"""Mémoire courte de la conversation (P8.7) : une AgentCore Memory factice, aucun appel réseau."""

from datetime import UTC, datetime, timedelta

from langchain_core.messages import AIMessage, HumanMessage

from rag_app.memory import ACTOR_ID, SessionMemory

NOW = datetime(2026, 10, 23, 14, 0, tzinfo=UTC)


class FakeMemoryClient:
    """Les événements d'une Memory, par session ; list_events pagine par 2 pour exercer nextToken."""

    def __init__(self):
        self.events: dict[str, list[dict]] = {}
        self.fail = False

    def create_event(self, memoryId, actorId, sessionId, eventTimestamp, payload):
        assert actorId == ACTOR_ID
        if self.fail:
            raise RuntimeError("Memory indisponible")
        session = self.events.setdefault(sessionId, [])
        session.append({"eventId": f"e{len(session)}", "eventTimestamp": eventTimestamp, "payload": payload})

    def list_events(self, memoryId, sessionId, actorId, includePayloads, maxResults, nextToken=None):
        if self.fail:
            raise RuntimeError("Memory indisponible")
        events, start = self.events.get(sessionId, []), int(nextToken or 0)
        page = [e if includePayloads else {k: v for k, v in e.items() if k != "payload"} for e in events[start:start + 2]]
        return {"events": page, **({"nextToken": str(start + 2)} if start + 2 < len(events) else {})}

    def delete_event(self, memoryId, sessionId, eventId, actorId):
        self.events[sessionId] = [e for e in self.events[sessionId] if e["eventId"] != eventId]


def memory(client=None, **kwargs) -> SessionMemory:
    return SessionMemory(client or FakeMemoryClient(), "rag_dev_memory-x", **kwargs)


def test_history_replays_question_then_answer_in_order():
    m = memory()
    m.remember("s1", "Que dit l'article 89 ?", "La révision (page 33).", now=NOW - timedelta(minutes=10))
    m.remember("s1", "Qui l'initie ?", "Le Président et le Parlement.", now=NOW - timedelta(minutes=5))
    history = m.history("s1", now=NOW)
    assert [type(x) for x in history] == [HumanMessage, AIMessage, HumanMessage, AIMessage]
    assert history[0].content == "Que dit l'article 89 ?" and history[-1].content.startswith("Le Président")


def test_history_forgets_after_one_hour_and_keeps_the_last_turns():
    m = memory(max_turns=2)
    m.remember("s1", "ancienne", "…", now=NOW - timedelta(hours=2))
    for i in range(3):
        m.remember("s1", f"q{i}", f"r{i}", now=NOW - timedelta(minutes=30 - i))
    assert [x.content for x in m.history("s1", now=NOW) if isinstance(x, HumanMessage)] == ["q1", "q2"]


def test_sessions_are_separate():
    m = memory()
    m.remember("s1", "q", "r", now=NOW)
    assert m.history("s2", now=NOW) == []


def test_forget_deletes_every_event_of_the_session_only():
    client = FakeMemoryClient()
    m = memory(client)
    for i in range(5):
        m.remember("s1", f"q{i}", "r", now=NOW)
    m.remember("s2", "autre", "r", now=NOW)
    assert m.forget("s1") == 5
    assert client.events["s1"] == [] and len(client.events["s2"]) == 1
