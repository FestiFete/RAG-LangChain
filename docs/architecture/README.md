# Schémas d'architecture

Les schémas sont écrits en [Mermaid](https://mermaid.js.org/) : GitHub les affiche directement ; dans VS Code, il faut une extension Mermaid pour l'aperçu Markdown.

| Document | Contenu | Statut |
|---|---|---|
| [01 — V1 : chaîne LCEL](01-v1-chaine-lcel.md) | Indexation, question, évaluation | Réalisé (tag `v1`) |
| [02 — V2 : LangGraph](02-v2-langgraph.md) | Graphe linéaire, état partagé | Réalisé (tag `v2`) |
| [03 — V3 : RAG agentique](03-v3-rag-agentique.md) | Routeur, correcteur, reformulation, boucle | Réalisé (tag `v3`) |
| [04 — V3 bis : agent à outils](04-v3bis-agent-a-outils.md) | ReAct, premier appel imposé | Réalisé |
| [05 — V4 : observabilité et évaluation](05-v4-observabilite-evaluation.md) | Traces, expériences, LLM juge, méta-évaluation | Réalisé (tag `v4`) |
| [06 — Piste 1 : découpage structurel](06-piste1-decoupage-structurel.md) | Loader structurel, filtre de métadonnée, hybride rejeté | Réalisé |
| [07 — Production sur AWS](07-production-aws.md) | Composants, requête, sécurité, Terraform, CI/CD, piliers | Réalisé (P0–P7), remplacé par 10 |
| [08 — Application `rag_app`](08-application-rag-app.md) | Modules, interfaces, gestionnaire Lambda, tests | Réalisé (P1) |
| [09 — Cible AgentCore](09-agentcore-cible.md) | Runtime, Gateway, Policy, Identity, Memory, Observability, Evaluations ; BFF ; identités | Cadrage (P8), réalisé dans 10 |
| [10 — AgentCore en service](10-agentcore-en-service.md) | Dev et prod : trajet d'une question, identités, garde-fous, dev contre prod, coûts, couches | **En service** |
