# Journal d'apprentissage — RAG avec LangChain

Ce fichier documente chaque étape du projet pour pouvoir **relire, reprendre et réappliquer** ce qui a été appris.
Chaque étape suit le même format : *concept → code → ce qu'on observe → pièges → exercice*.

---

## Sommaire

- [0. Le plan et les choix techniques](#0-le-plan-et-les-choix-techniques)
- [1. Mise en place de l'environnement](#1-mise-en-place-de-lenvironnement)
- [2. Charger un PDF : l'objet `Document`](#2-charger-un-pdf--lobjet-document)

---

## 0. Le plan et les choix techniques

### Qu'est-ce qu'un RAG ?

**RAG = Retrieval-Augmented Generation** (génération augmentée par la recherche).
On donne à un LLM des connaissances qu'il n'a pas, **sans le ré-entraîner**, en lui fournissant les bons passages dans le prompt.

Deux phases :

```
PHASE 1 — INDEXATION (une seule fois)            → ingest.py
  PDF ──► Documents ──► chunks ──► embeddings ──► base vectorielle (Chroma)
        (loader)     (splitter)  (bge-m3)

PHASE 2 — QUESTION (à chaque requête)            → query.py
  question ──► embedding ──► recherche des k chunks les plus proches
                                     │
                                     ▼
              prompt = consigne + chunks + question ──► LLM (qwen3:8b) ──► réponse
```

### Feuille de route

| Version | Contenu | Concept clé |
|---|---|---|
| **V1** | RAG en 2 étapes avec une chaîne LCEL | Les briques d'un RAG |
| **V2** | Le même RAG réécrit en graphe LangGraph | Nœuds, état, arêtes |
| **V3** | RAG agentique avec LangGraph | Le LLM décide quand et quoi chercher |
| **V4** | Observabilité avec LangFuse | Traces, datasets, LLM-as-judge |

### Choix techniques (et pourquoi)

| Sujet | Choix | Pourquoi |
|---|---|---|
| Corpus | Constitution de 1958 (PDF officiel, version du 8 mars 2024) | Public, en français, réponses factuelles faciles à vérifier |
| LLM | `qwen3:8b` en local via Ollama | Gratuit, privé, sans clé API. Dans un RAG, c'est la recherche qui fait le gros du travail |
| Embeddings | `bge-m3` en local via Ollama | Excellent modèle multilingue, très bon en français |
| Base vectorielle | Chroma, persistée sur disque | Sépare physiquement indexation et question |
| Python | 3.13 via `uv` | 3.14/3.15 : certaines dépendances compilées (`onnxruntime`, `pydantic-core`) n'existent pas encore |
| Découpage | `RecursiveCharacterTextSplitter` (1000 / 150) | Le standard universel |
| Recherche | k = 4 | Valeur par défaut, à ajuster en testant |
| Orchestration V1 | Chaîne LCEL en 2 étapes | Simple, rapide, chaque étape est visible |
| Évaluation | `eval_questions.json` (~10 questions, dont des pièges) | Mesurer objectivement au lieu de se fier à une impression |

> **À retenir :** le **modèle d'embedding** (transforme du texte en vecteurs pour la recherche) et le **LLM** (rédige la réponse) sont deux modèles distincts, choisis indépendamment.

---

## 1. Mise en place de l'environnement

### Concept : l'environnement virtuel

Un **environnement virtuel** (`.venv/`) est un dossier contenant **son propre Python et ses propres bibliothèques**. Le projet est ainsi isolé : rien n'est installé globalement sur le Mac.

`uv` est le gestionnaire moderne (et très rapide) qui gère à la fois les versions de Python et les dépendances.

| Fichier | Rôle |
|---|---|
| `.python-version` | Dit à uv : « ce projet utilise Python 3.13 » |
| `pyproject.toml` | Liste des dépendances déclarées |
| `uv.lock` | Versions exactes installées (reproductibilité) |
| `.venv/` | L'environnement lui-même (jamais commité dans git) |

### Commandes

```bash
uv init --python 3.13 .        # crée le projet (.python-version, pyproject.toml)
git init                        # versionne le projet

uv add langchain-ollama langchain-chroma langchain-text-splitters pypdf
uv run python mon_script.py    # exécute un script AVEC le Python et les libs du projet
```

### Ce qu'on observe : l'isolation fonctionne

```bash
$ uv run python --version   →  Python 3.13.16   (celui du projet)
$ python3 --version          →  Python 3.9.6     (celui du Mac, intact)
```

Python 3.13 est stocké dans `~/.local/share/uv/python/` et **n'est pas dans le PATH**.
Pour tout supprimer : `rm -rf .venv && uv python uninstall 3.13`.

### Les paquets LangChain installés

LangChain est découpé en petits paquets :

| Paquet | Rôle |
|---|---|
| `langchain-core` | Les abstractions de base (`Document`, prompts, LCEL…). Installé automatiquement |
| `langchain-ollama` | Connecteur vers Ollama (LLM + embeddings) |
| `langchain-chroma` | Connecteur vers la base vectorielle Chroma |
| `langchain-text-splitters` | Outils de découpage du texte |
| `pypdf` | Lecture de PDF (bibliothèque Python classique, pas LangChain) |

### Pièges rencontrés

- **`uv init` a créé une structure de paquet** (`src/`, `[build-system]`) : inutile pour de simples scripts. On a simplifié `pyproject.toml` à la main.
- **Python trop récent** : une version de Python qui vient de sortir n'a pas encore les *wheels* (paquets pré-compilés) des bibliothèques écrites en C/C++/Rust. Vérifier avant de choisir :
  ```bash
  uv pip compile requirements.in --python-version 3.14 --only-binary :all:
  ```

---

## 2. Charger un PDF : l'objet `Document`

**Script :** [`01_load.py`](01_load.py) — **Exécution :** `uv run python 01_load.py`

### Concept : le `Document`, brique de base de LangChain

Tout ce qui circule dans un pipeline LangChain (pages, chunks, résultats de recherche) est un **`Document`**. C'est un objet très simple, avec **deux attributs seulement** :

```python
Document(
    page_content="Le peuple français proclame solennellement...",  # le texte
    metadata={"source": "data/constitution.pdf", "page": 1},       # infos sur l'origine
)
```

Un **loader** est simplement une fonction qui lit une source (PDF, page web, Markdown, base de données…) et renvoie une **liste de `Document`**.

### Code clé

```python
from langchain_core.documents import Document
from pypdf import PdfReader

def load_pdf(path: str) -> list[Document]:
    reader = PdfReader(path)
    return [
        Document(page_content=page.extract_text(), metadata={"source": path, "page": i + 1})
        for i, page in enumerate(reader.pages)
    ]
```

### Ce qu'on observe

```
Nombre de Documents : 40          ← un Document par page du PDF
metadata : {'source': 'data/constitution.pdf', 'page': 1}
Taille des pages : entre ~1000 et ~2900 caractères
```

### Pourquoi les métadonnées sont essentielles

Elles **suivent le texte à chaque étape** : quand on découpera une page en chunks, chaque chunk héritera de `page`. C'est ce qui permettra au RAG de **citer sa source** (« voir page 12 ») et au script d'évaluation de vérifier si la bonne page a été retrouvée.

### Pièges rencontrés (de vraies leçons !)

1. **`langchain-community` est abandonné.** Le premier essai utilisait `from langchain_community.document_loaders import PyPDFLoader`, qui affiche un `DeprecationWarning`. Les intégrations migrent vers des paquets dédiés (`langchain-ollama`, `langchain-chroma`…). Plutôt que dépendre d'un paquet abandonné, on a écrit notre propre loader en 10 lignes avec `pypdf`.
   → **Leçon :** toujours lire les warnings ; l'écosystème LangChain évolue vite et beaucoup de tutoriels en ligne sont obsolètes.

2. **La source était périmée.** Le premier PDF téléchargé datait du **1er janvier 2015** : il ne contenait pas la révision du 8 mars 2024 (liberté de recourir à l'IVG, article 34). Le RAG aurait répondu « juste » par rapport à ses documents, mais **faux par rapport à la réalité**.
   → **Leçon :** un RAG n'est jamais meilleur que ses documents. Vérifier la date et la fiabilité des sources est la première étape de la qualité.

3. **La qualité d'extraction varie.** Le PDF de 2015 produisait des artefacts (`Le pe uple`), celui de 2024 est propre. L'extraction de texte d'un PDF n'est jamais parfaite (colonnes, tableaux, césures…). Toujours **regarder le texte extrait** avant d'aller plus loin.
   → Alternative pour les PDF complexes : `langchain-pymupdf4llm`, qui convertit le PDF en Markdown et conserve les titres.

### Exercices

1. Affiche le `page_content` d'une page du milieu (par ex. la page 15). Repères-tu des en-têtes ou des numéros de page qui « polluent » le texte ?
2. Cherche dans quelle page apparaît `"interruption volontaire de grossesse"` (indice : `if "..." in doc.page_content`).
   ✅ *Solution : page 11 (article 34). Servira dans le jeu de questions de référence.*
3. Ajoute une métadonnée `"total_pages"` à chaque `Document`.

---

*Prochaine étape : découper les pages en chunks avec `RecursiveCharacterTextSplitter`.*
