# V3 bis — Agent à outils (ReAct)

ADR : [0014](../adr/0014-agent-a-outils-avec-premier-appel-impose-par-le-graphe.md), [0033](../adr/0033-version-deployee-agent-a-outils-sur-le-decoupage-par-article.md)

```mermaid
flowchart TD
    START([START]) --> force["force_search<br/>tool_call fabriqué :<br/>get_article si article cité, sinon search_constitution"]
    force --> tools["ToolNode<br/>exécute les tool_calls"]
    tools --> agent["agent<br/>ChatOllama.bind_tools"]
    agent -. tool_calls .-> tools
    agent -. réponse .-> END([END])
```

## Déroulé d'une question composée

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant G as Graphe
    participant T as Outils
    participant L as LLM
    U->>G: « Le Président peut-il dissoudre l'Assemblée, et combien dure son mandat ? »
    G->>T: search_constitution(question) (imposé)
    T-->>G: chunks + pages (artifact)
    G->>L: historique (MessagesState, reducer add_messages)
    L-->>G: tool_calls ×2 en parallèle
    G->>T: search_constitution("dissoudre l'Assemblée nationale")
    G->>T: search_constitution("durée du mandat présidentiel")
    T-->>G: résultats
    G->>L: historique complet
    L-->>U: réponse sourcée (page 5, page 3)
```
