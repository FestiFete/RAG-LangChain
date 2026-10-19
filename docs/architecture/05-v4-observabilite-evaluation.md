# V4 — Observabilité et évaluation avec LangFuse

Tag `v4` · ADR : [0015](../adr/0015-langfuse-cloud-plutot-qu-auto-heberge.md), [0016](../adr/0016-llm-juge-de-fidelite-sans-la-question-meta-evalue.md), [0017](../adr/0017-refus-traites-de-facon-deterministe-dans-le-juge.md)

## Traçage

```mermaid
flowchart LR
    APP["Chaîne / graphe LangChain"] -- callbacks --> H["CallbackHandler LangFuse"]
    H -- lots en arrière-plan --> LF[("LangFuse Cloud (UE)<br/>traces · observations · générations")]
```

## Expériences et LLM juge

```mermaid
flowchart TD
    DS[("Dataset LangFuse<br/>constitution-reference (13)")] --> EXP["dataset.run_experiment<br/>max_concurrency = 1"]
    EXP --> TASK["task : version du RAG<br/>(v1 · v1-articles · agentic · tools)"]
    TASK --> OUT["sortie : réponse, pages, contexte"]
    OUT --> E1["recherche"]
    OUT --> E2["mots-clés"]
    OUT --> E3["citations"]
    OUT --> E4{"refus ?"}
    E4 -- oui --> F1["fidèle (règle de code)"]
    E4 -- non --> J["LLM juge (sans la question)<br/>réflexion, repli sans réflexion"]
    J --> F2["fidélité"]
    E1 & E2 & E3 & F1 & F2 --> SC[("Scores reliés aux traces")]
    SC --> REP["experiment_report.py<br/>comparaison par question"]
```

## Méta-évaluation du juge

```mermaid
flowchart LR
    CASES["judge_cases.json<br/>15 cas étiquetés<br/>dont 2 garde-fous"] --> JUDGE["Juge"] --> CMP{"verdict = attendu ?"} --> SCORE["12/15"]
```
