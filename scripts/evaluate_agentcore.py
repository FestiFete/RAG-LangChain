"""Juger l'agent avec AgentCore Evaluations (P8.9, ADR-0086), sur le jeu de référence eval_questions.json.

Pour chaque question : une session neuve, la question, puis l'attente des traces de la session dans CloudWatch
(Transaction Search, ADR-0085), enfin les évaluateurs intégrés d'AgentCore, à la demande (Evaluate) :

    Builtin.TrajectoryInOrderMatch  le premier outil attendu a été appelé           calcul, sans modèle
    Builtin.Correctness             la réponse dit ce que dit la référence           juge LLM (0, 0,5 ou 1)
    Builtin.Faithfulness            la réponse s'appuie sur ce que les outils ont lu  juge LLM (0 à 1)

Plus un contrôle déterministe, celui de l'agent : refuser (phrase de refus EXACTE, rag_app.agent.is_refusal) quand
il le faut, et seulement alors. Builtin.Refusal ne convient pas : il mesure l'ESQUIVE, et juge « Je ne sais pas :
cette information n'est pas dans la Constitution » comme une réponse honnête, pas un refus (constaté, ADR-0086).

Les juges sont des modèles gérés par AgentCore (pas ceux du compte) : constaté, ils répondent même quand Bedrock
est suspendu pour le compte. Ils lisent le CONTENU des traces : en prod, masqué (ADR-0085), ils ne jugeraient que
« REDACTED ». On évalue donc en dev, ou en local.

Cibles :
    local  le Runtime lancé sur ce poste, instrumenté (Ollama, Chroma, outils locaux), à lancer d'abord :
               AGENT_OBSERVABILITY_ENABLED=true AWS_GENAI_CONTENT_EXTRACTION_OPT_OUT=true AWS_REGION=eu-west-3 \\
               OTEL_RESOURCE_ATTRIBUTES=service.name=rag-local-eval OTEL_METRICS_EXPORTER=none \\
               OTEL_PYTHON_LOGGING_AUTO_INSTRUMENTATION_ENABLED=false AWS_PROFILE=rag-dev \\
               uv run opentelemetry-instrument python -m rag_app.runtime
           ses traces vont dans aws/spans.
    dev    l'agent déployé, par le BFF (comme la page) ; ses traces sont dans le groupe de journaux de l'agent.

    AWS_PROFILE=rag-dev uv run python scripts/evaluate_agentcore.py local
    AWS_PROFILE=rag-dev uv run python scripts/evaluate_agentcore.py dev --gate
    AWS_PROFILE=rag-dev uv run python scripts/evaluate_agentcore.py dev --only 49-3 langue
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.exceptions import ClientError

from rag_app.agent import is_refusal

REGION = os.environ.get("AWS_REGION", "eu-west-3")
QUESTIONS = Path(__file__).resolve().parent.parent / "eval_questions.json"
LOCAL_URL = "http://localhost:8080/invocations"
SPANS_TIMEOUT_S = 300  # les traces arrivent en ~20 s, parfois en plusieurs lots

# Seuils du garde-fou, recalibrés sur la première mesure de l'agent sur Bedrock (ADR-0092) : 14 questions,
# chacune pèse 7 %. Le refus suit une règle déterministe (is_refusal) : un seul écart est une vraie régression.
GATE = {"trajectoire": 1.0, "exactitude": 0.85, "fidelite": 0.90, "refus": 1.0}
# Prix des juges intégrés à la demande, eu-west-3 (ADR-0086) : en dollars par million de tokens.
PRICE_PER_MILLION = {"input": 2.40, "output": 12.00}


@dataclass
class Case:
    """Une question jugée : sa session, sa réponse, et la note de chaque évaluateur."""
    item: dict
    session_id: str
    status: int = 0
    answer: str = ""
    scores: dict = field(default_factory=dict)  # évaluateur → valeur (float) ou message d'erreur (str)
    explanations: dict = field(default_factory=dict)
    tokens: dict = field(default_factory=lambda: {"input": 0, "output": 0})


def session_id(item: dict) -> str:
    """Une session par question (aucune mémoire partagée) ; 33 caractères au moins, comme l'exige le Runtime."""
    return f"eval-{item['id']}-{uuid.uuid4().hex}"


# --- Poser la question -------------------------------------------------------------------------------------
def ask_local(question: str, session: str) -> tuple[int, dict]:
    """Le Runtime local : l'en-tête baggage porte session.id, comme le fait AgentCore pour le Runtime déployé."""
    body = json.dumps({"question": question}).encode()
    headers = {"content-type": "application/json", "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": session,
               "baggage": f"session.id={session}"}
    request = urllib.request.Request(LOCAL_URL, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=300) as response:
        envelope = json.loads(response.read())
    return envelope.get("status", 500), envelope


def ask_bff(boto: boto3.Session, url: str, question: str, session: str) -> tuple[int, dict]:
    """Le BFF (Function URL signée, service « lambda »), avec la session de la page (x-session-id)."""
    body = json.dumps({"question": question})
    request = AWSRequest(method="POST", url=url, data=body,
                         headers={"content-type": "application/json", "x-session-id": session})
    SigV4Auth(boto.get_credentials(), "lambda", REGION).add_auth(request)
    http = urllib.request.Request(url, data=request.body, headers=dict(request.headers), method="POST")
    try:
        with urllib.request.urlopen(http, timeout=60) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


# --- Retrouver les traces de la session ----------------------------------------------------------------------
def is_complete(spans: list[dict]) -> bool:
    """La session est jugeable quand le serveur (POST /invocations) et l'agent (invoke_agent) sont arrivés.
    Un lot perdu laisse une session incomplète : constaté, d'où l'attente et ce contrôle."""
    names = {span.get("name", "") for span in spans}
    return "POST /invocations" in names and any(name.startswith("invoke_agent") for name in names)


def session_spans(logs, group: str, stream: str | None, session: str, since_ms: int) -> list[dict]:
    """Les spans de la session. Le filtre de CloudWatch lirait « session.id » comme deux clés imbriquées :
    on cherche le terme, puis on garde les spans dont l'attribut est exactement la session."""
    spans, token = [], None
    while True:
        kwargs = {"logStreamNames": [stream]} if stream else {}
        page = logs.filter_log_events(logGroupName=group, startTime=since_ms, filterPattern=f'"{session}"',
                                      **kwargs, **({"nextToken": token} if token else {}))
        spans += [json.loads(event["message"]) for event in page["events"]]
        if not (token := page.get("nextToken")):
            break
    return [span for span in spans if span.get("attributes", {}).get("session.id") == session]


def wait_for_spans(logs, group: str, stream: str | None, session: str, since_ms: int) -> list[dict]:
    deadline = time.time() + SPANS_TIMEOUT_S
    spans, previous = [], -1
    while time.time() < deadline:
        spans = session_spans(logs, group, stream, session, since_ms)
        if is_complete(spans) and len(spans) == previous:  # complète, et plus rien n'arrive
            return spans
        previous = len(spans)
        time.sleep(10)
    return spans


def traced_session(case: "Case", ask, wait) -> list[dict]:
    """Les spans complets de la session, en reposant la question UNE fois si ses traces ne sont jamais arrivées.

    Le BFF est tracé par Lambda (mode actif), qui échantillonne lui-même (1 requête par seconde, puis 5 %) et dont
    le taux ne se règle pas ; l'agent suit sa décision. Une question posée dans la même seconde qu'une autre (un
    visiteur de la dev) peut donc ne laisser AUCUN span : constaté au deuxième deploy-prod du 2026-12-01. Une
    nouvelle session, quelques secondes plus tard, est échantillonnée. La réponse jugée est alors la sienne.
    """
    spans = wait(case.session_id)
    if is_complete(spans):
        return spans
    print(f"   {case.item['id']} : traces incomplètes ({len(spans)} spans), question reposée une fois", flush=True)
    session = session_id(case.item)
    status, body = ask(case.item["question"], session)
    if status != 200:
        return spans
    retried = wait(session)
    if is_complete(retried):
        case.session_id, case.status = session, status
        case.answer = body.get("answer") or body.get("error", "")
        return retried
    return spans


# --- Juger ---------------------------------------------------------------------------------------------------
def evaluations(item: dict, session: str, trace_id: str) -> list[tuple[str, dict | None]]:
    """Les évaluateurs d'une question, avec leur vérité terrain. Un refus attendu n'a pas de sources à respecter :
    pas de fidélité pour lui."""
    trace = {"spanContext": {"sessionId": session, "traceId": trace_id}}
    runs = [
        ("Builtin.TrajectoryInOrderMatch",
         {"context": {"spanContext": {"sessionId": session}}, "expectedTrajectory": {"toolNames": item["expected_tools"]}}),
        ("Builtin.Correctness", {"context": trace, "expectedResponse": {"text": item["reference"]}}),
    ]
    if not item["expect_refusal"]:
        runs.append(("Builtin.Faithfulness", None))
    return runs


def judge(client, case: Case, spans: list[dict]) -> None:
    trace_id = next((span["traceId"] for span in spans if span.get("name") == "POST /invocations"), "")
    for evaluator, reference in evaluations(case.item, case.session_id, trace_id):
        try:
            reply = client.evaluate(evaluatorId=evaluator, evaluationInput={"sessionSpans": spans},
                                    **({"evaluationReferenceInputs": [reference]} if reference else {}))
        except ClientError as error:  # requête refusée : le message dit pourquoi
            case.scores[evaluator] = error.response["Error"]["Code"]
            case.explanations[evaluator] = error.response["Error"]["Message"]
            continue
        result = reply["evaluationResults"][0]
        if result.get("errorCode"):  # session refusée : span en erreur, contenu illisible…
            case.scores[evaluator] = result["errorCode"]
            case.explanations[evaluator] = result.get("errorMessage", "")
            continue
        case.scores[evaluator] = float(result["value"])
        case.explanations[evaluator] = result.get("explanation", "")
        usage = result.get("tokenUsage") or {}
        case.tokens["input"] += usage.get("inputTokens", 0)
        case.tokens["output"] += usage.get("outputTokens", 0)


# --- Synthèse et garde-fou -----------------------------------------------------------------------------------
def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def summarize(cases: list[Case]) -> dict:
    """Moyennes des notes valides ; « refus » = part des réponses qui refusent QUAND c'est attendu, et seulement
    alors. Une question sans réponse (HTTP ≠ 200) ou sans note compte comme une erreur."""
    def values(evaluator):
        return [c.scores[evaluator] for c in cases if isinstance(c.scores.get(evaluator), float)]

    refusals = [is_refusal(c.answer) == c.item["expect_refusal"] for c in cases if c.status == 200]
    errors = sum(c.status != 200 or any(isinstance(v, str) for v in c.scores.values()) for c in cases)
    return {
        "trajectoire": mean(values("Builtin.TrajectoryInOrderMatch")),
        "exactitude": mean(values("Builtin.Correctness")),
        "fidelite": mean(values("Builtin.Faithfulness")),
        "refus": mean([float(ok) for ok in refusals]),
        "erreurs": errors,
        "tokens": {k: sum(c.tokens[k] for c in cases) for k in ("input", "output")},
    }


def cost_usd(tokens: dict) -> float:
    return sum(tokens[k] * PRICE_PER_MILLION[k] for k in PRICE_PER_MILLION) / 1_000_000


def gate(summary: dict) -> bool:
    """Aucune erreur, et chaque moyenne au moins égale à son seuil. Affiche chaque verdict."""
    checks = [("erreurs", summary["erreurs"], "= 0", summary["erreurs"] == 0)]
    checks += [(name, summary[name], f"≥ {GATE[name]:.0%}", summary[name] >= GATE[name]) for name in GATE]
    print("\nGARDE-FOU")
    for name, value, rule, ok in checks:
        print(f"  {'✅' if ok else '❌'} {name} : {value if name == 'erreurs' else f'{value:.0%}'} (attendu {rule})")
    return all(ok for *_, ok in checks)


def show(case: Case) -> None:
    item = case.item
    print(f"\n[{item['type']}] {item['question']}  (HTTP {case.status}, session {case.session_id[-8:]})")
    print(f"  réponse : {' '.join(case.answer.split())[:300]}")
    if case.status == 200:
        refused = is_refusal(case.answer)
        print(f"  {'Refus':<22} {'✅' if refused == item['expect_refusal'] else '❌'} {'refuse' if refused else 'répond'}"
              f" (attendu : {'refus' if item['expect_refusal'] else 'réponse'})")
    for evaluator, score in case.scores.items():
        shown = f"{score:.2f}" if isinstance(score, float) else f"⚠️ {score}"
        print(f"  {evaluator.removeprefix('Builtin.'):<22} {shown}  {' '.join(case.explanations[evaluator].split())[:160]}")


def main(argv: list[str]) -> int:
    target = argv[0] if argv else ""
    if target not in ("local", "dev"):
        print(__doc__)
        return 2
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    items = [q for q in json.loads(QUESTIONS.read_text(encoding="utf-8")) if not only or q["id"] in only]

    boto = boto3.Session(region_name=REGION)
    logs, client = boto.client("logs"), boto.client("bedrock-agentcore")
    if target == "local":
        group, stream = "aws/spans", None
        ask = ask_local
    else:
        ssm = boto.client("ssm")
        url = ssm.get_parameter(Name=f"/rag/{target}/bff/function-url")["Parameter"]["Value"].rstrip("/") + "/api/ask"
        group = ssm.get_parameter(Name=f"/rag/{target}/agent/log-group")["Parameter"]["Value"]
        stream = "spans"  # traces de l'agent dans son propre groupe (ADR-0085)
        ask = lambda question, session: ask_bff(boto, url, question, session)  # noqa: E731

    since_ms = int((time.time() - 60) * 1000)
    cases = []
    for item in items:
        case = Case(item, session_id(item))
        case.status, body = ask(item["question"], case.session_id)
        case.answer = body.get("answer") or body.get("error", "")
        print(f"→ {item['id']} : HTTP {case.status}", flush=True)
        cases.append(case)

    print("\nAttente des traces, puis jugement…", flush=True)
    for case in cases:
        if case.status != 200:  # une session en erreur n'est pas jugeable (SpanStatusErrorException, constaté)
            continue
        spans = traced_session(case, ask, lambda session: wait_for_spans(logs, group, stream, session, since_ms))
        if not is_complete(spans):
            case.scores["traces"] = f"incomplètes ({len(spans)} spans)"
            case.explanations["traces"] = "un lot de traces manque : session non jugée"
            continue
        judge(client, case, spans)

    for case in cases:
        show(case)
    summary = summarize(cases)
    print(f"\n{'=' * 80}\nRÉSULTATS — {target} ({len(cases)} questions)")
    print(f"  Trajectoire (premier outil) : {summary['trajectoire']:.0%}")
    print(f"  Exactitude (Correctness)    : {summary['exactitude']:.0%}")
    print(f"  Fidélité (Faithfulness)     : {summary['fidelite']:.0%}")
    print(f"  Refus justes (is_refusal)   : {summary['refus']:.0%}")
    print(f"  Erreurs                     : {summary['erreurs']}/{len(cases)}")
    print(f"  Coût des juges              : {cost_usd(summary['tokens']):.3f} $ ({summary['tokens']['input']} tokens lus, "
          f"{summary['tokens']['output']} écrits)")
    if "--gate" in argv and not gate(summary):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
