# V2 — Le RAG en graphe LangGraph

Tag `v2` · ADR : [0010](../adr/0010-langgraph-pour-la-v2.md)

```mermaid
flowchart TD
    START([START]) --> retrieve
    retrieve["retrieve<br/>écrit : documents"] --> generate
    generate["generate<br/>écrit : answer"] --> add_sources
    add_sources["add_sources<br/>remplace : answer"] --> END([END])
```

## L'état partagé

```mermaid
classDiagram
    class RAGState {
        question : str
        documents : list~Document~
        answer : str
    }
```

Un nœud **lit** tout l'état et **renvoie** uniquement les clés qu'il modifie ; par défaut, une clé renvoyée **remplace** l'ancienne valeur.
