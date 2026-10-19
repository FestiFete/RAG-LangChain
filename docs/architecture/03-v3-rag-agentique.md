# V3 — RAG agentique : routeur et graphe correctif

Tag `v3` · ADR : [0011](../adr/0011-rag-correctif-graphe-avant-l-agent-a-outils.md), [0012](../adr/0012-correcteur-de-pertinence-en-sortie-structuree-consigne-au-mo.md), [0013](../adr/0013-routeur-hybride-regex-pour-les-articles-llm-booleen-pour-le-.md), [0020](../adr/0020-recherche-exacte-d-article-par-filtre-de-metadonnee.md)

```mermaid
flowchart TD
    START([START]) --> route["route_question<br/>regex « article N » puis LLM on_topic"]
    route -. article .-> lookup["lookup_article<br/>filtre de métadonnée"]
    route -. hors_sujet .-> give_up
    route -. constitution .-> retrieve
    lookup -. trouvé .-> generate
    lookup -. introuvable .-> retrieve
    retrieve["retrieve<br/>k = 4"] --> grade["grade_documents<br/>LLM : 1 appel par chunk"]
    grade -. pertinents .-> generate["generate"]
    grade -. aucun, essais restants .-> rewrite["rewrite<br/>search_query"]
    rewrite --> retrieve
    grade -. aucun, plus d'essais .-> give_up["give_up<br/>refus déterministe"]
    generate --> END([END])
    give_up --> END
```

## État

```mermaid
classDiagram
    class AgenticState {
        question : str (jamais modifiée)
        route : str
        article : str ou None
        search_query : str
        documents : list~Document~
        rewrites : int (garde-fou MAX_REWRITES = 2)
        answer : str
    }
```
