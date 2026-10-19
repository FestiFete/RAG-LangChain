# Piste 1 — Découpage structurel et filtre de métadonnée

ADR : [0018](../adr/0018-decoupage-structurel-un-chunk-par-article-alineas-numerotes-.md), [0019](../adr/0019-rejet-de-la-recherche-hybride-bm25-embeddings.md), [0020](../adr/0020-recherche-exacte-d-article-par-filtre-de-metadonnee.md)

## Chaîne du loader structurel (`article_loader.py`)

```mermaid
flowchart LR
    PDF["constitution.pdf"] --> MD["pymupdf4llm<br/>Markdown par page"]
    MD --> CL["Nettoyage<br/>balises · pieds de page · titres espacés"]
    CL --> JOIN["Recollage des paragraphes<br/>coupés entre deux pages"]
    JOIN --> SM["Machine à états<br/>texte → titre → article → alinéas"]
    SM --> CH["Chunks : en-tête + [alinéa N]<br/>découpe entre alinéas > 2000 car."]
    CH --> V[("Chroma<br/>constitution_articles<br/>146 chunks")]
```

## Modèle d'un chunk

```mermaid
classDiagram
    class ChunkArticle {
        page_content : en-tête + alinéas numérotés
        texte : Constitution, Charte, Préambule 1946 ou DDHC
        titre : Titre V ...
        article : 49
        page : 16
        pages : 16-17
        alineas : 1-4
    }
```

## Recherche hybride évaluée puis rejetée

```mermaid
flowchart LR
    Q(["Question"]) --> SEM["Recherche sémantique<br/>Hit@1 10/11"]
    Q --> BM["BM25<br/>Hit@1 6/11"]
    SEM --> RRF["Fusion RRF<br/>1 / (60 + rang)"]
    BM --> RRF
    RRF --> RES["Hybride : Hit@1 7/11<br/>❌ rejetée"]
```
