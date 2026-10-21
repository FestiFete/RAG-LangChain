# Application de production — le paquet `rag_app`

ADR : [0039](../adr/0039-point-d-entree-lambda-gestionnaire-simple-sans-streaming.md), [0034](../adr/0034-abstraction-du-fournisseur-de-modeles-ollama-ou-bedrock.md), [0036](../adr/0036-code-de-production-dans-un-paquet-src-rag-app-a-cote-du-laboratoire.md)

## Dépendances entre modules

```mermaid
flowchart TD
    ENV(["Variables d'environnement RAG_*"]) --> CONFIG["config<br/>Settings (pydantic-settings)"]
    CONFIG --> PROV["providers<br/>build_chat_model · build_embeddings"]
    CONFIG --> STORE["store<br/>ArticleStore : search · get_article"]
    PROV --> STORE
    CONFIG --> AGENT["agent<br/>build_agent · ask · validate_question"]
    PROV --> AGENT
    STORE --> AGENT
    CHUNK["chunking<br/>extract · merge · chunk_paragraphs"] --> INGEST["ingest"]
    CONFIG --> INGEST
    PROV --> INGEST
    AGENT --> ENTRY["handler<br/>Lambda Function URL : /api/ask, /api/health"]
```

## Fournisseurs et bases interchangeables

```mermaid
classDiagram
    class ArticleStore {
        <<interface>>
        search(query, k) list~Document~
        get_article(number) list~Document~
    }
    class ChromaArticleStore {
        développement local
    }
    class S3VectorsArticleStore {
        production : filtres natifs, sur-échantillonnage ×2
    }
    ArticleStore <|.. ChromaArticleStore
    ArticleStore <|.. S3VectorsArticleStore

    class Providers {
        ollama : ChatOllama, OllamaEmbeddings
        bedrock : ChatBedrockConverse, BedrockEmbeddings
    }
```

## Tests

```mermaid
flowchart LR
    T["tests/ (pytest)"] --> F1["FakeStore<br/>base en mémoire"]
    T --> F2["FakeChatModel<br/>LLM sans réseau"]
    F1 & F2 --> G["Graphe réel de l'agent"]
    G --> A["Vérifie : bon outil imposé, sources, réponse"]
```

## Requête traitée par le gestionnaire

```mermaid
sequenceDiagram
    participant CF as CloudFront
    participant H as handler
    participant A as agent (rag_app)
    CF->>H: événement Function URL 2.0 (POST /api/ask)
    H->>H: routage, taille ≤ 4 Ko, JSON, champ question
    alt requête invalide
        H-->>CF: 400 + message explicite
    else requête valide
        H->>A: ask(question) (graphe réutilisé entre invocations)
        A-->>H: Answer (réponse, documents, outils, tokens)
        H->>H: journal JSON (latence, outils, tokens, longueur)
        H-->>CF: 200 {answer, sources, request_id}
    end
    Note over H: erreur interne → 500 générique, détail dans les journaux seulement
```
