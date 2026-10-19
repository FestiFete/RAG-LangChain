# V1 — RAG en chaîne LCEL

Tag `v1` · ADR : [0001](../adr/0001-corpus-la-constitution-de-1958-version-du-8-mars-2024.md) à [0009](../adr/0009-k-1-pour-la-v1.md)

## Phase 1 : indexation (`ingest.py`)

```mermaid
flowchart LR
    PDF["data/constitution.pdf<br/>(8 mars 2024)"] --> L["loader.py<br/>pypdf : 1 Document par page"]
    L --> S["RecursiveCharacterTextSplitter<br/>1000 / 150"]
    S --> E["OllamaEmbeddings<br/>bge-m3 (1024 dim.)"]
    E --> C[("Chroma<br/>chroma_db/ · cosinus<br/>117 chunks")]
```

## Phase 2 : question (`query.py`)

```mermaid
flowchart LR
    Q(["Question"]) --> R["Retriever<br/>k = 1"]
    C[("Chroma")] --> R
    R --> F["format_docs<br/>[page N] + texte"]
    Q --> P
    F --> P["ChatPromptTemplate<br/>contexte uniquement · refus · citation"]
    P --> LLM["ChatOllama<br/>qwen3:8b · T=0 · sans réflexion"]
    LLM --> O["StrOutputParser"] --> A(["Réponse + (page N)"])
```

## Évaluation (`evaluate.py`)

```mermaid
flowchart LR
    J["eval_questions.json<br/>13 questions"] --> RUN["Pipeline évalué"]
    RUN --> M1["Recherche<br/>Hit@k · MRR"]
    RUN --> M2["Génération<br/>mots-clés"]
    RUN --> M3["Citations<br/>pages correctes"]
```
