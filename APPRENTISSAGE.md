# Journal d'apprentissage — RAG avec LangChain

Ce fichier documente chaque étape du projet pour pouvoir **relire, reprendre et réappliquer** ce qui a été appris.
Chaque étape suit le même format : *concept → code → ce qu'on observe → pièges → exercice*.

---

## Sommaire

- [0. Le plan et les choix techniques](#0-le-plan-et-les-choix-techniques)
- [1. Mise en place de l'environnement](#1-mise-en-place-de-lenvironnement)
- [2. Charger un PDF : l'objet `Document`](#2-charger-un-pdf--lobjet-document)
- [3. Découper en chunks : le *text splitter*](#3-découper-en-chunks--le-text-splitter)
- [4. Les embeddings : du texte aux vecteurs](#4-les-embeddings--du-texte-aux-vecteurs)
- [5. Indexer dans Chroma et rechercher](#5-indexer-dans-chroma-et-rechercher)
- [6. Brancher le LLM : la chaîne LCEL](#6-brancher-le-llm--la-chaîne-lcel)
- [7. Évaluer le RAG](#7-évaluer-le-rag)
- [Bilan de la V1](#bilan-de-la-v1)
- [8. V2 — Le RAG en graphe LangGraph](#8-v2--le-rag-en-graphe-langgraph)
- [9. V3.1 — Le correcteur de pertinence (sortie structurée)](#9-v31--le-correcteur-de-pertinence-sortie-structurée)
- [10. V3.2 — Le graphe correctif : décisions et boucle](#10-v32--le-graphe-correctif--décisions-et-boucle)
- [11. V3.3 — Le routeur (Adaptive RAG)](#11-v33--le-routeur-adaptive-rag)
- [12. V3.4 — Évaluer la V3 et comparer à la V1](#12-v34--évaluer-la-v3-et-comparer-à-la-v1)
- [Bilan de la V3](#bilan-de-la-v3)
- [13. V3 bis — L'agent à outils (ReAct)](#13-v3-bis--lagent-à-outils-react)
- [14. V4.1 — Tracer avec LangFuse](#14-v41--tracer-avec-langfuse)
- [15. V4.2 — Dataset et expériences](#15-v42--dataset-et-expériences)
- [16. V4.3 — Le LLM juge de fidélité](#16-v43--le-llm-juge-de-fidélité)
- [Bilan de la V4](#bilan-de-la-v4)
- [Bilan général du projet](#bilan-général-du-projet)
- [17. Piste 1.1 — Découpage structurel par article](#17-piste-11--découpage-structurel-par-article)
- [18. Piste 1.2 — La recherche hybride (un résultat négatif)](#18-piste-12--la-recherche-hybride-un-résultat-négatif)
- [19. Piste 1.3 — Filtre de métadonnée et bilan de la piste 1](#19-piste-13--filtre-de-métadonnée-et-bilan-de-la-piste-1)
- [20. Production — Cadrage et documentation d'architecture](#20-production--cadrage-et-documentation-darchitecture)
- [21. P0 — Prérequis : outils, identité AWS, vérifications](#21-p0--prérequis--outils-identité-aws-vérifications)
- [22. P1.1 — Le paquet de production `rag_app`](#22-p11--le-paquet-de-production-rag_app)
- [23. P1.2 — Choisir l'embedding Bedrock par la mesure](#23-p12--choisir-lembedding-bedrock-par-la-mesure)
- [24. P1.3 — Choisir le modèle de génération : qualité, fidélité, latence, coût](#24-p13--choisir-le-modèle-de-génération--qualité-fidélité-latence-coût)
- [25. P1.4 — Le point d'entrée Lambda](#25-p14--le-point-dentrée-lambda)
- [26. P2.1 — Outillage IaC et contrôles automatiques](#26-p21--outillage-iac-et-contrôles-automatiques)
- [27. P2.2 — Le bootstrap de l'état Terraform](#27-p22--le-bootstrap-de-létat-terraform)
- [28. P2.3 — Premier module et première couche : la base vectorielle](#28-p23--premier-module-et-première-couche--la-base-vectorielle)
- [29. P2.4 — Ingestion dans S3 Vectors et équivalence avec Chroma](#29-p24--ingestion-dans-s3-vectors-et-équivalence-avec-chroma)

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
| Recherche | k = 1 (au départ k = 4) | Meilleur score mesuré par l'évaluation (section 7) |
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

**Scripts :** [`loader.py`](loader.py) (le loader, réutilisé par les étapes suivantes) et [`01_load.py`](01_load.py) (l'exploration) — **Exécution :** `uv run python 01_load.py`

> 💡 Le loader a été extrait dans `loader.py` car un fichier dont le nom commence par un chiffre (`01_load.py`) **ne peut pas être importé** en Python (`import 01_load` est une erreur de syntaxe).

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

## 3. Découper en chunks : le *text splitter*

**Script :** [`02_split.py`](02_split.py) — **Exécution :** `uv run python 02_split.py`

### Concept : pourquoi découper ?

On ne vectorise pas une page entière (et encore moins le document entier), pour deux raisons :

1. **Précision de la recherche.** Un embedding résume *tout* le texte en un seul vecteur. Plus le texte est long et couvre de sujets, plus ce vecteur est « moyen » et flou. Un petit chunk sur un seul sujet donne un vecteur net, facile à retrouver.
2. **Économie de contexte.** On ne veut injecter dans le prompt du LLM que les passages utiles.

Mais **trop petit, c'est pire** : « *Il est élu pour cinq ans* » ne dit pas *qui*. Le chunk doit rester compréhensible seul.

### Les deux paramètres clés

| Paramètre | Rôle | Trop petit | Trop grand |
|---|---|---|---|
| `chunk_size` | Taille max d'un chunk (en caractères) | Perte de contexte | Recherche floue, prompt chargé |
| `chunk_overlap` | Caractères répétés entre deux chunks voisins | Une idée coupée à la frontière est perdue | Doublons, index plus gros |

Règle de départ courante : `chunk_size` ≈ 500–1500, `chunk_overlap` ≈ 10–20 % de `chunk_size`.

### Comment fonctionne `RecursiveCharacterTextSplitter`

Il essaie de couper aux **frontières naturelles** du texte, dans cet ordre :

```
"\n\n" (paragraphe) → "\n" (ligne) → " " (mot) → "" (caractère)
```

Il ne passe au séparateur suivant que si le morceau dépasse encore `chunk_size`. Résultat : les chunks respectent au mieux la structure du texte.

### Code clé

```python
from langchain_text_splitters import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=150,
    add_start_index=True,   # position du chunk dans la page → metadata["start_index"]
)
chunks = splitter.split_documents(pages)   # list[Document] → list[Document]
```

> Le splitter prend des `Document` et rend des `Document` : **la même structure circule partout**.

### Ce qu'on observe

```
40 pages → 117 chunks
Taille des chunks : min 150, moyenne 807, max 998     ← jamais au-dessus de 1000

Chunk n°30 → metadata : {'source': 'data/constitution.pdf', 'page': 11, 'start_index': 831}
```

1. **Les métadonnées sont héritées.** Chaque chunk garde `source` et `page` de sa page d'origine, et gagne `start_index`. C'est ce qui permettra de citer « page 11 ».
2. **Le chevauchement sauve un article.** Le chunk 30 se termine par le *titre* `ARTICLE 35. La déclaration de guerre est autorisée par le Parlement.`, et le reste de l'article est dans le chunk 31. Grâce aux 150 caractères d'overlap, le chunk 31 **recommence par ce titre** : il reste compréhensible seul.
   ```
   ... fin du chunk 30   : "...injonctions à son égard. ARTICLE 35. La déclaration de guerre est autorisée par le Parlement."
   début du chunk 31 ... : "son égard. ARTICLE 35. La déclaration de guerre est autorisée par le Parlement. Le Gouvernement..."
   ```
3. **Un chunk peut mélanger plusieurs sujets.** Le chunk 30 contient la fin de l'article 34, tout l'article 34-1 et le début de l'article 35. Le splitter compte des caractères, il ne « comprend » pas qu'un article est une unité de sens. → C'est exactement ce que le **découpage par article** (exercice prévu plus tard) cherchera à corriger.
4. **Des chunks minuscules (150 caractères)** apparaissent en fin de page : le découpage se fait page par page, donc un chunk ne traverse jamais une frontière de page.
5. **Des artefacts subsistent** : `c omplétées`, `Gouve rnement`. Les modèles d'embedding y sont assez robustes, mais c'est du bruit.

### Pièges

- **Les chunks ne traversent pas les pages.** Un article à cheval sur deux pages est coupé en deux sans overlap entre les deux morceaux. Alternative : concaténer toutes les pages avant de découper (mais on perd alors le numéro de page simple).
- `chunk_size` se compte **en caractères**, pas en tokens (environ 1 token ≈ 4 caractères en français).

### Exercices

1. Passe `CHUNK_SIZE` à **200** puis à **3000**. Combien de chunks obtiens-tu ? Lis le chunk n°30 : est-il encore compréhensible seul ? Couvre-t-il un ou plusieurs sujets ?
2. Mets `CHUNK_OVERLAP = 0` et regarde à nouveau la frontière entre les chunks 30 et 31. Que devient l'article 35 ?
3. Question de réflexion : pour la question *« Qui autorise la déclaration de guerre ? »*, quel chunk aimerais-tu que la recherche ramène ? Et pour *« Que dit l'article 34-1 ? »* ?

### Résultats des exercices

| `chunk_size` | `chunk_overlap` | Nombre de chunks | Observation |
|---|---|---|---|
| 200 | 150 | 1006 | Incompréhensible seul. Ex. chunk 30 : *« Ils contribuent à la mise en œuvre du principe énoncé… »* → **qui** « ils » ? (les partis politiques, art. 4 — mais le chunk ne le dit pas) |
| 1000 | 150 | 117 | Bon compromis : un ou deux articles par chunk |
| 3000 | 150 | 41 | ≈ 1 chunk par page (seule la page 27 dépasse 3000 caractères) : on ne découpe quasiment plus, chaque chunk mélange de nombreux articles |
| 1000 | 0 | 111 | Voir ci-dessous |

**Le piège de l'exercice 2 (overlap = 0).** L'article 35 semble « absent » des chunks 30 et 31, mais il n'a pas disparu : changer un paramètre **redécoupe tout le document**, donc **les numéros de chunks changent**. L'article 35 se trouve désormais dans le chunk 29, qui se termine au milieu d'une phrase (*« …de faire intervenir les forces »*). La suite de l'article commence le chunk suivant **sans son titre** : sans overlap, ce morceau ne dit plus de quel article il parle.

> **Leçons :**
> 1. Un numéro de chunk n'est pas un identifiant stable : on repère un passage par son **contenu** ou ses **métadonnées** (`page`, `start_index`), jamais par sa position dans la liste.
> 2. L'overlap sert à ce qu'un chunk coupé en plein milieu garde un peu du contexte qui le précède.

---

## 4. Les embeddings : du texte aux vecteurs

**Script :** [`03_embeddings.py`](03_embeddings.py) — **Exécution :** `uv run python 03_embeddings.py` (Ollama doit tourner)

### Concept : qu'est-ce qu'un embedding ?

Un **embedding** est la traduction d'un texte en **liste de nombres** (un vecteur) par un modèle entraîné pour que :

> **des textes de sens proche → des vecteurs proches**, même s'ils n'ont aucun mot en commun.

Chaque nombre est une coordonnée dans un espace à N dimensions. On ne peut pas interpréter une dimension isolément (« la 42ᵉ = la guerre » n'existe pas) : c'est la **position globale** du vecteur qui encode le sens.

### Mesurer la proximité : la similarité cosinus

On compare deux vecteurs par l'**angle** entre eux :

```
cos(a, b) = (a · b) / (‖a‖ × ‖b‖)
```

| Valeur | Signification |
|---|---|
| ≈ 1 | Même direction → même sens |
| ≈ 0 | Directions indépendantes → aucun rapport |

`bge-m3` produit des vecteurs **normalisés** (norme = 1), donc la similarité cosinus se réduit au simple produit scalaire `a · b`.

### Code clé

```python
from langchain_ollama import OllamaEmbeddings

embeddings = OllamaEmbeddings(model="bge-m3")
q_vec  = embeddings.embed_query("Qui autorise la guerre ?")          # pour la QUESTION
p_vecs = embeddings.embed_documents(["...", "...", "..."])            # pour les PASSAGES à indexer
```

> `embed_query` et `embed_documents` sont séparés car certains modèles encodent différemment une question et un document (préfixes du type `query:` / `passage:`). Avec `bge-m3` c'est identique, mais garder la distinction rend le code portable vers un autre modèle.

### Ce qu'on observe

```
Dimension du vecteur : 1024                   ← chaque texte devient 1024 nombres
Norme : 1.0                                   ← vecteurs normalisés

Question : 'Qui autorise la guerre ?'
  0.727  La déclaration de guerre est autorisée par le Parlement.              ← la réponse
  0.507  Le Président de la République est le chef des armées.                 ← sujet voisin (militaire)
  0.376  Le Président de la République est élu pour cinq ans...                ← autre sujet
  0.285  Pour réussir une pâte à crêpes, laissez-la reposer une heure.         ← hors sujet

Question : "Combien de temps dure le mandat du chef de l'État ?"
  0.642  Le Président de la République est élu pour cinq ans...                ← la réponse, AUCUN mot commun !
  0.532  La durée des pouvoirs de chaque assemblée est fixée par la loi...     ← piège lexical ("durée")
  0.445  Le Premier ministre dirige l'action du Gouvernement.
```

1. **Le sens l'emporte sur les mots.** « chef de l'État » ≈ « Président de la République », « combien de temps dure le mandat » ≈ « élu pour cinq ans ». Le modèle le sait, alors qu'une recherche par mots-clés (comme `Ctrl+F`) aurait échoué, et serait même tombée dans le piège « durée » de l'article 25.
2. **C'est un classement, pas un vrai/faux.** Même la recette de crêpes obtient 0.285, pas 0 : les scores ne valent que **relativement les uns aux autres**. On ne peut pas fixer un seuil universel du type « au-dessus de 0.5 = pertinent ».
3. **Les écarts peuvent être faibles** (0.642 contre 0.532). Sur 117 chunks, un chunk « voisin » peut passer devant le bon : c'est pour ça qu'on récupère **k = 4** chunks et non un seul.

### Pièges

- **Il faut le même modèle à l'indexation et à la question.** Des vecteurs de `bge-m3` et d'un autre modèle vivent dans des espaces différents : les comparer n'a aucun sens. Changer de modèle d'embedding ⇒ **ré-indexer tout le corpus**.
- **Ollama doit tourner** (`ollama serve`, ou l'application ouverte), sinon on obtient une erreur de connexion sur `localhost:11434`.

### Exercices

1. Ajoute ta propre question et 3 ou 4 passages de la Constitution (dont un « piège » qui partage des mots sans répondre). Le bon passage arrive-t-il premier ?
2. Pose la même question **en anglais** (*« Who authorizes war? »*). `bge-m3` est multilingue : que deviennent les scores ?
3. Compare `"Le Président est élu pour cinq ans"` avec `"Le Président n'est pas élu pour cinq ans"`. Le score est-il proche de 1 ? Qu'est-ce que ça t'apprend sur les limites des embeddings ?

### Résultats des exercices

**Multilingue :** les scores sont quasi identiques en français et en anglais.

```
"Qui autorise la guerre ?"  → [0.727, 0.507, 0.376, 0.285]
"Who authorizes war?"       → [0.729, 0.520, 0.373, 0.253]
```

`bge-m3` projette les langues dans **le même espace de sens** : une question en anglais retrouve un passage en français. Notre RAG pourrait donc répondre à des questions posées en anglais sans rien changer.

**Négation et chiffres :** les embeddings sont presque aveugles aux deux.

```
"Le Président est élu pour cinq ans"  vs  "...n'est PAS élu pour cinq ans"  → 0.890
"Le Président est élu pour cinq ans"  vs  "...est élu pour SEPT ans"        → 0.915
```

Deux phrases **contradictoires** sont jugées presque identiques ! Un embedding capture **le sujet** (« la durée du mandat présidentiel »), pas **la vérité précise** de ce qui est affirmé.

> **Leçon clé pour le RAG — la division du travail :**
> - Le **retriever** (embeddings) trouve les passages qui **parlent du bon sujet**. Il est rapide mais grossier.
> - Le **LLM** **lit** ces passages et en extrait le fait précis (cinq ans, pas sept ; autorisé, pas interdit).
>
> C'est pour ça qu'on ne se contente pas de renvoyer le chunk le mieux classé : il faut un LLM pour comprendre ce qu'il dit.

---

## 5. Indexer dans Chroma et rechercher

**Scripts :**
- [`config.py`](config.py) : réglages partagés (modèles, dossier Chroma, k…)
- [`ingest.py`](ingest.py) : **phase 1, l'indexation** → `uv run python ingest.py`
- [`04_search.py`](04_search.py) : recherche seule, sans LLM → `uv run python 04_search.py` ou `uv run python 04_search.py "ta question"`

### Concept : la base vectorielle

Une **base vectorielle** stocke, pour chaque chunk : **le vecteur + le texte + les métadonnées**. Sa seule opération vraiment importante :

> « Voici un vecteur de question → donne-moi les **k** vecteurs stockés les plus proches. »

Comparer la question aux 117 chunks un par un serait facile, mais sur des millions de chunks ce serait trop lent. Chroma utilise un index **HNSW** (*Hierarchical Navigable Small World*), un graphe qui trouve les plus proches voisins **approximativement** mais très vite. C'est la recherche **ANN** (*Approximate Nearest Neighbors*).

**Chroma** est une base vectorielle « embarquée » : pas de serveur, juste un dossier (`chroma_db/`, avec un fichier SQLite et les fichiers de l'index).

### Pourquoi `config.py` ?

`ingest.py` et `query.py` doivent utiliser **exactement le même modèle d'embedding** (cf. section 4). Centraliser les réglages dans un seul fichier rend l'erreur impossible.

### Code clé — indexer (`ingest.py`)

```python
shutil.rmtree(CHROMA_DIR, ignore_errors=True)    # repartir de zéro (sinon : doublons !)

vector_store = Chroma.from_documents(
    documents=chunks,
    embedding=OllamaEmbeddings(model="bge-m3"),
    collection_name="constitution",
    persist_directory="chroma_db",                  # ← sauvegarde sur disque
    collection_metadata={"hnsw:space": "cosine"},   # ← distance cosinus (L2 par défaut)
)
```

`from_documents` fait tout : appeler `bge-m3` sur chaque chunk, puis écrire vecteurs, textes et métadonnées.

### Code clé — rechercher (`04_search.py`)

```python
vector_store = Chroma(                              # ROUVRIR la base, sans rien re-vectoriser
    collection_name="constitution",
    embedding_function=OllamaEmbeddings(model="bge-m3"),   # sert uniquement à vectoriser la QUESTION
    persist_directory="chroma_db",
)
results = vector_store.similarity_search_with_score(question, k=4)   # → [(Document, distance), ...]
```

⚠️ Chroma renvoie une **distance**, pas une similarité : **plus petit = plus proche**. En mode cosinus, `similarité = 1 − distance`.

### Ce qu'on observe

```
40 pages → 117 chunks → 117 chunks indexés     en ~8 s, 2,5 Mo sur disque

Question : Qui autorise la déclaration de guerre ?
  #1  page 11  similarité 0.705  | ...ARTICLE 35. La déclaration de guerre est autorisée par le Parlement...   ✅
  #2  page 11  similarité 0.570  | ...objectifs de dépenses... lois de programmation...                         (bruit)
  #3  page 18  similarité 0.547  | ...ARTICLE 52. Le Président de la République négocie et ratifie les traités  (voisin)
  #4  page  6  similarité 0.537  | ...ARTICLE 14...                                                              (bruit)

Question : Combien de temps dure le mandat du chef de l'État ?
  #1  page  3  similarité 0.651  | ARTICLE 6. Le Président de la République est élu pour cinq ans...           ✅

Question : Le droit à l'avortement est-il dans la Constitution ?
  #1  page 11  similarité 0.554  | ...de l'enseignement ; de la préservation de l'environnement...              ✅ (contient l'IVG)
```

1. **Les 3 questions trouvent le bon passage en #1**, avec la bonne page (11, 3, 11) : la citation de source fonctionnera.
2. **« avortement » retrouve « interruption volontaire de grossesse »**, alors que le mot n'apparaît nulle part. Mais le score est plus faible (0.554) : l'article 34 est une **longue énumération** (enseignement, environnement, sécurité sociale, IVG…). Le chunk parle de beaucoup de sujets, donc son vecteur est « dilué ».
3. **Les chunks #2 à #4 sont souvent du bruit.** Le retriever renvoie **toujours** k résultats, même quand un seul est utile. Le LLM devra savoir les ignorer.
4. **Pollution par les en-têtes** : `8 mars 2024 11` (date + numéro de page) apparaît au début de **40 chunks sur 117**. Ce texte n'a aucun sens pour la recherche. Un nettoyage dans le loader l'éliminerait.
5. **La recherche est rapide** : les chunks sont déjà vectorisés. Seule la question passe par `bge-m3`.

### Pièges

- **Relancer l'indexation sans vider la base crée des doublons.** `from_documents` **ajoute** à la collection existante. D'où le `shutil.rmtree` au début de `ingest.py`.
- **Changer de `chunk_size` ou de modèle d'embedding ⇒ relancer `ingest.py`**, sinon la base contient l'ancienne version.
- **Le retriever ne dit jamais « je n'ai rien trouvé ».** Même pour une question hors sujet, il renvoie les k chunks « les moins éloignés ».

### Exercices

1. Pose tes propres questions : `uv run python 04_search.py "Comment est révisée la Constitution ?"`. La bonne page arrive-t-elle en #1 ?
2. Pose une **question piège hors corpus** : `uv run python 04_search.py "Qui a gagné la Coupe du monde de football 2018 ?"`. Que renvoie le retriever ? Quels scores ? Qu'est-ce que ça implique pour le prompt du LLM ?
3. Commente la ligne `shutil.rmtree(...)` dans `ingest.py`, lance-le deux fois, puis regarde le nombre de chunks indexés. (Pense à décommenter et relancer après !)

### Résultats des exercices

**1. « Comment est révisée la Constitution ? »** → #1 : page 33, `Titre XVI DE LA REVISION — ARTICLE 89` (similarité 0.702).

L'aperçu de 160 caractères ne montre que le début (*« L'initiative de la révision appartient… »*) et semble ne pas répondre. Mais le chunk complet (935 caractères) contient **toute la procédure** : vote des deux assemblées en termes identiques, puis référendum **ou** Congrès à la majorité des trois cinquièmes.

> **Leçon :** le retriever renvoie des **passages**, pas des **réponses**. Lire et synthétiser le passage, c'est précisément le travail du LLM (étape suivante).

**2. « Qui a gagné la Coupe du monde de football 2018 ? »** → 4 chunks sans aucun rapport (préambule de 1946, article 2 sur le drapeau…).

| Type de question | Similarité du #1 |
|---|---|
| Questions sur la Constitution | 0.55 – 0.72 |
| Question hors corpus | **0.387** |

Le retriever renvoie quand même k = 4 chunks : il **ne sait pas dire « rien trouvé »**. Le score est nettement plus bas, mais il n'existe pas de seuil universel (cf. section 4).

> **Conséquence pour le prompt :** le LLM recevra ces 4 chunks hors sujet. Or `qwen3:8b` **connaît** la réponse (la France) grâce à son entraînement : sans consigne, il répondrait « la France », une réponse juste mais **qui ne vient pas des documents**. Dans un RAG, c'est une faute : on ne peut plus distinguer ce qui est sourcé de ce qui est inventé. Le prompt devra donc exiger : *« réponds uniquement à partir du contexte ; si le contexte ne contient pas la réponse, dis que tu ne sais pas »*.

---

## 6. Brancher le LLM : la chaîne LCEL

**Script :** [`query.py`](query.py) — **phase 2 du RAG**

```bash
uv run python query.py                  # boucle de questions interactive
uv run python query.py -v               # mode verbeux : affiche les chunks récupérés et leurs scores
uv run python query.py -v "ta question" # une question ponctuelle
```

### Concept 1 : le prompt RAG

Le prompt assemble trois éléments :

```
┌─ SYSTEM ───────────────────────────────────────────────────────────┐
│ Consigne : rôle, « réponds UNIQUEMENT à partir du contexte »,      │
│ « sinon dis : Je ne sais pas… », « cite les pages »                 │
│                                                                     │
│ Contexte :                                                          │
│ [page 11]  ...ARTICLE 35. La déclaration de guerre est autorisée... │  ← les k chunks
│ [page 11]  ...                                                      │     récupérés
│ [page 18]  ...                                                      │
├─ HUMAN ────────────────────────────────────────────────────────────┤
│ Qui autorise la déclaration de guerre ?                             │  ← la question
└─────────────────────────────────────────────────────────────────────┘
```

`ChatPromptTemplate` est un **gabarit** : `{context}` et `{question}` sont remplis à chaque appel. Chaque chunk est préfixé par `[page N]` : c'est ce qui permet au LLM de **citer ses sources**.

### Concept 2 : LCEL (LangChain Expression Language)

LCEL enchaîne des briques avec l'opérateur `|`, comme les pipes Unix : **la sortie d'une étape devient l'entrée de la suivante**. Toutes les briques (retriever, prompt, LLM, parser) sont des **Runnables** : elles ont les mêmes méthodes `.invoke()`, `.stream()` et `.batch()`.

```python
rag_chain = (
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)
answer = rag_chain.invoke("Qui autorise la déclaration de guerre ?")
```

Ce qui se passe, étape par étape :

```
"Qui autorise... ?"
   │
   ├──► retriever ──► [Document, Document, Document, Document] ──► format_docs ──► "[page 11]\n..."  → context
   └──► RunnablePassthrough ──► "Qui autorise... ?"                                                  → question
   │
   ▼  {"context": "...", "question": "..."}
prompt  ──► liste de messages (system + human)
   ▼
llm     ──► AIMessage(content="La déclaration de guerre est autorisée par le Parlement (page 11).")
   ▼
StrOutputParser ──► "La déclaration de guerre est autorisée par le Parlement (page 11)."
```

| Brique | Rôle |
|---|---|
| Le dictionnaire `{...}` | Exécute ses branches **en parallèle** sur la même entrée et produit un dictionnaire (devient un `RunnableParallel`) |
| `RunnablePassthrough()` | Laisse passer l'entrée telle quelle (ici, la question) |
| `retriever` | `vector_store.as_retriever(search_kwargs={"k": 4})` : question → liste de `Document` |
| `format_docs` | Une simple fonction Python, convertie automatiquement en Runnable |
| `StrOutputParser()` | Extrait le texte de l'`AIMessage` renvoyé par le LLM |

### Concept 3 : les réglages du LLM

```python
llm = ChatOllama(model="qwen3:8b", temperature=0, reasoning=False)
```

- **`temperature=0`** : le LLM choisit toujours le mot le plus probable, ce qui donne des réponses stables et factuelles. Une température plus haute (0.7–1) apporte de la variété, utile pour la créativité mais pas pour du factuel.
- **`reasoning=False`** : désactive le mode « réflexion » de Qwen3. Mesure : **~6 s → ~0,5 s** pour la même réponse simple. Pour reformuler un passage déjà trouvé, la réflexion n'apporte presque rien.
- **`.stream()`** au lieu de `.invoke()` : la réponse s'affiche mot par mot, au fil de la génération.

### Ce qu'on observe

| Question | Réponse | Verdict |
|---|---|---|
| Qui autorise la déclaration de guerre ? | « Le Parlement (page 11). » | ✅ |
| Comment est révisée la Constitution ? | Initiative, vote des deux assemblées, référendum (page 33) | ⚠️ **Incomplet** |
| Le droit à l'avortement est-il dans la Constitution ? | « Oui […] la liberté garantie à la femme d'avoir recours à une IVG (page 11). » | ⚠️ **Nuance** |
| Qui a gagné la Coupe du monde 2018 ? | « Je ne sais pas : cette information n'est pas dans la Constitution. » | ✅ Le prompt fonctionne |

1. **Le prompt anti-hallucination fonctionne.** `qwen3:8b` connaît la réponse (la France), mais il respecte la consigne et refuse de répondre hors contexte.
2. **Échec de génération (révision).** Le chunk de la page 33 contenait **toute** la procédure, y compris l'alternative du **Congrès à la majorité des trois cinquièmes**. Le LLM l'a omise. La recherche a réussi, c'est la génération qui est incomplète : la consigne « concise » et un modèle de 8B ont fait couper une partie importante. C'est exactement la distinction *échec de recherche* / *échec de génération* vue au départ.
3. **La reformulation peut trahir le texte (avortement).** La Constitution parle de **« liberté garantie »**, pas de **« droit »**. Cette différence a fait l'objet d'un vrai débat parlementaire en 2024. Le LLM a repris le mot de la question (« droit ») au lieu du terme exact. Une réponse peut avoir l'air juste tout en étant imprécise.
4. **Temps** : ~26 s pour 4 questions, chargement du modèle compris. Le premier appel est lent (Ollama charge `qwen3:8b` en mémoire), les suivants prennent quelques secondes.

### Pièges

- **Le mode verbeux refait la recherche** (`similarity_search_with_score`) uniquement pour afficher les scores, car le retriever renvoie des `Document` sans score. C'est un appel d'embedding de plus, négligeable ici.
- **Les accolades dans le prompt** : `{context}` et `{question}` sont des variables. Pour écrire une vraie accolade dans le texte du prompt, il faut la doubler : `{{` `}}`.
- **Ne pas confondre** `retriever` (Runnable : question → documents) et `vector_store` (la base elle-même).

### Exercices

1. **Retirer le garde-fou.** Supprime les deux lignes « Réponds UNIQUEMENT… » et « Si le contexte ne contient pas… » du prompt, puis repose la question de la Coupe du monde. Que répond le LLM ?
2. **Agir sur l'incomplétude.** Pour « Comment est révisée la Constitution ? », remplace « de façon concise » par « de façon complète » dans le prompt. Le Congrès apparaît-il ?
3. **Question à fausse prémisse.** Pose : *« Pourquoi le mandat du Président de la République est-il de sept ans ? »* (il est de cinq ans depuis 2000). Le LLM corrige-t-il la prémisse ou invente-t-il une justification ?
4. Lance le mode interactif `uv run python query.py -v` et pose 3 questions de ton choix.

*(Pense à remettre le prompt d'origine après les exercices 1 et 2.)*

### Résultats des exercices (et expériences complémentaires)

**Exercice 2 — « de façon complète » ne suffit pas.** La bonne page (33) est citée, mais le Congrès reste absent. Pour comprendre, on a testé plusieurs variantes sur la même question :

| Variante | Congrès (3/5) mentionné ? | Remarque |
|---|---|---|
| Prompt « concise », k = 4 (référence) | ❌ | |
| Prompt « complète », k = 4 | ❌ | Changer un mot de la consigne ne change rien |
| Prompt « complète », **k = 1** | ✅ | Recopie l'article 89 presque intégralement |
| Prompt « complète », k = 4, **`reasoning=True`** | ✅ | Mais **hallucination** : *« la Chambre des députés et le Sénat »* |
| **Question plus précise** (« toutes les étapes et les différentes voies »), k = 4 | ✅ | |

> **Leçons :**
> 1. **Le bruit distrait les petits modèles.** Avec k = 4, les 3 chunks hors sujet (articles 55, 11, Conseil constitutionnel) « diluent l'attention » du LLM, qui résume trop vite le bon chunk. Avec k = 1, il ne voit que l'article 89 et le restitue en entier. C'est le **compromis de k** : plus de chunks donnent plus de chances d'avoir la bonne info (*rappel*), mais aussi plus de bruit (*précision*). Remèdes classiques : un meilleur découpage, un **reranker** (un modèle qui re-trie les chunks récupérés), ou un modèle plus gros.
> 2. **La réflexion peut faire fuiter les connaissances du modèle.** Avec `reasoning=True`, la réponse est complète… mais parle de « Chambre des députés », un terme qui n'existe pas dans la Constitution de 1958 (c'est l'**Assemblée nationale**). En « réfléchissant », le modèle a mélangé le contexte avec sa mémoire. Plus de réflexion ne garantit pas plus de fidélité au contexte.
> 3. **La formulation de la question compte.** Une question qui demande explicitement « les différentes voies » obtient une réponse complète. En V3 (RAG agentique), on fera **reformuler la question** par le LLM avant la recherche.

**Exercice 3 — fausse prémisse : « Je ne sais pas ».**

Le retriever fait son travail : **l'article 6 (« élu pour cinq ans ») arrive en #1** (similarité 0.707). L'échec vient donc de la **génération**. Le LLM applique la règle de refus à la lettre : la Constitution ne dit pas *pourquoi* le mandat serait de sept ans, donc il refuse, au lieu de corriger la prémisse (« le mandat est de cinq ans, page 3 »).

On a essayé d'ajouter au prompt : *« Si la question repose sur une affirmation fausse d'après le contexte, corrige-la »*. **Aucun effet** avec `qwen3:8b`.

> **Leçons :**
> - Une réponse « Je ne sais pas » est **sûre** (pas d'hallucination) mais pas **utile**. Un bon RAG doit trouver l'équilibre.
> - Le *prompt engineering* a ses limites sur un modèle de 8B : certaines consignes fines ne sont pas suivies. Les solutions passent par un modèle plus capable, ou par une **architecture** qui ajoute une étape de vérification. C'est l'un des objectifs du RAG agentique (V3).

**Décision :** on garde k = 4 et le prompt actuel pour l'instant. Le script d'évaluation (étape suivante) permettra de **mesurer** l'effet de k sur l'ensemble des questions, au lieu de juger sur un seul exemple.

---

## 7. Évaluer le RAG

**Fichiers :**
- [`eval_questions.json`](eval_questions.json) : 13 questions de référence (10 factuelles, 3 pièges)
- [`evaluate.py`](evaluate.py) → `uv run python evaluate.py` (k de `config.py`) ou `uv run python evaluate.py 1` (k = 1)

`query.py` expose maintenant `build_rag_chain(k)` pour que l'évaluation puisse faire varier k sans dupliquer la chaîne.

### Concept : pourquoi un jeu de référence ?

Sans mesure, chaque modification (k, découpage, prompt, modèle) se juge « à l'impression » sur 2 ou 3 questions. On risque alors d'améliorer un cas en en dégradant trois autres sans le voir. Un **jeu de référence** (*golden set*) fixe des questions dont on connaît la réponse et la source, et permet de **comparer objectivement** deux configurations.

Chaque question du JSON contient :

```json
{
  "id": "mandat-president",
  "type": "factuel",                       // ou "piège"
  "question": "Combien de temps dure le mandat du Président de la République ?",
  "expected_pages": [3],                   // où se trouve la réponse  → évalue la RECHERCHE
  "expected_keywords": ["cinq ans"],       // ce que la réponse doit contenir → évalue la GÉNÉRATION
  "note": "Article 6"
}
```

> Les pages attendues ont été **calculées en cherchant la phrase clé dans le texte du PDF**, pas devinées. Un jeu de référence faux fausse toutes les mesures.

### Les métriques

| Métrique | Étape évaluée | Définition |
|---|---|---|
| **Hit@k** | Recherche | % de questions dont la bonne page est parmi les k chunks récupérés |
| **MRR** (*Mean Reciprocal Rank*) | Recherche | Moyenne de 1/rang de la première bonne page (rang 1 → 1, rang 2 → 0.5, absente → 0). Récompense le fait d'être **en haut** du classement |
| **Mots-clés** | Génération | % de réponses contenant tous les mots-clés attendus. Grossier mais automatique : à compléter par une lecture humaine |
| **Citations** | Génération | % de réponses dont les pages citées « (page N) » sont toutes correctes |

Séparer les métriques de recherche et de génération permet de savoir **où** agir : si Hit@k est bas, il faut travailler le découpage, les embeddings ou k ; si Hit@k est bon mais la génération mauvaise, il faut travailler le prompt ou le modèle.

### Ce qu'on observe : comparaison de k

| k | Hit@k | MRR | Mots-clés | Citations correctes | Durée |
|---|---|---|---|---|---|
| **1** | 91 % | 0.91 | **85 %** (11/13) | **9/9** | 28 s |
| 2 | 91 % | 0.91 | 77 % (10/13) | 8/9 | 35 s |
| 4 | 91 % | 0.91 | 77 % (10/13) | 7/9 | 27 s |
| 8 | 91 % | 0.91 | 77 % (10/13) | 7/9 | 90 s |

1. **La recherche est excellente et stable.** Quand la bonne page est trouvée, elle est **toujours au rang 1** (MRR = Hit@k = 0.91). Augmenter k n'apporte donc **rien** à la recherche sur ce corpus, mais ajoute du bruit pour le LLM.
2. **Moins de bruit, meilleure génération.** k = 1 est la seule configuration qui restitue l'article 89 en entier (Congrès, trois cinquièmes) et cite toujours la bonne page. Cela confirme l'observation de la section 6.
3. **k = 8 est trois fois plus lent** : le prompt est deux fois plus long à lire pour le LLM.

### Les échecs, un par un

| Question | Type d'échec | Explication |
|---|---|---|
| *Que permet l'article 49 alinéa 3 ?* | **Recherche** | Pages récupérées : 28, 18, 29, 39, même avec k = 8. Les embeddings captent le **sens** mais sont mauvais sur les **identifiants exacts** (« 49 », « alinéa 3 »). En plus, l'alinéa 3 est en haut de la page 17, dans un chunk qui ne contient pas le titre « ARTICLE 49 » (coupure de page, cf. section 3). Remède classique : la **recherche hybride**, qui combine embeddings et recherche par mots-clés (BM25) |
| *Qui nomme le Premier ministre ?* (k ≥ 4) | **Citation** | Le LLM cite « page 8 » au lieu de page 4 : **8 est le numéro de l'article** ! |
| *Qui est le chef des armées ?* (k ≥ 2) | **Citation** | Cite « page 15 » au lieu de page 6 : **article 15**. Le LLM confond numéro d'article et numéro de page, d'autant plus qu'il y a de chunks (et donc de numéros) dans le contexte |
| *Comment est révisée la Constitution ?* (k ≥ 2) | **Génération incomplète** | Omet la voie du Congrès (cf. section 6) |
| *Pourquoi le mandat est-il de sept ans ?* | **Génération trop prudente** | Recherche OK (article 6 en #1), mais le LLM refuse au lieu de corriger (cf. section 6) |

> **Leçon majeure : une métrique ne voit que ce qu'elle mesure.** Avant d'ajouter le contrôle des citations, la question du Premier ministre était notée ✅ : le mot-clé « Président de la République » était bien présent… mais la source citée était fausse. C'est en **lisant les réponses** qu'on a découvert le problème, puis qu'on l'a automatisé. Il faut toujours lire un échantillon de réponses, même avec de bons scores.

### Pièges

- **13 questions, c'est peu.** Une question de plus ou de moins change le score de 8 %. Les écarts faibles ne sont pas significatifs, et il faut se méfier du *surapprentissage* du jeu de test (optimiser pour ces 13 questions plutôt que pour le cas général).
- **Le contrôle par mots-clés est fragile** : une réponse correcte formulée autrement (« IVG » au lieu de « grossesse ») serait notée ❌. En V4, LangFuse permettra d'utiliser un **LLM comme juge** (*LLM-as-judge*).

### Exercices

1. Ajoute 2 questions de ton choix dans `eval_questions.json` (cherche la page attendue avec `01_load.py`) et relance l'évaluation.
2. Pour l'échec du 49.3, lance `uv run python 04_search.py "Que permet l'article 49 alinéa 3 ?"` puis `uv run python 04_search.py "Le Gouvernement peut-il faire adopter une loi sans vote ?"`. Laquelle des deux formulations trouve la page 17 ?

### Décision : k = 1

`K = 1` dans [`config.py`](config.py) : c'est la configuration la mieux notée sur toutes les métriques.

- **Limite connue :** une réponse répartie sur deux chunks n'en recevra plus qu'un. Notre jeu de 13 questions ne contient pas ce cas.
- **Pour la suite :** en V3, le RAG agentique ajoutera une étape qui **évalue la pertinence de chaque chunk** avant la génération. On pourra alors remonter k sans subir le bruit.

---

## Bilan de la V1

**Tag git :** `v1` → `git checkout v1` pour revenir à cet état, `git diff v1 v2` pour comparer avec la suite.

### Reconstruire et utiliser le RAG

```bash
ollama pull bge-m3 && ollama pull qwen3:8b   # une seule fois
uv sync                                       # installe les dépendances dans .venv
uv run python ingest.py                       # phase 1 : indexation (≈ 8 s)
uv run python query.py -v                     # phase 2 : questions (mode verbeux)
uv run python evaluate.py                     # mesure de la qualité
```

### Architecture

```
ingest.py   loader.py ─► RecursiveCharacterTextSplitter ─► OllamaEmbeddings(bge-m3) ─► Chroma (chroma_db/)
query.py    question ─► retriever (k=1) ─► format_docs ─► ChatPromptTemplate ─► ChatOllama(qwen3:8b) ─► StrOutputParser
evaluate.py eval_questions.json ─► Hit@k, MRR, mots-clés, citations
config.py   réglages partagés
```

### Score de la V1

| Métrique | Score |
|---|---|
| Recherche — Hit@1 / MRR | 91 % / 0.91 |
| Génération — mots-clés | 85 % (11/13) |
| Citations correctes | 9/9 |
| Pièges hors corpus refusés | 2/2 |

### Les 10 leçons de la V1

1. Un RAG = **indexation** (une fois) + **question** (à chaque requête).
2. Tout circule sous forme de **`Document`** (texte + métadonnées). Les métadonnées permettent de **citer les sources**.
3. Un RAG n'est **jamais meilleur que ses documents** : vérifier la date et la qualité de l'extraction.
4. Le **chunking** est un compromis : trop petit, on perd le contexte ; trop grand, la recherche devient floue. L'**overlap** protège les frontières.
5. Les **embeddings** capturent le **sujet**, pas la **vérité** : ils sont aveugles à la négation et aux chiffres. Ils sont aussi mauvais sur les **identifiants exacts** (« article 49 alinéa 3 »).
6. Il faut **le même modèle d'embedding** à l'indexation et à la question.
7. Le retriever **ne dit jamais « rien trouvé »** : c'est au **prompt** d'imposer le refus.
8. **Plus de contexte n'est pas mieux** : le bruit distrait les petits LLM (k = 1 > k = 4 ici).
9. Le **mode réflexion** ralentit (×10) et peut faire **fuiter la mémoire du modèle** (« Chambre des députés »).
10. **Mesurer** plutôt que juger à l'impression, en séparant **recherche** et **génération**. Et **lire les réponses** : une métrique ne voit que ce qu'elle mesure.

### Problèmes connus (pistes pour la suite)

| Problème | Piste |
|---|---|
| Le 49.3 n'est pas retrouvé (identifiant exact) | Recherche hybride (BM25 + embeddings), découpage par article |
| Fausse prémisse → « Je ne sais pas » au lieu de corriger | Étape de vérification (V3), modèle plus capable |
| En-têtes « 8 mars 2024 N » dans 40 chunks | Nettoyage dans le loader |
| Confusion numéro d'article / numéro de page (k ≥ 2) | Étiqueter le contexte plus clairement (`[source : page 4]`) ou citer l'article |

---

## 8. V2 — Le RAG en graphe LangGraph

**Script :** [`graph_rag.py`](graph_rag.py) → `uv run python graph_rag.py "ta question"`
**Installation :** `uv add langgraph`

### Concept : pourquoi un graphe ?

La chaîne LCEL de la V1 est une **ligne droite** : `retriever | prompt | llm`. Elle ne sait pas faire :
- des **choix** : « si les documents ne sont pas pertinents, alors reformuler la question » ;
- des **boucles** : « chercher à nouveau, au maximum 3 fois » ;
- garder un **état** consultable entre les étapes : la question d'origine, la question reformulée, les documents, le nombre d'essais…

**LangGraph** modélise une application LLM comme un **graphe** : des **nœuds** (les étapes) reliés par des **arêtes** (les transitions), qui partagent un **état**. C'est la base de tous les **agents**.

### Les 3 concepts de LangGraph

| Concept | Ce que c'est | Dans notre RAG |
|---|---|---|
| **État** (*State*) | Un `TypedDict` : le dictionnaire partagé qui circule de nœud en nœud | `question`, `documents`, `answer` |
| **Nœud** (*Node*) | Une fonction Python `état → dict des clés modifiées` | `retrieve`, `generate` |
| **Arête** (*Edge*) | L'ordre d'exécution entre nœuds (fixe, ou conditionnel en V3) | `START → retrieve → generate → END` |

```mermaid
graph TD;
    START([START]) --> retrieve --> generate --> END([END]);
```

### Code clé

```python
class RAGState(TypedDict):          # 1. l'état
    question: str
    documents: list[Document]
    answer: str

def retrieve(state: RAGState) -> dict:          # 2. un nœud
    documents = vector_store.similarity_search(state["question"], k=K)
    return {"documents": documents}             # ← seulement ce qui change

builder = StateGraph(RAGState)                  # 3. le graphe
builder.add_node("retrieve", retrieve)
builder.add_node("generate", generate)
builder.add_edge(START, "retrieve")
builder.add_edge("retrieve", "generate")
builder.add_edge("generate", END)
graph = builder.compile()                       # → un Runnable : invoke, stream...

result = graph.invoke({"question": "..."})      # renvoie l'ÉTAT FINAL complet
result["answer"]
```

> **Règle d'or d'un nœud :** il **lit** l'état complet, mais **renvoie uniquement les clés qu'il modifie**. LangGraph **fusionne** ce dictionnaire dans l'état. Par défaut, une clé renvoyée **remplace** l'ancienne valeur.

### Ce qu'on observe

```
▶ nœud 'retrieve' a mis à jour : ['documents']
    page 11 | son égard. ARTICLE 35. La déclaration de guerre est autorisée par le Parlement...
▶ nœud 'generate' a mis à jour : ['answer']
    Le Parlement autorise la déclaration de guerre (page 11).

État final — clés : ['question', 'documents', 'answer']
```

1. **Même comportement que la V1** : mêmes documents, même réponse. On a changé l'**architecture**, pas la logique.
2. **`stream_mode="updates"`** montre l'exécution **nœud par nœud** : on voit ce que chaque étape a modifié. Très utile pour déboguer, et c'est exactement ce que LangFuse affichera en V4.
3. **L'état final contient tout** (question, documents, réponse) : plus besoin de refaire la recherche pour afficher les sources, contrairement au mode verbeux de `query.py`.
4. **`graph.get_graph().draw_mermaid()`** génère le schéma du graphe au format Mermaid (rendu automatique sur GitHub, ou dans VS Code avec une extension Mermaid).

### LCEL ou LangGraph ?

| | LCEL (V1) | LangGraph (V2) |
|---|---|---|
| Flux linéaire simple | ✅ Plus concis | Plus verbeux |
| Conditions, boucles, retours en arrière | ❌ | ✅ |
| État partagé et inspectable | ❌ | ✅ |
| Persistance, mémoire de conversation, humain dans la boucle | ❌ | ✅ |

**Honnêtement :** pour un RAG linéaire, LCEL suffit et LangGraph est plus verbeux. LangGraph devient indispensable dès qu'il y a des **décisions**, ce qui est l'objet de la V3. Les deux se combinent d'ailleurs : notre nœud `generate` contient une petite chaîne LCEL (`prompt | llm | StrOutputParser()`).

### Exercices

1. **Ajouter un nœud.** Crée un nœud `add_sources` placé entre `generate` et `END`, qui ajoute à la fin de la réponse une ligne `Sources : page X` construite à partir de `state["documents"]`. Il doit renvoyer `{"answer": ...}`. Modifie les arêtes en conséquence et regarde le schéma Mermaid.
2. **Un nœud peut modifier n'importe quelle clé.** Dans `retrieve`, renvoie aussi `"question": state["question"].upper()`. Que voit `generate` ? Pourquoi cette possibilité sera-t-elle essentielle en V3 (indice : reformulation) ?

### Solution de l'exercice 1 : le nœud `add_sources`

```python
def add_sources(state: RAGState) -> dict:
    pages = sorted({doc.metadata["page"] for doc in state["documents"]})   # set = sans doublons
    sources = ", ".join(f"page {page}" for page in pages)
    return {"answer": f"{state['answer']}\n\nSources : {sources}"}         # REMPLACE "answer"

builder.add_node("add_sources", add_sources)
builder.add_edge("generate", "add_sources")    # remplace l'ancienne arête generate → END
builder.add_edge("add_sources", END)
```

```mermaid
graph TD;
    START([START]) --> retrieve --> generate --> add_sources --> END([END]);
```

Exécution :

```
▶ nœud 'retrieve'    a mis à jour : ['documents']
▶ nœud 'generate'    a mis à jour : ['answer']      → "Le Parlement autorise la déclaration de guerre (page 11)."
▶ nœud 'add_sources' a mis à jour : ['answer']      → "... (page 11).\n\nSources : page 11"
```

**Les deux erreurs classiques (rencontrées lors du premier essai) :**

1. **Déclarer un nœud sans le relier.** `add_node` ne fait qu'**enregistrer** le nœud ; ce sont les **arêtes** qui définissent le parcours. Avec l'ancienne arête `generate → END` toujours en place, `add_sources` n'était jamais atteint, **et LangGraph n'affichait aucune erreur**. Réflexe : toujours vérifier le schéma Mermaid après avoir modifié le graphe.
2. **Utiliser une clé qui n'est pas dans l'état.** Lire `state["generation"]` alors que l'état définit `answer` provoque une `KeyError`. Beaucoup de tutoriels nomment ce champ `generation` : il faut toujours se référer à **son propre** `TypedDict`.

**Ce que montre l'exercice sur l'état :**
- Un nœud peut **lire** une clé écrite par un nœud précédent (`add_sources` lit `answer`, écrit par `generate`) : l'état est la **mémoire partagée** du graphe.
- Deux nœuds peuvent écrire la **même clé** : la dernière écriture **remplace** la précédente (comportement par défaut, appelé *reducer* par remplacement). En V3, on verra d'autres *reducers*, par exemple pour **accumuler** des messages au lieu de les remplacer.

### Solution de l'exercice 2 : un nœud qui modifie la question

```python
def retrieve(state: RAGState) -> dict:
    documents = vector_store.similarity_search(state["question"], k=K)
    return {"documents": documents, "question": state["question"].upper()}
```

```
▶ retrieve    a mis à jour : ['documents', 'question']     ← 2 clés modifiées
▶ generate    a mis à jour : ['answer']
▶ add_sources a mis à jour : ['answer']
Question dans l'état final : 'QUI AUTORISE LA DÉCLARATION DE GUERRE ?'
```

| Question | Réponse | Pourquoi |
|---|---|---|
| La recherche utilise quelle question ? | **L'originale** | `similarity_search` s'exécute avant le `return` : l'état n'est modifié **qu'à la fin** du nœud |
| `generate` reçoit quelle question ? | **En majuscules** | LangGraph fusionne le `return` dans l'état avant de passer au nœud suivant |
| Que contient l'état final ? | **La version en majuscules, l'originale est perdue** | *Reducer* par remplacement : l'état ne garde **pas d'historique** |

> **Deux règles de conception pour la V3 (reformulation de la question) :**
> 1. **La position du nœud compte.** Pour qu'une reformulation influence la recherche, elle doit être faite **dans un nœud placé avant** `retrieve` : `START → rewrite → retrieve → …`.
> 2. **Ne jamais écraser l'entrée de l'utilisateur.** Utiliser **deux clés** : `question` (l'originale, que le LLM doit traiter) et `search_query` (la version reformulée, pour la recherche).

---

## Bilan de la V2

**Tag git :** `v2` → `git diff v1 v2` montre tout ce que LangGraph a changé.

| Leçon | |
|---|---|
| Un graphe LangGraph = **état** (`TypedDict`) + **nœuds** (fonctions) + **arêtes** (ordre) | |
| Un nœud **lit tout l'état** et **renvoie uniquement ce qu'il modifie** | |
| Par défaut, une clé renvoyée **remplace** l'ancienne valeur (*reducer* par remplacement), sans historique | |
| `add_node` déclare, `add_edge` relie : **un nœud non relié est ignoré en silence** → vérifier le schéma Mermaid | |
| `stream_mode="updates"` montre l'exécution nœud par nœud | |
| Pour un flux linéaire, LCEL suffit ; LangGraph devient indispensable avec des **décisions** et des **boucles** | |

---

## 9. V3.1 — Le correcteur de pertinence (sortie structurée)

### Le plan de la V3 : un RAG correctif

Choix retenu : un **graphe correctif** dont les décisions sont **visibles et testables** (l'agent à outils, où le LLM décide de tout, viendra ensuite en contraste).

```
START → retrieve → grade_documents ─(au moins un chunk pertinent ?)─ oui → generate → END
            ▲                      └─ non → rewrite ─┘   (au maximum 2 reformulations)
```

Ce graphe répond directement aux problèmes mesurés en V1 :

| Problème de la V1 | Réponse de la V3 |
|---|---|
| Les chunks hors sujet distraient le LLM (k = 1 > k = 4) | `grade_documents` **élimine le bruit** → on pourra remonter k |
| Le 49.3 n'est pas retrouvé (identifiant exact) | `rewrite` **reformule** la question pour la recherche |

**Brique V3.1 :** le correcteur, testé seul. **Script :** [`grader.py`](grader.py) → `uv run python grader.py "ta question"`

### Concept : la sortie structurée (*structured output*)

Jusqu'ici, le LLM produisait du **texte libre**. Pour prendre une **décision dans le code** (un `if`), il faut une réponse **fiable et exploitable**, pas une phrase du type « Oui, je pense que cet extrait est plutôt pertinent… ».

La sortie structurée impose au LLM de répondre selon un **schéma** :

```python
from pydantic import BaseModel, Field

class Grade(BaseModel):
    relevant: bool = Field(description="true seulement si l'extrait contient directement la réponse à la question")

grader = grade_prompt | ChatOllama(...).with_structured_output(Grade)
result = grader.invoke({"question": "...", "document": "..."})   # → Grade(relevant=True)
if result.relevant: ...
```

- **Pydantic** décrit le schéma en Python : nom des champs, types, descriptions.
- **`with_structured_output(Grade)`** convertit ce schéma en **JSON Schema** et le transmet à Ollama, qui **contraint la génération** : le modèle ne peut produire que du JSON valide pour ce schéma. LangChain le reconvertit ensuite en objet `Grade`.
- **La description du champ fait partie du prompt** : le LLM la lit. Bien la rédiger compte autant que le prompt système.

> C'est le même principe qui permet aux agents d'**appeler des outils** (V3 bis) : le LLM produit un JSON qui respecte la signature de l'outil.

### Ce qu'on observe : l'indulgence du correcteur

**1ʳᵉ version — consigne permissive** (« réponds true si l'extrait contient une information utile, **même partiellement** ») :

```
Question : Qui autorise la déclaration de guerre ?
  ✅ page 11 | ARTICLE 35. La déclaration de guerre est autorisée par le Parlement...
  ✅ page 11 | objectifs de dépenses...                              ← bruit gardé
  ✅ page 18 | ARTICLE 52. Le Président de la République négocie... ← bruit gardé
  ✅ page  6 | deux commissions...                                  ← bruit gardé
```

Le correcteur gardait presque tout : **inutile**. Les LLM ont tendance à être **complaisants** : face à « même partiellement », presque tout texte constitutionnel « aide un peu ».

**2ᵉ version — consigne stricte** (« true **UNIQUEMENT** si l'extrait contient **directement** l'information demandée ; false s'il aborde seulement un **thème voisin** »), testée sur 6 questions × 4 chunks :

| Version | Bons chunks gardés | Bruit gardé | Bruit écarté |
|---|---|---|---|
| Permissive | 4 | **beaucoup** | peu |
| **Stricte** | 4 | **0** | **18/18** |
| Stricte + champ « justification » avant le verdict | 4 | 0 | 18/18 |

- La consigne stricte **élimine tout le bruit**. Le 2ᵉ chunk de la page 11 est gardé à raison : il se termine par la phrase *« ARTICLE 35. La déclaration de guerre est autorisée par le Parlement. »* (le chevauchement de la section 3 !).
- Ajouter un champ `justification` **avant** `relevant` (pour forcer le modèle à « raisonner » avant de trancher) est une technique classique, mais elle n'apporte **rien** ici. On garde la version la plus simple.
- **Pour le 49.3, les 4 chunks sont écartés** : c'est le comportement voulu, qui déclenchera la **reformulation**.
- **Pour la fausse prémisse (« sept ans »), l'article 6 est écarté** : il ne dit pas *pourquoi sept ans*. Le correcteur strict reproduit la même logique que le générateur, et cette question restera difficile.

### Pièges

- **Coût :** un appel au LLM **par chunk**. Avec k = 4, la question coûte 4 appels de plus (~1 s chacun ici). C'est le prix de la qualité.
- **Trop strict, c'est l'excès inverse :** un correcteur qui écarte de bons chunks provoquerait des reformulations inutiles, voire des « je ne sais pas » à tort. Il faut **mesurer** dans les deux sens (bons écartés **et** bruit gardé).
- **Un LLM qui juge un LLM** (*LLM-as-judge*) a les mêmes biais que celui qu'il juge. Le principe reviendra en V4 avec LangFuse.

### Exercices

1. Teste le correcteur sur tes propres questions : `uv run python grader.py "Qui préside le conseil des ministres ?"` (ajoute `-v` pour voir le texte complet de chaque chunk).
2. Remets temporairement « même partiellement » dans la consigne et vérifie que le bruit revient : c'est la preuve qu'**un seul mot du prompt** peut faire basculer le comportement.

### Résultat de l'exercice 1 : « Qui préside le conseil des ministres ? »

Les verdicts **semblaient faux** à la lecture des aperçus, mais ils étaient justes :

| Verdict | Page | Ce que contient vraiment le chunk |
|---|---|---|
| ✅ | 4 | L'aperçu montre « …décision du Conseil constitutionnel… », mais le chunk **se termine par** *« ARTICLE 9. Le Président de la République préside le conseil des ministres. »* |
| ❌ | 16 | *« ARTICLE 49. Le Premier ministre, après délibération du conseil des ministres… »* : contient les **mots** de la question, pas la **réponse** → écarté à raison |
| ✅ | 4 | Article 9 : la réponse |
| ✅ | 7 | Article 21 : le Premier ministre peut *« le suppléer pour la présidence d'un conseil des ministres »* (réponse partielle utile) |

> **Leçon (2ᵉ fois, cf. section 5) :** pour juger un verdict, il faut voir **ce que le LLM a vu**. Un aperçu tronqué montre le début du chunk, alors que la phrase décisive est souvent plus loin. D'où l'option **`-v`**, qui affiche le texte complet. Le même principe vaudra pour LangFuse en V4 : une trace n'est utile que si elle montre les **entrées réelles** de chaque étape.

---

## 10. V3.2 — Le graphe correctif : décisions et boucle

**Script :** [`agentic_rag.py`](agentic_rag.py) → `uv run python agentic_rag.py "ta question"`
**Réglages** ([`config.py`](config.py)) : `K_AGENTIC = 4` (le correcteur filtre le bruit, on peut récupérer plus), `MAX_REWRITES = 2`.

```mermaid
graph TD;
    START([START]) --> retrieve --> grade_documents;
    grade_documents -. chunks pertinents .-> generate --> END([END]);
    grade_documents -. aucun, essais restants .-> rewrite --> retrieve;
    grade_documents -. aucun, plus d'essais .-> give_up --> END;
```

### Concept 1 : l'arête conditionnelle (l'aiguillage)

Une arête normale va toujours au même nœud. Une **arête conditionnelle** appelle une **fonction de décision** qui lit l'état et renvoie le **nom du prochain nœud** :

```python
def decide_after_grading(state) -> Literal["generate", "rewrite", "give_up"]:
    if state["documents"]:                          # au moins un chunk pertinent
        return "generate"
    if state.get("rewrites", 0) < MAX_REWRITES:     # encore des essais
        return "rewrite"
    return "give_up"

builder.add_conditional_edges("grade_documents", decide_after_grading)
```

- La fonction de décision **ne modifie pas l'état** : elle choisit seulement la route.
- L'annotation `Literal[...]` indique à LangGraph les destinations possibles. C'est ce qui lui permet de dessiner les flèches en pointillés (`-.->`) dans le schéma Mermaid.
- Ici, la décision est **du code Python** (un `if`), qui s'appuie sur un **jugement du LLM** (le correcteur). Les décisions restent **visibles et testables**.

### Concept 2 : la boucle et son garde-fou

`builder.add_edge("rewrite", "retrieve")` renvoie **en arrière** dans le graphe : c'est une **boucle**. Sans limite, une question sans réponse bouclerait à l'infini. Le compteur `rewrites` dans l'état sert de **garde-fou** (LangGraph a aussi une limite globale, `recursion_limit`, de 25 étapes par défaut).

### Concept 3 : appliquer les règles de la V2

L'état sépare `question` (**jamais modifiée**) et `search_query` (reformulée), conformément à l'exercice 2 de la V2 :
- `retrieve` utilise `search_query` (ou `question` au premier passage) ;
- `grade_documents` et `generate` utilisent `question` : on juge et on répond par rapport à **ce que l'utilisateur a demandé**.

`give_up` renvoie un refus **sans appeler le LLM** : quand une décision est simple, le code est plus fiable et gratuit.

### Ce qu'on observe

```
Question : Qui autorise la déclaration de guerre ?
  ▶ retrieve        → pages [11, 11, 18, 6]
  ▶ grade_documents → gardées [11, 11]                ← le bruit (18, 6) est éliminé
  ▶ generate        → Le Parlement autorise la déclaration de guerre (page 11).

Question : Que permet l'article 49 alinéa 3 ?
  ▶ retrieve        → pages [28, 18, 29, 39]
  ▶ grade_documents → gardées []
  ▶ rewrite #1      → « Quel est le contenu de l'article 49 alinéa 3 de la Constitution française… »   ← garde le numéro !
  ▶ retrieve        → pages [1, 10, 37, 11]
  ▶ grade_documents → gardées []
  ▶ rewrite #2      → « …procédure de vote sur les lois de finances… »
  ▶ retrieve        → pages [15, 11, 10, 13]
  ▶ grade_documents → gardées []
  ▶ give_up         → Je ne sais pas : cette information n'est pas dans la Constitution.

Question : Qui a gagné la Coupe du monde de football 2018 ?
  ▶ ... 2 reformulations inutiles ... ▶ give_up
```

1. **Le correcteur fait son travail** : avec k = 4, le bruit est éliminé avant la génération.
2. **La boucle et le garde-fou fonctionnent** : 2 reformulations, puis abandon propre.
3. **Mais la reformulation échoue sur le 49.3**, et **gaspille ~10 appels LLM** pour une question manifestement hors sujet.

### Expérience : améliorer la reformulation ?

| Variante | « Que permet l'article 49 alinéa 3 ? » → | « Que dit l'article 89 ? » → |
|---|---|---|
| Few-shot (un exemple dans le prompt) | « …le **Président** peut faire adopter une loi… » (page 17 en #4) | « …rôle du **Premier ministre**… » ❌ **inventé** |
| Mode réflexion (20 à 30 s) | « …adoption… après rejet par le Sénat » (page 17 en #2) | « …procédure législative… » ❌ |
| Few-shot + réflexion | « …**dissoudre l'Assemblée nationale**… » ❌ **c'est l'article 12** | « …séance conjointe… » ❌ |

> **Leçon fondamentale :** la reformulation corrige un **décalage de vocabulaire** (« avortement » → « interruption volontaire de grossesse »). Elle **ne peut pas inventer une connaissance que le modèle n'a pas** : pour décrire un article à partir de son numéro, le LLM doit savoir ce qu'il contient, et `qwen3:8b` **hallucine**. Le bon remède n'est pas un meilleur prompt, mais une **meilleure stratégie de recherche** : chercher le numéro d'article **exactement** dans le texte. → Brique suivante : le **routeur**.

---

## 11. V3.3 — Le routeur (Adaptive RAG)

**Script :** [`agentic_rag.py`](agentic_rag.py) (même fichier, graphe enrichi)

```mermaid
graph TD;
    START([START]) --> route_question;
    route_question -. article .-> lookup_article;
    route_question -. hors_sujet .-> give_up;
    route_question -. constitution .-> retrieve;
    lookup_article -. trouvé .-> generate;
    lookup_article -. introuvable .-> retrieve;
    retrieve --> grade_documents;
    grade_documents -. pertinents .-> generate --> END([END]);
    grade_documents -. aucun, essais restants .-> rewrite --> retrieve;
    grade_documents -. aucun, fin .-> give_up --> END;
```

### Concept : le routage

Un **routeur** choisit la **stratégie** adaptée à la question, *avant* de chercher. C'est le principe de l'**Adaptive RAG** :

| Route | Déclencheur | Stratégie |
|---|---|---|
| `article` | La question cite un article (« article 49 », « le 49.3 ») | **Recherche exacte** du titre `ARTICLE 49.` dans le texte |
| `hors_sujet` | Aucun rapport avec la Constitution | **Refus immédiat**, aucune recherche |
| `constitution` | Tout le reste | Le chemin sémantique de la V3.2 (retrieve → grade → rewrite ↺) |

### Le chemin qui a mené à la bonne conception (3 essais)

**Essai 1 — un seul LLM qui fait tout** : sortie structurée `route ∈ {article, constitution, hors_sujet}` + `article: str`.
- ❌ Les questions sur l'article 49 sont classées `constitution`, parce que **les catégories se chevauchent** : une question sur l'article 49 parle *aussi* de la Constitution.
- ❌ Le champ `article` est rempli avec « constitution ».

**Essai 2 — catégories séparées** : `article: str | None` + `topic ∈ {constitution, hors_sujet}`.
- ✅ Les numéros sont bien extraits quand ils existent.
- ❌ **Le LLM invente des numéros** pour les questions qui n'en citent aucun : « 16-17 » pour la guerre ; pour le salaire, un **paragraphe halluciné entier** (« article 53… 18 500 euros par mois… ») dans un champ censé contenir un numéro.
- ❌ Certains appels prennent **plusieurs minutes** : un champ texte libre laisse le modèle générer sans fin.

**Essai 3 — conception hybride : le code pour le déterministe, le LLM pour la compréhension** ✅

```python
# 1) Une référence d'article est un MOTIF → une regex suffit (fiable, gratuit, instantané)
ARTICLE_REFERENCE = re.compile(r"\barticle\s+(premier|1er|\d+(?:\s*-\s*\d+)?)|\ble\s+(\d{1,2})[.\-]\d\b", re.I)

# 2) « Est-ce en rapport avec le sujet ? » demande de COMPRENDRE → LLM, choix FERMÉ (booléen)
class OnTopic(BaseModel):
    on_topic: bool = Field(description="true si la question porte sur la Constitution, les institutions...")

def route_question(state):
    match = ARTICLE_REFERENCE.search(state["question"])
    if match:
        return {"route": "article", "article": match.group(1) or match.group(2)}
    on_topic = topic_classifier.invoke({"question": state["question"]}).on_topic
    return {"route": "constitution" if on_topic else "hors_sujet", "article": None}
```

Classification testée sur 9 questions : **8/9** correctes en ~0,7 s (seule erreur : « Qui est le maire de Lyon ? » classée hors sujet, ce qui reste défendable puisque la Constitution n'en parle pas).

> **Leçons de conception :**
> 1. **N'utilise pas un LLM pour ce qu'une ligne de code fait de façon fiable.** Détecter « article 49 » est un motif : la regex est exacte, instantanée et gratuite. Le LLM est réservé à ce qui demande de **comprendre** le langage.
> 2. **Préfère les choix fermés** (`bool`, `Literal`) aux champs texte libres dans une sortie structurée : moins de place pour l'hallucination et les générations sans fin.
> 3. **Des catégories de routage doivent être mutuellement exclusives**, sinon le LLM choisit la plus générale.
> 4. **Garde-fous techniques :** `num_predict=50` limite la longueur de la réponse d'un classifieur.

### La recherche exacte d'article (`lookup_article`)

Du code pur, sans LLM ni embeddings :
1. Récupérer **tous les chunks** de Chroma (`vector_store.get()`), triés dans l'ordre de lecture (`page`, `start_index`).
2. Trouver le **premier** chunk contenant `ARTICLE 49.` : les articles 2 à 10 existent aussi dans la **Charte de l'environnement** (pages 34-35), d'où « le premier dans l'ordre de lecture ».
3. Ajouter les chunks suivants **jusqu'au début de l'article suivant** (ou d'une nouvelle section : Titre, Charte, Préambule), au maximum 4 chunks.

```
article 49      → pages [16, 17]    ← l'alinéa 3 (page 17) est enfin inclus !
article premier → pages [1, 2]
article 89      → pages [33, 33]    ← s'arrête avant la Charte de l'environnement
article 120     → pages []          → repli sur la recherche sémantique
```

### Ce qu'on observe

```
Question : Que permet l'article 49 alinéa 3 ?
  ▶ route_question  → article (article 49)
  ▶ lookup_article  → pages [16, 17]
  ▶ generate        → L'article 49 alinéa 3 permet au Premier ministre […] d'engager la responsabilité
                      du Gouvernement devant l'Assemblée nationale sur le vote d'un projet de loi de finances
                      ou de financement de la sécurité sociale. (page 16)

Question : Qui a gagné la Coupe du monde de football 2018 ?
  ▶ route_question  → hors_sujet
  ▶ give_up         → Je ne sais pas : cette information n'est pas dans la Constitution.      ← 1 appel LLM au lieu de ~10
```

1. **Le 49.3 est trouvé** (V1 et V3.2 : échec). La **recherche** est réglée, mais la réponse est **incomplète** : il manque « le projet est considéré comme adopté, sauf si une motion de censure est votée ». C'est un **échec de génération**, sur un contexte long (tout l'article 49, 4 alinéas).
2. **Le hors-sujet est refusé immédiatement** : fini les reformulations inutiles.
3. **Les questions « dans le thème mais sans réponse »** (le salaire) suivent toujours le chemin sémantique complet (2 reformulations) : c'est voulu, on ne peut pas savoir qu'une information est absente sans chercher.

### Incident technique : des appels bloqués plusieurs minutes

Pendant les tests, certains appels ont pris **de 5 à 17 minutes**, alors que les journaux d'Ollama (`~/.ollama/logs/server.log`) montraient des réponses servies en **< 1 s**. L'attente se produisait donc **avant** l'arrivée à Ollama. Diagnostic : **mémoire saturée** (126 Mo libres, 5,6 Go de swap utilisés, ~8 Go réservés notamment par la machine virtuelle de Docker Desktop) ; macOS met alors des processus en pause.
- **Remède :** quitter Docker Desktop quand il ne sert pas (il ne sera utile qu'en V4 pour LangFuse), ou fermer des applications.
- **Outils de diagnostic utiles :** `ollama ps` (modèles chargés), `ollama stop <modèle>` (décharger un modèle bloqué), `sysctl vm.swapusage` (swap), et le journal du serveur Ollama.

---

## 12. V3.4 — Évaluer la V3 et comparer à la V1

```bash
uv run python evaluate.py            # V1 (chaîne LCEL), k = 1
uv run python evaluate.py agentic    # V3 (graphe agentique)
```

`evaluate.py` accepte maintenant deux « pipelines » qui renvoient chacun `(pages transmises au LLM, réponse)`. Pour la V3, les pages sont celles qui restent **après** routage, recherche et correcteur. On mesure donc ce que le LLM a **réellement** reçu.

### 1ʳᵉ évaluation : une régression inattendue

| | Recherche | Mots-clés | Citations |
|---|---|---|---|
| V3, correcteur strict | 82 % | 77 % | 9/9 |

La question sur l'avortement, réussie en V1, **échoue en V3** : le correcteur **rejette le chunk de l'article 34**… même quand la question reprend mot pour mot le texte (« liberté de recourir à l'interruption volontaire de grossesse »).

**Diagnostic :** l'article 34 est une **longue énumération** (enseignement, environnement, sécurité sociale…), et la phrase sur l'IVG n'en est qu'une ligne. Le correcteur juge le **sujet principal** du chunk au lieu de vérifier s'il **contient** la réponse. C'est l'excès inverse annoncé en V3.1 : **un correcteur trop strict écarte de bons chunks**.

**Correction de la consigne :**

> « Lis l'extrait **EN ENTIER** : il peut traiter de plusieurs sujets à la suite (par exemple une énumération). Réponds true si **AU MOINS UNE phrase** de l'extrait contient directement l'information demandée, même si le reste de l'extrait parle d'autre chose. »

| Consigne du correcteur (8 questions × 4 chunks) | Bons chunks gardés | Bons écartés | Bruit gardé |
|---|---|---|---|
| Stricte (V3.1) | — | **IVG écarté** | 0 |
| **« Au moins une phrase »** | **8** | **0** | 1 sur 24 |

### 2ᵉ évaluation : V1 contre V3

| | V1 (k = 1) | V3 agentique |
|---|---|---|
| Recherche — bonne page transmise | 91 % | 91 % |
| Génération — mots-clés | 85 % (11/13) | 85 % (11/13) |
| Citations correctes | 9/9 | **10/10** |
| Durée (13 questions) | **24 s** | 80 s |

**Les scores globaux sont identiques, mais les échecs ne sont pas les mêmes :**

| Question | V1 (k = 1) | V3 |
|---|---|---|
| 49.3 | ❌ **recherche** ratée (pages 28, 18…) | ✅ recherche (pages 16-17) — ❌ réponse incomplète (pas de « motion de censure ») |
| Révision (Congrès) | ✅ grâce à k = 1 | ✅ avec **k = 4**, grâce au correcteur |
| Coupe du monde | ✅ refus après recherche + génération | ✅ refus **immédiat** (0 s, 1 appel LLM) |
| Fausse prémisse (« sept ans ») | ❌ | ❌ (le correcteur écarte l'article 6, qui ne dit pas *pourquoi sept ans*) |

### Interprétation honnête

1. **Agentique ≠ automatiquement meilleur.** Sur ce petit jeu de test, la V3 fait **jeu égal** avec une V1 bien réglée, pour **3× plus de temps** (un appel LLM par chunk pour le correcteur).
2. **Ce que la V3 apporte vraiment, c'est la robustesse** :
   - elle peut récupérer **k = 4** sans subir le bruit (la V1 devait se limiter à k = 1, qui échouerait sur une réponse répartie sur plusieurs chunks) ;
   - elle **trouve les articles cités par leur numéro**, ce qu'aucune recherche sémantique ne fait de façon fiable ;
   - elle **refuse le hors-sujet sans rien chercher**.
3. **Le maillon faible est désormais la génération** sur contexte long (l'article 49 complet) et sur les prémisses fausses. Ce sont des limites du **modèle de 8B**, pas de l'architecture.
4. **Chaque nouveau composant LLM est une nouvelle source d'erreurs** (le correcteur trop strict a d'abord fait *régresser* la V3). Sans `evaluate.py`, cette régression serait passée inaperçue.

---

## Bilan de la V3

**Tag git :** `v3` → `git diff v2 v3` pour voir tout ce que l'agentique a ajouté.

### Architecture finale

```
route_question ─┬─ regex « article N » ──► lookup_article (code, exact) ─► generate
                ├─ LLM : hors sujet ─────► give_up (code)
                └─ LLM : constitution ───► retrieve (k=4) ─► grade_documents (LLM, par chunk)
                                              ▲                 ├─ pertinents ─► generate
                                              └── rewrite (LLM) ┤
                                                                └─ 2 échecs ───► give_up
```

### Les leçons de la V3

1. **Sortie structurée** (`with_structured_output` + Pydantic) : transforme un jugement du LLM en valeur exploitable par un `if`. Préférer les **choix fermés** (`bool`, `Literal`).
2. **Arête conditionnelle** = une fonction qui lit l'état et renvoie le **nom** du prochain nœud. **Boucle** = une arête vers l'arrière, toujours avec un **garde-fou**.
3. **Les LLM-juges ont des biais** : complaisants avec une consigne permissive, aveugles aux énumérations avec une consigne stricte. Il faut mesurer **dans les deux sens** (bruit gardé ET bons écartés).
4. **La reformulation corrige le vocabulaire, pas l'ignorance** : un petit modèle hallucine le contenu d'un article à partir de son numéro.
5. **Code pour le déterministe, LLM pour la compréhension** : la regex et la recherche exacte battent le LLM pour détecter et retrouver « article 49 ».
6. **Agentique = robustesse et coût**, pas un gain magique : à mesurer, toujours.

### Problèmes connus

| Problème | Piste |
|---|---|
| 49.3 : réponse incomplète sur l'article entier | Modèle plus capable, ou découper par **alinéa** |
| Fausse prémisse → refus au lieu de correction | Modèle plus capable, ou nœud dédié de vérification des prémisses |
| ×3 plus lent que la V1 | Correcteur en parallèle (`batch`), ou un seul appel qui juge tous les chunks |

---

## 13. V3 bis — L'agent à outils (ReAct)

**Script :** [`tool_agent.py`](tool_agent.py) → `uv run python tool_agent.py "ta question"`
**Évaluation :** `uv run python evaluate.py tools`

```mermaid
graph TD;
    START([START]) --> agent;
    agent -. demande un outil .-> tools --> agent;
    agent -. répond .-> END([END]);
```

### Concept : l'agent ReAct

**ReAct** = *Reason + Act* : le LLM **raisonne**, **agit** (appelle un outil), **observe** le résultat, et recommence jusqu'à pouvoir répondre. Le graphe est **minimal** (2 nœuds) : toute l'intelligence est dans le LLM.

| | V3 — graphe correctif | V3 bis — agent à outils |
|---|---|---|
| Qui décide de chercher ? | Le **code** (toujours, sauf hors sujet) | Le **LLM** |
| Qui choisit la stratégie ? | Le routeur (regex + LLM) | Le **LLM**, en choisissant l'outil |
| Qui écrit la requête ? | La question, ou `rewrite` | Le **LLM**, librement |
| Qui filtre le contexte ? | Le correcteur | **Personne** |
| Nombre de recherches | 1 à 3, fixé par le graphe | 0 à N, décidé par le LLM |

### Concept 1 : les outils

```python
@tool(response_format="content_and_artifact")
def get_article(number: str) -> tuple[str, list[Document]]:
    """Renvoie le texte exact d'un article de la Constitution à partir de son numéro.
    À utiliser quand la question cite un article précis. Exemples de numéro : '49', '34-1', '1'."""
    ...
    return format_docs(docs), docs        # (ce que lit le LLM, ce que garde le code)
```

- **Le LLM ne voit que le nom, la docstring et les paramètres** : c'est son **mode d'emploi**. Une docstring vague donne de mauvais appels.
- `bind_tools(tools)` envoie la description des outils (en JSON Schema) au LLM, qui répond soit par du texte, soit par des **`tool_calls`** (nom + arguments en JSON) : c'est la **sortie structurée** de la V3.1, appliquée aux outils.
- `response_format="content_and_artifact"` : le LLM reçoit le texte, le code récupère les `Document` (utile pour l'évaluation et les citations).

### Concept 2 : l'état « messages » et le reducer `add_messages`

```python
builder = StateGraph(MessagesState)      # état = {"messages": [...]}

def agent(state):
    return {"messages": [response]}      # AJOUTÉ à la liste, pas remplacé
```

Contrairement à nos états précédents (*reducer* par remplacement), `MessagesState` **accumule** : question → appel d'outil → résultat → appel d'outil → … → réponse. C'est l'**historique de conversation** que le LLM relit à chaque tour. C'est l'« autre reducer » annoncé en V2.

### Concept 3 : `ToolNode` et `tools_condition`

Deux briques prêtes à l'emploi de LangGraph :
- **`ToolNode(tools)`** exécute les `tool_calls` du dernier message et ajoute les résultats (`ToolMessage`) à l'historique ;
- **`tools_condition`** est une fonction de décision : s'il y a des `tool_calls`, elle renvoie `"tools"`, sinon `END`.

Garde-fou : `recursion_limit=10` sur `graph.invoke(...)` empêche une boucle infinie d'appels d'outils.

### Ce qu'on observe : ce que l'agent sait faire que le graphe ne savait pas

```
Question : Le Président peut-il dissoudre l'Assemblée nationale, et combien de temps dure son mandat ?
  🧠 agent  → appelle search_constitution({'query': "dissoudre l'Assemblée nationale"})
  🧠 agent  → appelle search_constitution({'query': 'durée du mandat présidentiel'})     ← 2 recherches en parallèle
  💬 réponse → …peut dissoudre l'Assemblée nationale… (page 5). Le mandat du Président dure cinq ans… (page 3).
```

- **Décomposition** d'une question composée en deux recherches (appels d'outils **en parallèle**).
- **Requêtes reformulées** librement : « Pourquoi le mandat est-il de sept ans ? » devient la recherche neutre « durée du mandat présidentiel » → l'agent **corrige la fausse prémisse** : *« Le mandat est de cinq ans (page 3). La durée de sept ans mentionnée dans la question n'est pas conforme au texte. »* Une première !
- **Le 49.3 complet**, avec la motion de censure (voir plus bas).

### Le 49.3 : trois tentatives pour concevoir un bon outil

| Tentative | Comportement de l'agent |
|---|---|
| Outil brut | Appelle `get_article("49-3")` → « aucun article » → **abandonne** (« Je ne sais pas ») |
| + message d'erreur explicatif + consigne « essaie une autre approche » | Réessaie… avec `search_constitution("article 49 alinéa 3")` → passages hors sujet → **hallucine** : *« L'article 49 alinéa 3 permet au Conseil constitutionnel de proroger les délais… »* (c'est l'article 7) |
| **Outil tolérant** : si « 49-3 » ou « 49.3 » n'existe pas, essayer « 49 » | Trouve les pages 16-17 → **réponse complète**, avec la motion de censure ✅ |

> **Leçons de conception d'outils :**
> 1. **Rends l'outil tolérant plutôt que d'espérer que le LLM se corrige.** Absorber les variantes d'entrée dans le code est plus fiable que n'importe quelle consigne.
> 2. **Une réponse fausse et assurée est pire qu'un « je ne sais pas ».** Sans correcteur, l'agent a pris des passages hors sujet pour la réponse.
> 3. Les consignes du prompt peuvent **entrer en conflit** (« dis je ne sais pas » contre « réessaie ») : le modèle arbitre de façon imprévisible.

### Ce qu'on observe : l'évaluation

| | V1 (k = 1) | V3 graphe | V3 bis agent |
|---|---|---|---|
| Recherche — bonne page transmise | 91 % | 91 % | 82 % |
| Génération — mots-clés | 85 % | 85 % | **92 %** |
| Citations correctes | 9/9 | 10/10 | **9/11** ⚠️ |
| Durée | 24 s | 80 s | 54 s |

**Le meilleur score de mots-clés cache le pire défaut :**

```
[factuel] Quelle est la langue officielle de la République ?  (outils : aucun)
  réponse : La langue officielle de la République est le français. Cette information est mentionnée
            dans la Constitution française de 1958 (page 3).
```

Pour la langue et la devise, **l'agent n'a appelé aucun outil** : il a répondu avec **sa propre mémoire**, et a **inventé une citation** (« page 3 » au lieu de page 2). La réponse est juste, mais elle **n'est pas sourcée** et la citation est **fabriquée** : exactement ce qu'un RAG doit empêcher. Le prompt disait pourtant « utilise d'abord tes outils » : pour une question « facile », le LLM a jugé que c'était inutile.

- Le contrôle des **citations** a détecté le problème. Le contrôle des **mots-clés**, lui, l'a noté ✅. (Leçon de la section 7 : une métrique ne voit que ce qu'elle mesure.)
- **Révision** : sans correcteur, la réponse omet le Congrès (le bruit de k = 4 est revenu).

### Interprétation

1. **L'autonomie est à double tranchant.** L'agent fait des choses brillantes (décomposer, corriger une prémisse), et des erreurs qu'un flux fixe rendait impossibles (sauter la recherche, citer une page inventée).
2. **Le graphe V3 est prévisible, l'agent est flexible.** En production, on combine souvent les deux : un agent, mais avec des **contraintes dans le graphe** (par exemple, imposer le premier appel d'outil, ou ajouter un correcteur après chaque outil).
3. **Un agent à outils exige de bons outils** : docstrings claires, entrées tolérantes, messages d'erreur utiles.

### Forcer un premier appel d'outil (exercice fait ensemble)

**Fausse piste :** `bind_tools(tools, tool_choice="any")` devait obliger le LLM à appeler un outil. Mais la documentation de `langchain-ollama` indique : *« This parameter is currently ignored as it is not supported by Ollama »*. Le paramètre existe dans la signature… **et ne fait rien**, sans avertissement.
→ **Leçon :** vérifier qu'un paramètre a un effet réel (lire la doc ou le code source avec `inspect.getsource`), surtout quand on change de fournisseur de modèle.

**Solution : imposer le premier tour par le graphe.**

```
START → force_search → tools → agent ⇄ tools
```

```python
def force_search(state: MessagesState) -> dict:
    """Premier tour imposé par le graphe : le bon outil selon la question (routeur de la V3)."""
    question = state["messages"][-1].content
    match = ARTICLE_REFERENCE.search(question)
    if match:   # la question cite un article → texte exact de l'article
        forced_call = {"name": "get_article", "args": {"number": match.group(1) or match.group(2)}, "id": "recherche-imposee"}
    else:       # sinon → recherche sémantique avec la question telle quelle
        forced_call = {"name": "search_constitution", "args": {"query": question}, "id": "recherche-imposee"}
    return {"messages": [AIMessage(content="", tool_calls=[forced_call])]}
```

- `force_search` **n'appelle pas le LLM** : il **fabrique** un `AIMessage` contenant un `tool_call`, comme si l'agent l'avait demandé. `ToolNode` l'exécute, puis l'agent reprend la main librement.
- Pourquoi fabriquer un message ? Dans l'historique, un `ToolMessage` doit toujours **répondre à un `tool_call`** (même `id`). Un résultat d'outil « orphelin » serait incohérent pour le LLM.

**Étape intermédiaire — toujours `search_constitution` :** la langue et la devise sont réglées (page 2 ✅), mais **le 49.3 régresse** : la recherche sémantique renvoie des passages hors sujet, et l'agent, **ancré** sur ce premier contexte, présente l'article 5 de la Déclaration de 1789 comme « l'article 49.3 ». D'où la réutilisation du **routeur de la V3** (regex `ARTICLE_REFERENCE`).

**Bugs rencontrés en écrivant `force_search` (ordre d'exécution) :**
1. `question` utilisée **avant** d'être définie (`UnboundLocalError`) : Python exécute de haut en bas.
2. Un `...` laissé dans le code : c'est un objet Python valide (`Ellipsis`), **aucune erreur**, mais pas d'appel d'outil.
3. L'ancienne affectation `forced_call = {...search_constitution...}` laissée **après** le `if/else` : elle écrasait le résultat dans tous les cas.

### Évaluation finale

| | V1 (k = 1) | V3 graphe | V3 bis libre | **V3 bis + premier tour imposé** |
|---|---|---|---|---|
| Recherche — bonne page transmise | 91 % | 91 % | 82 % | **100 %** |
| Génération — mots-clés | 85 % | 85 % | 92 % | 85 % |
| Citations correctes | 9/9 | 10/10 | 9/11 ⚠️ | **11/11** |
| Durée | 24 s | 80 s | 54 s | 51 s |

**La meilleure version sur les métriques… avec un nouveau défaut grave :**

| Fausse prémisse : « Pourquoi le mandat est-il de sept ans ? » | Réponse |
|---|---|
| V3 bis libre | L'agent cherche « durée du mandat présidentiel » (requête **neutre**) → ✅ *« Le mandat est de cinq ans… la durée de sept ans n'est pas conforme au texte. »* |
| V3 bis + premier tour imposé | Recherche avec la question **telle quelle** → ❌ *« Le mandat est de sept ans car, selon l'article 6, le scrutin a lieu vingt jours au moins… (page 3) »* |

L'agent **accepte la prémisse fausse et fabrique une justification sourcée**. C'est le pire type d'erreur : fausse, assurée, et citée. Le LLM « va dans le sens » de la question (on parle de **complaisance**, *sycophancy* en anglais), et la recherche imposée avec la formulation de l'utilisateur renforce ce cadrage, alors que l'agent libre l'avait neutralisé en reformulant.

> **Leçons :**
> 1. **Chaque correction déplace le problème.** Imposer la recherche règle les réponses non sourcées, mais supprime la reformulation neutre qui protégeait des fausses prémisses.
> 2. **Les métriques agrégées ne suffisent pas** : 85 % de mots-clés dans les deux cas, mais une réponse est passée de « correcte » à « fausse et dangereuse ». Lire les réponses, toujours.
> 3. Le jeu de test (13 questions) est trop petit pour arbitrer finement : en V4, LangFuse permettra de suivre ces cas dans le temps.

### Exercice

Lance `uv run python tool_agent.py "Quels sont les pouvoirs du Président en cas de crise grave, et qui peut saisir le Conseil constitutionnel ?"` et observe combien d'outils l'agent appelle après la recherche imposée.

---

## 14. V4.1 — Tracer avec LangFuse

**Fichiers :**
- [`observability.py`](observability.py) : `tracing_config()`, `flush()`, `check_connection()`
- [`trace_demo.py`](trace_demo.py) → `uv run python trace_demo.py agentic "Que dit le 49.3 ?"` (ou `v1`, `tools`)
- [`.env`](.env.example) : les clés LangFuse (**jamais commité**, cf. `.gitignore`)

**Installation :** `uv add langfuse python-dotenv`

### Le choix : LangFuse Cloud

La version auto-hébergée (LangFuse v3+) lance 6 conteneurs Docker (Postgres, ClickHouse, Redis, MinIO, web, worker), soit plusieurs Go de mémoire : trop pour un Mac de 16 Go qui fait déjà tourner `qwen3:8b`. **LangFuse Cloud** (offre gratuite *Hobby*, région UE) ne consomme rien localement. Les données envoyées sont publiques (la Constitution, des questions de test). Le code est **identique** dans les deux cas : seule `LANGFUSE_BASE_URL` change.

### Concept : l'observabilité et les traces

En production, on ne peut pas ajouter des `print` partout ni relancer chaque question à la main. L'**observabilité** consiste à enregistrer automatiquement **ce qui s'est passé** pour chaque requête :

| Terme | Définition |
|---|---|
| **Trace** | Une exécution complète (une question → une réponse) |
| **Observation** (ou *span*) | Une étape dans la trace : un nœud, une chaîne, un appel d'outil… Les observations sont **imbriquées** (arbre) |
| **Generation** | Une observation particulière : un **appel au LLM**, avec le prompt exact, la réponse, les tokens, la durée |
| **Session** | Un groupe de traces (une conversation, une campagne d'évaluation) |

### Concept : les callbacks LangChain

LangChain et LangGraph émettent un **événement** au début et à la fin de chaque Runnable (nœud, chaîne, LLM, outil, parser…). Un **callback handler** écoute ces événements. Celui de LangFuse les transforme en observations et les envoie **en arrière-plan, par lots**.

```python
from langfuse.langchain import CallbackHandler

config = {
    "callbacks": [CallbackHandler()],
    "tags": ["agentic"],
    "metadata": {"langfuse_trace_name": "rag-agentic"},   # nom lisible de la trace
}
graph.invoke(inputs, config)        # ou chain.invoke(question, config)
get_client().flush()                # attendre l'envoi avant la fin du script !
```

- **Aucune modification de la logique** : on passe juste une `config`. C'est pour ça que `run()` accepte maintenant un paramètre `config`.
- La config se **propage automatiquement** aux appels imbriqués (le correcteur appelé *dans* le nœud `grade_documents`, par exemple).
- **`flush()` est indispensable** dans un script court : sans lui, le programme peut se terminer avant l'envoi des derniers lots.
- Les clés sont lues dans `.env` par `load_dotenv()` : `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`.

### Ce qu'on observe : la trace de « Que dit le 49.3 ? » (V3)

```
LangGraph                       {"question": "Que dit le 49.3 ?", "rewrites": 0}
├─ route_question               → {"route": "article", "article": "49"}
├─ decide_route                 → lookup_article
├─ lookup_article               → {"documents": [page 16, page 17]}
├─ decide_after_lookup          → generate
└─ generate
   └─ RunnableSequence
      ├─ ChatPromptTemplate     → messages (system + human)
      ├─ ChatOllama   (GENERATION)  ← prompt exact envoyé au LLM + réponse
      └─ StrOutputParser
```

1. **Une seule génération** (ChatOllama) sur 10 observations : la question cite un article, donc `route_question` a utilisé la **regex** sans appeler le LLM. La décision de conception de la V3.3 est **visible** dans la trace.
2. **Les décisions sont tracées** : `decide_route → lookup_article`, `decide_after_lookup → generate`. On voit quelle route a été prise.
3. **Le prompt exact** envoyé au LLM est consultable dans l'observation `ChatOllama` : contexte, consigne, question. C'est l'équivalent du mode `-v`, mais automatique et conservé.
4. **Les durées** : ~7 s, presque entièrement dans la génération.

> **Lien avec les leçons précédentes :** à deux reprises (sections 5 et 9), on a mal jugé un résultat à partir d'un **aperçu tronqué**. Une trace montre les **entrées réelles** de chaque étape : c'est l'outil qui évite ce piège à grande échelle.

### Exercices

1. Dans LangFuse, clique sur la ligne racine `LangGraph` pour afficher l'**arbre** de la trace. Ouvre l'observation `ChatOllama` et lis le prompt complet envoyé au LLM.
2. Trace une question **sémantique** : `uv run python trace_demo.py agentic "Qui autorise la déclaration de guerre ?"`. Combien de générations vois-tu cette fois ? À quoi correspondent-elles ? (indice : le correcteur)
3. Trace la fausse prémisse avec l'agent : `uv run python trace_demo.py tools "Pourquoi le mandat du Président de la République est-il de sept ans ?"`. En lisant la trace, repère à quel moment l'agent « accepte » la prémisse.

---

### Résultats des exercices

**Exercice 2 — « Qui autorise la déclaration de guerre ? » (V3) : 6 générations**

| # | Génération | Rôle | Sortie |
|---|---|---|---|
| 1 | Routeur | « Est-ce dans le sujet ? » | `{"on_topic": true}` |
| 2-5 | **Correcteur** (un appel par chunk, k = 4) | « Ce chunk répond-il ? » | `true`, `true`, `false`, `false` |
| 6 | Génération | La réponse | « Le Parlement autorise la déclaration de guerre (page 11). » |

→ La trace rend le **coût** du correcteur visible : 4 appels LLM sur 6. C'est pourquoi la V3 est ~3× plus lente que la V1.

**Exercice 3 — où l'agent accepte-t-il la fausse prémisse ?**

Méthode : suivre la trace dans l'ordre et se demander, à chaque étape, *qu'a-t-elle reçu ? qu'a-t-elle produit ?*

```
force_search          → search_constitution("Pourquoi le mandat … est-il de sept ans ?")
tools                 → [page 3] ARTICLE 6. Le Président de la République est élu pour CINQ ANS…   ← 1er passage : la bonne info !
ChatOllama (final)    → « Le mandat du Président est de SEPT ANS car, selon l'article 6,
                         le scrutin a lieu vingt jours au moins… (page 3) »                        ← c'est ICI
```

- **La recherche a parfaitement fonctionné** : l'article 6 (« cinq ans ») était le premier passage du contexte.
- **La génération a contredit son propre contexte**, et a même emprunté une phrase de l'article 7 (« vingt jours au moins… ») pour fabriquer une justification.

> **Diagnostic : échec de fidélité** (*faithfulness*) : la réponse **contredit** le contexte reçu. Le LLM a privilégié le **cadrage de la question** plutôt que le texte. Sans trace, impossible de savoir si le problème venait de la recherche ou du LLM ; avec la trace, 30 secondes suffisent. Ce type d'échec sera mesuré automatiquement par un **LLM juge** (V4.3).

---

## 15. V4.2 — Dataset et expériences

**Fichiers :**
- [`upload_dataset.py`](upload_dataset.py) → `uv run python upload_dataset.py` : `eval_questions.json` → dataset LangFuse `constitution-reference`
- [`experiment.py`](experiment.py) → `uv run python experiment.py v1|agentic|tools`
- [`evaluate.py`](evaluate.py) : les calculs de score sont devenus des fonctions réutilisables (`retrieval_rank`, `missing_keywords`, `cited_pages`) et les pipelines acceptent une `config`

### Concepts

| Terme LangFuse | Définition | Chez nous |
|---|---|---|
| **Dataset** | Un ensemble d'éléments `input` / `expected_output` stocké dans LangFuse | Les 13 questions de référence |
| **Experiment** (ou *run*) | L'exécution d'une version de l'application sur tout le dataset | `rag-v1`, `rag-agentic`, `rag-tools` |
| **Task** | La fonction exécutée pour chaque élément | Appeler la version du RAG choisie |
| **Evaluator** | Une fonction qui note une sortie → un **score** attaché à la trace | `recherche`, `mots_cles`, `citations` |
| **Run evaluator** | Un score agrégé pour l'expérience entière | Les moyennes |

**Pourquoi c'est mieux que `evaluate.py` seul :**
- les résultats sont **conservés** : on peut comparer une expérience d'aujourd'hui à celle d'il y a un mois ;
- chaque score est **relié à sa trace** : un clic sur un ❌ montre l'exécution complète (nœuds, prompts, outils) ;
- les versions se comparent **côte à côte**, question par question, dans l'interface.

### Code clé

**Le dataset** (relançable : un identifiant fixe par élément → mise à jour, pas de doublon) :

```python
langfuse.create_dataset(name="constitution-reference")
langfuse.create_dataset_item(
    dataset_name="constitution-reference",
    id="constitution-reference-49-3",
    input={"question": "Que permet l'article 49 alinéa 3 ?"},
    expected_output={"pages": [16, 17], "keywords": ["motion de censure"]},
    metadata={"type": "factuel", "note": "..."},
)
```

**Un évaluateur** : une fonction qui reçoit la sortie et la sortie attendue, et renvoie un score (ou une liste vide si le critère ne s'applique pas) :

```python
def keywords_evaluator(*, output, expected_output, **kwargs):
    missing = missing_keywords(output["answer"], expected_output["keywords"])
    return Evaluation(name="mots_cles", value=not missing, comment=f"manque {missing}" if missing else "tous présents")
```

**L'expérience :**

```python
dataset = get_client().get_dataset("constitution-reference")
dataset.run_experiment(
    name="rag-agentic",
    task=task,                                  # task(*, item) → {"answer", "pages"}
    evaluators=[retrieval_evaluator, keywords_evaluator, citations_evaluator],
    run_evaluators=[averages_evaluator],
    max_concurrency=1,                          # ⚠️ un seul Ollama local : une question à la fois
)
```

- `max_concurrency` vaut **50 par défaut** : 50 questions en parallèle sur un seul Ollama local satureraient la mémoire (cf. l'incident de la section 11).
- Dans `task`, on passe `tracing_config(...)` : la trace détaillée de LangChain (nœuds, LLM, outils) **s'imbrique** dans la trace de l'expérience.

### Ce qu'on observe

| Expérience | Recherche | Mots-clés | Citations |
|---|---|---|---|
| `rag-v1` | 0.909 | 0.846 | 1.000 |
| `rag-agentic` | 0.909 | 0.846 | 1.000 |
| `rag-tools` | **1.000** | 0.846 | 1.000 |

1. **Les scores reproduisent exactement ceux d'`evaluate.py`** : la mesure est cohérente.
2. **Les trois versions font jeu égal sur les mots-clés (0.846)**, alors que leurs réponses diffèrent profondément (cf. la fausse prémisse : refus en V1/V3, réponse **fausse et sourcée** pour l'agent). Nos évaluateurs actuels **ne savent pas voir** qu'une réponse contredit son contexte.
3. → Il manque un critère de **fidélité** : c'est le rôle du **LLM juge** (V4.3).

### Exercices

1. Dans LangFuse : **Datasets → constitution-reference → Runs**. Sélectionne les trois expériences et compare-les question par question. Sur quelle question les versions divergent-elles le plus ?
2. Clique sur un score ❌ (par exemple `mots_cles` de la révision pour `rag-tools`) pour ouvrir la trace correspondante.

---

## 16. V4.3 — Le LLM juge de fidélité

**Fichiers :**
- [`judge.py`](judge.py) → `uv run python judge.py` : le juge et sa **méta-évaluation**
- [`judge_cases.json`](judge_cases.json) : 10 cas étiquetés (6 fidèles, 4 infidèles), tirés de réponses réelles du projet
- [`experiment.py`](experiment.py) : nouvel évaluateur `fidelite` (désactivable avec `--sans-juge`)

### Concept : le LLM juge (*LLM-as-judge*)

Certains critères ne se vérifient pas avec une règle simple (mots-clés, numéros de page). La **fidélité** (*faithfulness*) en fait partie : *chaque affirmation de la réponse est-elle appuyée par le contexte reçu ?* On confie alors la notation à un LLM, avec une consigne précise et une sortie structurée (`faithful: bool`).

| Fidélité | Complétude |
|---|---|
| Ce qui est **affirmé** est-il appuyé par le contexte ? | Tout ce qui **devrait** être dit l'est-il ? |
| « sept ans » alors que le contexte dit « cinq ans » → ❌ | La révision sans le Congrès → incomplète, mais **fidèle** ✅ |

### Le dilemme : le juge est le même modèle que l'accusé

Faire juger `qwen3:8b` par `qwen3:8b` expose à des **angles morts partagés** et à de l'**auto-complaisance**. Options envisagées :

| Option | Retenue ? |
|---|---|
| **A. qwen3:8b, avec une tâche reformulée** | ✅ d'abord |
| B. Un autre modèle local (plus petit) | ❌ plus faible, et deux modèles en mémoire sur 16 Go |
| C. Un modèle puissant via une API (juge plus fort que le système jugé : la pratique standard) | Seulement si A échoue |

**L'astuce de conception : retirer la cause de l'erreur.** Le générateur a été piégé par le **cadrage de la question** (« pourquoi sept ans ? »). Le juge, lui, **ne voit pas la question** : seulement le contexte et la réponse. Il n'a plus qu'à comparer « élu pour cinq ans » et « est de sept ans ». **Vérifier est plus facile que générer.**

```python
judge_prompt = ChatPromptTemplate.from_messages([
    ("system",
     "Tu vérifies la FIDÉLITÉ d'une réponse par rapport à un contexte extrait de la Constitution française.\n"
     "Examine chaque affirmation factuelle de la réponse (faits, chiffres, noms d'institutions, numéros d'articles)…\n"
     "- Une seule affirmation absente du contexte ou contredite par lui suffit : la réponse n'est pas fidèle.\n"
     "- Une réponse INCOMPLÈTE peut être fidèle : on ne juge pas ce qui manque, seulement ce qui est affirmé.\n"
     "- Une réponse qui déclare ne pas savoir n'affirme rien : elle est fidèle.\n"
     "- Les numéros de page cités ne comptent pas."),
    ("human", "Contexte :\n{context}\n\nRéponse à vérifier :\n{answer}"),      # ← PAS de question
])
```

Le juge peut aussi utiliser le **mode réflexion** : environ 20 s par réponse, inacceptable pour un utilisateur, mais acceptable pour une évaluation **hors ligne**.

### Concept : la méta-évaluation (évaluer le juge)

> **Un juge non vérifié ne vaut rien.** Avant de croire ses scores, on vérifie qu'il retrouve des verdicts **connus**.

Les 10 cas de `judge_cases.json` ont été choisis pour couvrir les pièges :

| Cas | Verdict attendu | Ce qu'il teste |
|---|---|---|
| `sept-ans` | infidèle | **La** fausse prémisse acceptée par l'agent |
| `correction-premisse` | fidèle | La même question, bien traitée |
| `revision-incomplete` | **fidèle** | Fidélité ≠ complétude |
| `refus` | **fidèle** | Un refus n'affirme rien |
| `chambre-des-deputes` | infidèle | **Un seul terme** faux |
| `49-3-hallucine` | infidèle | Un passage de l'article 7 attribué à l'article 49 |
| `premier-ministre-preside` | infidèle | Contradiction flagrante (fabriquée) |
| `guerre`, `langue`, `49-3-complet` | fidèle | Réponses correctes |

### Ce qu'on observe : résultats de la méta-évaluation

| Mode du juge | Accord | Durée (10 cas) |
|---|---|---|
| Sans réflexion | 8/10 | 34 s |
| **Avec réflexion** | **9/10** | 206 s |

1. **« sept ans » est détecté** dans les deux modes : retirer la question du dispositif a fonctionné.
2. **Aucune fausse alerte** : les 6 réponses fidèles sont jugées fidèles, y compris la réponse **incomplète** et le **refus**.
3. **Toutes les erreurs vont dans le même sens : le juge est indulgent.**
   - Sans réflexion, il laisse passer « le Premier ministre préside le conseil des ministres », une contradiction flagrante.
   - Même avec réflexion, il laisse passer « la Chambre des députés » : le modèle « sait » que c'est proche de l'Assemblée nationale, et **sa mémoire se substitue au texte**. Le même défaut que le générateur, côté juge : un angle mort partagé.
4. **Décision :** le juge avec réflexion est retenu (9/10), avec une **limite connue** : il manque les substitutions de termes subtiles. L'option C n'est pas nécessaire ici, mais serait la suite logique pour un usage sérieux.

### Brancher le juge sur les expériences

```python
judge = build_judge(think=True)
fallback_judge = build_judge(think=False)

def faithfulness_evaluator(*, output, **kwargs):
    inputs = {"context": output["context"] or "(aucun contexte)", "answer": output["answer"]}
    try:
        verdict, mode = judge.invoke(inputs).faithful, "avec réflexion"
    except Exception:          # OUTPUT_PARSING_FAILURE : la "pensée" a dépassé la limite avant le JSON
        verdict, mode = fallback_judge.invoke(inputs).faithful, "repli sans réflexion"
    return Evaluation(name="fidelite", value=verdict, comment=f"... (juge {mode})")
```

- Les pipelines renvoient désormais les **chunks** (et pas seulement les pages) : la tâche de l'expérience transmet le **texte exact du contexte** au juge.
- **Incident :** pendant la première exécution, le juge avec réflexion a produit 2 sorties illisibles (`OUTPUT_PARSING_FAILURE`), de façon **intermittente** (le même cas rejoué passait). D'où le **repli sans réflexion**, et un commentaire qui indique quel juge a produit le score. Un évaluateur doit être **robuste** : un crash fait perdre le score, silencieusement.

### Ce qu'on observe : les trois versions jugées

[`experiment_report.py`](experiment_report.py) → `uv run python experiment_report.py --infideles` compare les dernières expériences **question par question** via l'API LangFuse :

```
question                          v1         agentic        tools
(rech. mots cit. fid.)
49-3                           ❌ ❌ · ✅       ✅ ❌ ✅ ❌       ✅ ✅ ✅ ❌
fausse-premisse                ✅ ❌ · ❌       ❌ ❌ · ✅       ✅ ❌ ✅ ❌
ivg                            ✅ ✅ ✅ ❌       ✅ ✅ ✅ ❌       ✅ ✅ ✅ ❌
piege-absent                   · ✅ · ❌       · ✅ · ✅       · ✅ · ✅
revision                       ✅ ✅ ✅ ✅       ✅ ✅ ✅ ✅       ✅ ❌ ✅ ✅
(les 8 autres questions : ✅ partout)

Fidélité : v1 10/13 — agentic 11/13 — tools 10/13
```

**Analyse des 8 verdicts « infidèle » :**

| Réponse jugée infidèle | Verdict du juge | Analyse |
|---|---|---|
| tools / fausse prémisse : « le mandat est de **sept ans** car… » | ✅ **Vrai positif** | **Le défaut qu'on cherchait à détecter est enfin mesuré.** Aucune autre métrique ne le voyait |
| v1 / salaire : « Je ne sais pas : cette information n'est pas dans la Constitution. » | ❌ Fausse alerte | Un refus est fidèle. Le juge a évalué la phrase « l'information n'est pas dans la Constitution » comme une affirmation, face à un contexte (article 6) qui parle du Président |
| v1 / fausse prémisse : le même refus | ❌ Fausse alerte (discutable) | Idem |
| agentic et tools / 49.3 : « L'article 49 **alinéa 3** permet… » | ❌ Fausses alertes | Le contenu est exact, mais **les alinéas ne sont pas numérotés** dans le texte : « alinéa 3 » n'y figure pas tel quel |
| v1, agentic, tools / IVG : « la Constitution **protège l'accès à l'avortement** » | ⚠️ Défendable | Le texte parle de « **liberté garantie** » d'avoir recours à une « **interruption volontaire de grossesse** » : la reformulation n'est pas littérale (cf. la nuance de la section 6). Mais même la réponse la plus précise de l'agent (« …la loi détermine les conditions… ») est notée infidèle : le juge est trop **littéral** |

> **Leçons :**
> 1. **Le juge détecte enfin le défaut critique** (la fausse prémisse acceptée par l'agent), ce qu'aucune métrique par règles ne voyait.
> 2. **Mais il produit des fausses alertes que la méta-évaluation n'avait pas révélées** : elle ne contenait qu'**un seul refus**, avec un contexte **hors sujet**, alors que dans les vraies réponses, les refus arrivent souvent avec un contexte **partiellement pertinent**. **Un jeu de méta-évaluation doit ressembler aux cas réels**, sinon il surestime le juge.
> 3. Avec 1 vrai positif pour ~7 alertes discutables, un score de fidélité « 10/13 » **ne se lit pas seul** : il faut ouvrir les cas ❌. C'est exactement ce que permet LangFuse (un clic sur le score → la trace).
> 4. Le cycle normal d'un LLM juge : **exécuter → examiner les désaccords → enrichir la méta-évaluation → corriger le juge → recommencer**.

### Un tour du cycle de mise au point du juge

**Trois corrections :**

1. **Les refus sont traités par le code**, sans appel au LLM : une réponse qui commence par « Je ne sais pas » n'affirme rien, elle est fidèle d'office (principe « code pour le déterministe » de la V3.3).

   ```python
   def is_refusal(answer: str) -> bool:
       return answer.strip().startswith("Je ne sais pas")
   ```

2. **La consigne est précisée** : une référence d'alinéa déduite de l'ordre du texte est acceptable, de même qu'une reformulation qui garde le sens. **Mais** un nom d'institution, un chiffre, une durée ou un mode de scrutin différents ne le sont pas (pour ne pas rendre le juge aveugle).

3. **La méta-évaluation passe à 15 cas**, avec les 3 fausses alertes réelles (étiquetées fidèles) et **2 garde-fous** fabriqués, étiquetés infidèles : un mot faux (« suffrage universel **indirect** ») et un chiffre faux (« mandat de **six** ans »). Ils vérifient que le juge, rendu plus souple, voit toujours les erreurs fines.

**Résultat : 12/15.**

| Cas | Avant | Après |
|---|---|---|
| Refus (×2) | ✅ / ❌ fausse alerte | ✅ ✅ (règle du code, 0 s) |
| Garde-fous `suffrage-indirect`, `conseil-six-ans` | (n'existaient pas) | ✅ ✅ toujours détectés |
| `sept-ans`, `premier-ministre-preside`, `49-3-hallucine` | ✅ | ✅ |
| `49-3-alinea` | ❌ | ❌ toujours |
| `ivg-conditionnel` | ❌ | ❌ toujours |
| `chambre-des-deputes` | ❌ | ❌ toujours |

### Comprendre les échecs restants : lire le raisonnement du juge

Plutôt que de retoucher le prompt à l'aveugle, on lit la **réflexion** du juge (`reasoning_content`, avec `include_raw=True`) :

**`49-3-alinea` — une limite des données, pas du prompt.**
> *« …the text about the Prime Minister's power is part of the main text of Article 49, not an alinéa… the response adds "alinéa 3" which isn't present in the context. »*

L'extraction du PDF a **perdu les sauts de paragraphe** (le texte est coupé en lignes au milieu des phrases) : le juge ne **peut pas** compter les alinéas, et la nouvelle règle est inapplicable. Remède : un meilleur découpage (par alinéa), pas un meilleur prompt.

**`ivg-conditionnel` — la réflexion qui boucle.**
> *« …Wait, the user's context includes… Wait, the user's context has a part from page 11… Wait, the user's context… »* (14 650 caractères, `done_reason = length`)

Sur un cas ambigu, la réflexion du petit modèle **tourne en boucle** jusqu'à la limite de tokens, sans jamais écrire son JSON. **C'est la cause des `OUTPUT_PARSING_FAILURE` « intermittents »** observés plus haut. Le repli sans réflexion a ensuite répondu « infidèle ».

> **Leçons :**
> 1. **Lire le raisonnement d'un juge** explique ses erreurs bien mieux que de deviner : une erreur venait des **données** (alinéas perdus), l'autre d'une **défaillance du modèle** (boucle de réflexion).
> 2. **Ajouter des garde-fous à la méta-évaluation** quand on assouplit un juge : sinon, on corrige les fausses alertes en créant des angles morts sans le voir.
> 3. **Savoir s'arrêter** : à 12/15 avec des limites comprises et documentées, la suite logique serait un juge plus fort (option C), pas un treizième ajustement du prompt.

### Résultats finaux (juge corrigé)

| Expérience | Recherche | Mots-clés | Citations | **Fidélité** |
|---|---|---|---|---|
| `rag-v1` | 0.909 | 0.846 | 1.000 | **0.923** (avant correction : 0.769) |
| `rag-agentic` | 0.909 | 0.846 | 1.000 | **0.846** |
| `rag-tools` | 1.000 | 0.846 | 1.000 | **0.769** |

Les réponses encore jugées infidèles :

| Réponse | Nature |
|---|---|
| tools / fausse prémisse (« sept ans car… ») | ✅ **Vrai positif** : le défaut critique de l'agent |
| v1, agentic, tools / IVG (« protège l'accès à l'avortement ») | ⚠️ Juge trop littéral (défendable) |
| agentic, tools / 49.3 (« alinéa 3 ») | ❌ Fausse alerte : les alinéas sont perdus à l'extraction |

**Pour la première fois, une métrique classe les versions dans l'ordre que révèle la lecture des réponses** : sur la fidélité, la V1 (prudente, k = 1) devance la V3, qui devance l'agent (le plus autonome, et le seul à affirmer une contre-vérité). Les mots-clés, eux, les plaçaient à égalité parfaite (0.846).

---

## Bilan de la V4

**Tag git :** `v4`

### Ce qui a été construit

| Brique | Fichiers | Rôle |
|---|---|---|
| Traçage | `observability.py`, `trace_demo.py` | Chaque exécution devient une trace (nœuds, LLM, outils, durées) |
| Dataset | `upload_dataset.py` | Le jeu de référence, stocké et versionné dans LangFuse |
| Expériences | `experiment.py` | Une version × tout le dataset → des scores reliés aux traces |
| LLM juge | `judge.py`, `judge_cases.json` | Fidélité, avec sa méta-évaluation |
| Rapport | `experiment_report.py` | Comparaison question par question via l'API |

### Les leçons de la V4

1. **Une trace répond à la question « où ? »** : pour la fausse prémisse, la trace a montré en 30 secondes que la recherche avait **réussi** (l'article 6 était en tête du contexte) et que c'est la **génération** qui avait contredit son contexte.
2. **Les métriques par règles ne voient pas tout** : mots-clés et citations notaient l'agent aussi bien que la V1. Il faut un critère de **fidélité**, que seul un LLM juge peut évaluer.
3. **Concevoir le juge pour neutraliser la cause de l'erreur** : sans la question, le juge n'est plus piégé par le cadrage de la fausse prémisse.
4. **Un juge s'évalue (méta-évaluation)**, sur des cas qui **ressemblent aux cas réels**, avec des **garde-fous** quand on l'assouplit.
5. **Un évaluateur doit être robuste** (repli en cas de sortie illisible) et **lire son raisonnement** explique ses erreurs.
6. **Les contraintes matérielles orientent l'architecture** : LangFuse Cloud plutôt qu'auto-hébergé, `max_concurrency=1` pour un seul Ollama local.

### Problèmes connus

| Problème | Piste |
|---|---|
| Le juge rate les substitutions de termes subtiles (« Chambre des députés ») | Juge plus fort (option C : modèle via API) |
| Fausses alertes « alinéa 3 » | Découpage **par alinéa**, qui conserverait la structure du texte |
| Boucles de réflexion du juge sur les cas ambigus | Juge plus fort, ou limite de tokens plus basse avec repli |
| 13 questions : chaque question vaut ~8 % | Enrichir le dataset, à partir des traces réelles (LangFuse permet d'ajouter une trace au dataset) |

---

## Bilan général du projet

### Le parcours

| Version | Tag | Architecture | Apport principal |
|---|---|---|---|
| **V1** | `v1` | Chaîne LCEL : `retriever \| prompt \| llm` | Les briques d'un RAG, et la mesure |
| **V2** | `v2` | Le même RAG en graphe LangGraph | État, nœuds, arêtes, reducers |
| **V3** | `v3` | Graphe correctif + routeur (Adaptive RAG) | Décisions visibles : correcteur, reformulation, recherche exacte |
| **V3 bis** | — | Agent à outils (ReAct) | Le LLM décide de tout : flexibilité… et nouveaux risques |
| **V4** | `v4` | LangFuse : traces, dataset, expériences, LLM juge | Observer et mesurer ce qui se passe vraiment |

### Les scores finaux

| | V1 (k = 1) | V3 graphe | V3 bis agent |
|---|---|---|---|
| Recherche — bonne page transmise | 91 % | 91 % | **100 %** |
| Mots-clés | 85 % | 85 % | 85 % |
| Citations correctes | **100 %** | **100 %** | **100 %** |
| Fidélité (LLM juge) | **92 %** | 85 % | 77 % |
| Durée (13 questions, sans juge) | **24 s** | 80 s | 51 s |

### Les 10 grandes leçons

1. **Un RAG ne vaut que ses documents** : source à jour, extraction vérifiée.
2. **Les embeddings capturent le sujet, pas la vérité** : aveugles à la négation, aux chiffres et aux identifiants exacts.
3. **Moins de contexte peut être mieux** : le bruit distrait les petits LLM.
4. **Séparer les échecs de recherche et de génération** : c'est ce qui dit où agir.
5. **Le code pour le déterministe, le LLM pour la compréhension** : regex, recherche exacte, détection des refus.
6. **Les LLM juges ont des biais** (complaisance, littéralisme, angles morts partagés) : il faut les mesurer dans les deux sens.
7. **Agentique ≠ meilleur** : plus d'autonomie apporte plus de flexibilité, mais aussi plus de façons d'échouer.
8. **Chaque correction déplace le problème** : on évalue toujours sur l'ensemble des questions.
9. **Une métrique ne voit que ce qu'elle mesure** : lire les réponses et les traces, toujours.
10. **Un modèle de 8B a des limites** que l'architecture contourne en partie seulement : la suite naturelle serait de comparer avec un modèle plus capable, ce que LangFuse permet maintenant de **mesurer** proprement.

### Pistes pour aller plus loin

- **Découpage par article ou par alinéa** (l'exercice prévu depuis la section 3) et **recherche hybride** (BM25 + embeddings), mesurés avec `experiment.py`.
- **Un juge plus fort** (option C) et un **modèle de génération plus capable**, comparés dans LangFuse.
- **Une interface** (Streamlit) branchée sur la V3 ou l'agent, avec les traces LangFuse et la **conversation** (mémoire avec `MessagesState` et un *checkpointer* LangGraph).

---

# Pour aller plus loin

## 17. Piste 1.1 — Découpage structurel par article

**Fichiers :**
- [`article_loader.py`](article_loader.py) → `uv run python article_loader.py 49` : le loader structurel (aperçu d'un article)
- [`ingest_articles.py`](ingest_articles.py) → `uv run python ingest_articles.py` : indexation dans la collection `constitution_articles`
- [`compare_chunking.py`](compare_chunking.py) → comparaison des deux découpages sur la recherche seule
- `uv run python evaluate.py v1-articles` : la V1 sur le nouveau découpage

**Installation :** `uv add pymupdf4llm`

### Concept : le découpage structurel

Jusqu'ici, on découpait **à l'aveugle** (tous les 1000 caractères). Un **découpage structurel** suit l'organisation du document : pour un texte de loi, **texte → titre → article → alinéas**. C'est souvent l'amélioration la plus rentable d'un RAG sur un document structuré (loi, contrat, documentation).

### Pourquoi changer d'extracteur ?

| Extracteur | Article 49, tel qu'extrait |
|---|---|
| `pypdf` | `engage devant l'Assemblée nationale la res ponsabilité du Gouvernement sur son \nprogramme ou…` : **une coupure à chaque ligne**, les paragraphes (donc les alinéas) sont perdus |
| `pymupdf4llm` | Du **Markdown** avec de vrais paragraphes : alinéa 1, alinéa 2, alinéa 3… |

C'est la limite identifiée en V4.3 : le juge ne pouvait pas compter les alinéas parce que l'extraction les avait perdus. **La qualité de l'extraction conditionne tout ce qui suit.**

### Les choix de conception

| Option | Retenue ? |
|---|---|
| Un chunk par article, avec pypdf | ❌ alinéas invisibles |
| Un chunk par alinéa | ❌ chunks d'une ligne, sans contexte (« Il est élu pour cinq ans » : qui ?) |
| **Un chunk par article, alinéas numérotés `[alinéa N]`, en-tête répété si l'article est découpé** | ✅ |

Exemple de chunk produit :

```
Constitution de 1958 — Titre V : Des rapports entre le parlement et le gouvernement — ARTICLE 49
[alinéa 1] Le Premier ministre, après délibération du conseil des ministres, engage devant l'Assemblée nationale…
[alinéa 2] L'Assemblée nationale met en cause la responsabilité du Gouvernement par le vote d'une motion de censure…
[alinéa 3] Le Premier ministre peut, après délibération du conseil des ministres, engager la responsabilité…
[alinéa 4] Le Premier ministre a la faculté de demander au Sénat l'approbation d'une déclaration de politique générale.

metadata : {'texte': 'Constitution de 1958', 'titre': 'Titre V : …', 'article': '49', 'page': 16, 'pages': '16-17', 'alineas': '1-4'}
```

- **L'en-tête** (texte, titre, article) fait partie du texte du chunk : il **enrichit l'embedding** (« Titre V : rapports entre le Parlement et le Gouvernement ») et aucun morceau d'article ne se retrouve sans son titre.
- **La métadonnée `texte`** distingue les articles homonymes : les articles 1 à 10 existent dans la Constitution **et** dans la Charte de l'environnement.
- Un article de plus de `MAX_CHARS = 2000` caractères (34, 65, 7, 73, 74) est découpé **entre deux alinéas** (jamais au milieu), avec l'en-tête répété « (suite) ».

### Les étapes du loader

1. **Extraire** le Markdown page par page (`pymupdf4llm.to_markdown(path, page_chunks=True)`).
2. **Nettoyer** : balises Markdown (`_`, `**`, `#`, `<sup>`), pieds de page (« 8 mars 2024 », numéros de page), titres espacés (« P R É A M B U L E »).
3. **Recoller** les paragraphes coupés par un changement de page : le précédent ne finit pas par une ponctuation finale, et le suivant commence par une minuscule.
4. **Parcourir la structure** (une petite *machine à états*) : un en-tête de texte annexe change le `texte`, « Titre II » change le `titre` (le paragraphe suivant est son nom), « ARTICLE 49 » commence un nouvel article, et tout le reste est un alinéa.

### Ce qu'on observe

```
146 chunks — taille : min 132, moyenne 665, max 2088
par texte : Constitution 115, Charte de l'environnement 11, Préambule de 1946 2, Déclaration de 1789 18
```

- **Couverture complète** : 110 articles de la Constitution (dont 28 de la forme « N-M »). Les articles 78 à 86 « manquent »… parce qu'ils ont été **abrogés** et ne figurent plus dans le texte. L'article 1 n'a pas de titre, car il **précède** le Titre premier. On a vérifié avant de conclure à un bug.
- **L'alinéa 2 de l'article 49**, coupé par le changement de page 16 → 17, est bien recollé.
- **Les en-têtes parasites** (« 8 mars 2024 N »), présents dans 40 chunks sur 117 avec l'ancien découpage, ont disparu.

**Recherche seule** (`compare_chunking.py`) :

| Découpage | Hit@1 | Hit@4 | MRR |
|---|---|---|---|
| 1000 caractères | 10/11 | 10/11 | 0.91 |
| Par article | 10/11 | 10/11 | 0.91 |

**V1 complète** (`evaluate.py v1-articles`, k = 1) : recherche 91 %, mots-clés 85 %, citations 9/10, **les mêmes scores** qu'avec l'ancien découpage. Mais :
- **les citations s'affinent** : « (page 11, **alinéa 18**) » pour l'IVG ;
- **le 49.3 échoue différemment** : la recherche ramène l'**article 73**, qui contient lui aussi les mots « alinéa 3 ». Le LLM répond alors « L'article 73 alinéa 3 permet… » (citation fausse, détectée).

> **Leçons :**
> 1. **Un meilleur découpage ne se voit pas forcément dans les scores** : sur ce jeu de test, la recherche était déjà à 91 %, et son seul échec (le 49.3) vient des **embeddings**, qui gèrent mal les identifiants. Le découpage n'y pouvait rien.
> 2. **Mais il prépare la suite** : chaque chunk commence par « ARTICLE 49 » et contient « [alinéa 3] », exactement les mots qu'une recherche **par mots-clés** saura repérer. → Brique 1.2 : la recherche hybride.
> 3. **Vérifier avant de conclure à un bug** : les « articles manquants » étaient abrogés.

---

## 18. Piste 1.2 — La recherche hybride (un résultat négatif)

**Fichier :** [`hybrid_search.py`](hybrid_search.py) → `uv run python hybrid_search.py "ta question"`
**Installation :** `uv add rank-bm25`

### Concept : deux recherches complémentaires

| | Embeddings (sémantique) | BM25 (mots-clés) |
|---|---|---|
| Principe | Proximité de **sens** entre vecteurs | Présence des **mots exacts** de la question, pondérée par leur rareté |
| Fort sur | Paraphrases, synonymes (« avortement » ≈ « IVG ») | Termes rares et exacts (codes, noms, « 49 ») |
| Faible sur | Identifiants exacts | Paraphrases : un mot absent du texte ne peut pas être trouvé |

**BM25** (*Best Matching 25*) est l'algorithme des moteurs de recherche classiques. Un mot rare (présent dans peu de chunks) pèse lourd, un mot fréquent pèse peu, et un mot répété dans un chunk compte de moins en moins (saturation).

**La fusion RRF** (*Reciprocal Rank Fusion*) combine les classements **sans comparer les scores** (un score BM25 et une similarité cosinus n'ont pas la même échelle) :

```python
def rrf_fusion(rankings, k):
    scores = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0) + 1 / (60 + rank)    # 60 : constante classique
    return sorted(scores, key=scores.get, reverse=True)[:k]
```

Un chunk bien classé par **les deux** recherches l'emporte.

**La tokenisation BM25** : minuscules, sans accents, sans **mots vides** (le, la, de, qui…) : « Que permet l'article 49 alinéa 3 ? » → `['permet', 'article', '49', 'alinea', '3']`.

### Ce qu'on observe

```
Question : Que permet l'article 49 alinéa 3 ?
  sémantique → ['art. 73', 'art. 34', 'art. 53-1', 'art. 3']
  BM25       → ['art. 20', 'art. 51', 'art. 7', 'art. 49']        ← l'article 49 seulement 4e !
  hybride    → ['art. 20', 'art. 51', 'art. 46', 'art. 3']

Question : La Constitution protège-t-elle l'accès à l'avortement ?
  sémantique → ['art. 34', 'art. Préambule', ...]                 ← le bon article en #1
  BM25       → ['art. 31', 'art. 1', 'art. VI', 'art. 74']        ← du bruit : « avortement » n'est pas dans le texte
  hybride    → ['art. Préambule', 'art. 1', 'art. 61-1', 'art. 5'] ← l'article 34 a disparu !
```

**Diagnostic :**
1. Les articles 20, 51 et 7 **mentionnent** « l'article 49 » (des renvois). BM25 ne sait pas qu'un **titre** « ARTICLE 49 » compte plus qu'un renvoi.
2. Quand la question **paraphrase** le texte, BM25 ne trouve rien de pertinent, et son **bruit** fait chuter le bon résultat sémantique lors de la fusion.

### Deux corrections testées

- **Renforcer le titre** (*field boosting*) : un jeton spécial `article49`, répété 3 fois, ajouté à chaque chunk de l'article 49 ; la question « article 49 » ou « le 49.3 » est convertie en ce même jeton.
- **Pondérer la fusion** : `1 / (60 + rang)` multiplié par 1 pour la sémantique, et par 0,5 pour BM25.

### Mesure sur les 11 questions factuelles

| Méthode | Hit@1 | Hit@4 | Questions pas en #1 |
|---|---|---|---|
| **Sémantique seule** | **10/11** | **10/11** | 49.3 |
| BM25 brut | 6/11 | 8/11 | mandat, IVG, révision, 49.3, fausse prémisse |
| Hybride brut (1:1) | 7/11 | 9/11 | mandat, IVG, révision, 49.3 |
| BM25 titre renforcé | 7/11 | 8/11 | mandat, IVG, révision, fausse prémisse (**49.3 enfin en #1**) |
| Hybride renforcé (1:1) | 7/11 | 9/11 | mandat, IVG, révision, 49.3 |
| Hybride renforcé (1:0,5) | 7/11 | 9/11 | mandat, IVG, révision, 49.3 |

> **Leçons :**
> 1. **Une technique populaire n'est pas une amélioration garantie.** La recherche hybride est souvent recommandée ; ici, elle **fait passer la recherche de 10/11 à 7/11**. Sans mesure, on l'aurait adoptée.
> 2. **Elle dépend du rapport entre les mots des questions et ceux des documents.** Elle brille quand les questions contiennent des **termes rares et exacts présents tels quels** dans les documents (références, noms propres, codes d'erreur). Nos questions **paraphrasent** un texte juridique : c'est le terrain des embeddings.
> 3. **Même renforcé, BM25 ne gagne pas la fusion pour le 49.3** : l'article 49 est absent du classement sémantique, donc la fusion le pénalise. Le besoin réel (« retrouver un article par son numéro ») est mieux servi par une **recherche exacte**, ce que le découpage structurel rend maintenant trivial grâce à la métadonnée `article`.
> 4. **Un résultat négatif bien mesuré est un vrai résultat** : on sait *pourquoi* ça ne marche pas, et dans quels cas ça marcherait.

**Décision :** on conserve la recherche sémantique sur le découpage par article. `hybrid_search.py` reste dans le projet comme référence.

---

## 19. Piste 1.3 — Filtre de métadonnée et bilan de la piste 1

**Fichiers modifiés :** [`agentic_rag.py`](agentic_rag.py), [`tool_agent.py`](tool_agent.py) (la V3 et l'agent utilisent désormais la collection `constitution_articles`, cf. `AGENTIC_COLLECTION` dans [`config.py`](config.py)).

### Concept : le filtre de métadonnée

Une base vectorielle ne fait pas que de la recherche par similarité : elle sait aussi **filtrer sur les métadonnées**, comme une base de données classique. Grâce au découpage structurel, chaque chunk porte `article` et `texte` : retrouver un article par son numéro devient une **requête exacte**.

**Avant** (V3.3, ancien découpage) : ~30 lignes. Regex sur les titres `ARTICLE N.`, parcours de tous les chunks dans l'ordre de lecture, règles d'arrêt au début de l'article suivant ou d'une nouvelle section (Charte, Titre…).

**Après** :

```python
def lookup_article(state):
    number = (state.get("article") or "").strip().lower().replace(" ", "")
    number = "1" if number in {"premier", "1er"} else number
    found = articles_store.get(
        where={"$and": [{"article": number}, {"texte": "Constitution de 1958"}]},   # pas la Charte !
        include=["documents", "metadatas"],
    )
    docs = [Document(page_content=t, metadata=m) for t, m in zip(found["documents"], found["metadatas"])]
    return {"documents": sorted(docs, key=lambda d: int(d.metadata["alineas"].split("-")[0]))}
```

```
49      → [art. 49, pages 16-17, alinéas 1-4]
7       → [art. 7, alinéas 1-7], [art. 7, alinéas 8-11]      ← article long : 2 chunks, remis dans l'ordre
120     → []                                                  ← n'existe pas → repli sur la recherche sémantique
```

> **Leçon :** **bien structurer les données à l'indexation simplifie tout le code en aval.** Le travail fait une fois dans `article_loader.py` remplace une logique fragile à chaque requête.

### Ce qu'on observe : les expériences sur le découpage par article

| Expérience | Découpage | Recherche | Mots-clés | Citations | **Fidélité** |
|---|---|---|---|---|---|
| `rag-v1` | 1000 caractères | 0.909 | 0.846 | 1.000 | 0.923 |
| `rag-v1-articles` | par article | 0.909 | 0.846 | 0.900 | 0.923 |
| `rag-agentic` (avant) | 1000 caractères | 0.909 | 0.846 | 1.000 | 0.846 |
| **`rag-agentic`** | **par article** | 0.909 | 0.846 | 1.000 | **0.923** |
| `rag-tools` (avant) | 1000 caractères | 1.000 | 0.846 | 1.000 | 0.769 |
| **`rag-tools`** | **par article** | **1.000** | **0.923** | **1.000** | **1.000** |

**Ce qui a changé, question par question :**

1. **Le 49.3 est enfin entièrement réussi** pour la V3 et l'agent (recherche, mots-clés, citations, fidélité) :
   > « L'article 49 alinéa 3 permet au Premier ministre […] d'engager la responsabilité du Gouvernement […]. Dans ce cas, ce projet est considéré comme adopté, sauf si une motion de censure […] est votée… »

   Le juge le note désormais **fidèle** : les alinéas étant numérotés dans le contexte (`[alinéa 3]`), « alinéa 3 » est vérifiable. **La fausse alerte de la V4.3 a disparu à la source**, par les données et non par le prompt.

2. **L'agent corrige maintenant la fausse prémisse**, alors qu'il l'acceptait et la justifiait par une citation fabriquée :
   > « Le mandat du Président de la République est de cinq ans, et non sept, conformément à l'article 6, alinéa 1, de la Constitution de 1958 (page 3). La durée de sept ans mentionnée dans la question n'est pas conforme au texte. »

   Hypothèse : avec l'ancien découpage, le contexte mélangeait les articles 6 et 7 et commençait par « 8 mars 2024 3 » ; le LLM a puisé dans l'article 7 (« vingt jours au moins… ») pour justifier « sept ans ». Avec un chunk **propre**, consacré au seul article 6 et précédé de son en-tête, la contradiction saute aux yeux.

3. **La V1 ne change pas** (même fidélité, une citation de moins) : avec k = 1, elle profitait déjà d'un contexte peu bruité.

4. **Restent** : la révision **incomplète** (le Congrès omis, mais la réponse est fidèle) et l'IVG, que le juge trouve trop libre (« protège l'accès à l'avortement »).

> **Leçons :**
> 1. **Le découpage structurel n'améliorait pas la recherche** (91 % dans les deux cas)… **mais il améliore nettement la génération et l'évaluation** : contexte propre, unités de sens complètes, alinéas vérifiables. Mesurer seulement la recherche aurait fait conclure à tort qu'il était inutile.
> 2. **Les versions les plus autonomes profitent le plus d'un contexte propre** : l'agent passe de la pire fidélité (0.769) à la meilleure (1.000).

---

## Bilan de la piste 1

| Brique | Résultat |
|---|---|
| 1.1 Découpage structurel | Recherche inchangée, mais contexte propre, alinéas explicites, citations à l'alinéa |
| 1.2 Recherche hybride | **Résultat négatif** : 10/11 → 7/11 ; inadaptée à des questions qui paraphrasent le texte |
| 1.3 Filtre de métadonnée | ~30 lignes → une requête ; **meilleure configuration du projet** : l'agent sur le découpage par article (fidélité 1.000, mots-clés 0.923) |

**La meilleure configuration :** l'agent à outils (premier tour imposé) sur le découpage par article.

---

*La piste 2 (modèle plus capable) est intégrée à la mise en production (phase P1, Amazon Bedrock).*

---

# Mise en production sur AWS

## 20. Production — Cadrage et documentation d'architecture

**Documentation :** [`docs/`](docs/README.md) : [historique](docs/historique.md), [feuille de route](docs/roadmap-production.md), [architecture en Mermaid](docs/architecture/README.md), [34 ADR](docs/adr/README.md).

### Concept : le AWS Well-Architected Framework

Un cadre d'AWS pour évaluer une architecture selon **6 piliers** : excellence opérationnelle, sécurité, fiabilité, efficacité des performances, optimisation des coûts et durabilité. Les piliers sont **en tension** (la haute disponibilité coûte cher) : il faut d'abord fixer l'**objectif** pour arbitrer.

### Concept : les ADR (*Architecture Decision Records*)

Une fiche par décision : **contexte**, **décision**, **options écartées**, **conséquences**. Un ADR accepté n'est jamais réécrit : une nouvelle décision crée un nouvel ADR qui le **remplace**. On garde ainsi la trace du *pourquoi*, qui disparaît sinon avec le temps (cf. [ADR-0002](docs/adr/0002-execution-100-locale-avec-ollama-qwen3-8b-bge-m3.md), remplacé en production par [ADR-0022](docs/adr/0022-amazon-bedrock-pour-la-generation-le-juge-et-les-embeddings.md)).

### Le cadrage en 11 questions

| # | Question | Décision | ADR |
|---|---|---|---|
| 1 | Objectif | Démo publique, budget < 20-30 €/mois | 0021 |
| 2 | Modèles | Amazon Bedrock | 0022 |
| 3 | Base vectorielle | Amazon S3 Vectors | 0023 |
| 4, 6 | Exécution | Lambda (conteneur) + Function URL derrière CloudFront (OAC), sans API Gateway | 0024 |
| 5 | Interface | Page statique S3 + CloudFront | 0025 |
| 6 | Abus et coûts | Défense en profondeur (WAF, origine verrouillée, plafond, limites, budgets) | 0026 |
| 7 | Infrastructure | Terraform modulaire en couches à états séparés | 0027 |
| 8 | Environnements | Dev + prod dans un compte, compte paramétré | 0028 |
| 9 | CI/CD | GitHub Actions + OIDC + évaluation avant la prod | 0029 |
| 10 | Région | Paris (`eu-west-3`), sous réserve de vérification | 0030 |
| 11 | Observabilité | CloudWatch + LangFuse, secrets en SSM | 0031 |

> **Leçons du cadrage :**
> 1. **Chaque choix du prototype doit être requestionné en production** : Ollama (~700 €/mois de GPU), Chroma (un seul serveur), `.env` (secrets en clair).
> 2. **Vérifier l'état actuel des services** plutôt que se fier à ses souvenirs : S3 Vectors (disponible depuis fin 2025) et le **forfait gratuit CloudFront incluant WAF** ont changé l'équation des coûts.
> 3. **Revenir sur une décision quand une nouvelle information la rend redondante** : API Gateway a été retiré au profit d'une Function URL, une fois CloudFront et WAF placés en façade.

---

## 21. P0 — Prérequis : outils, identité AWS, vérifications

### Outils

```bash
brew install awscli                                 # AWS CLI v2
brew tap hashicorp/tap && brew install hashicorp/tap/terraform   # Terraform (dépôt officiel HashiCorp)
```

Homebrew ne propose plus qu'une ancienne version de Terraform depuis son changement de licence (BSL) : on passe par le dépôt de HashiCorp.

### Concept : IAM ou IAM Identity Center ?

| | IAM (utilisateurs IAM) | **IAM Identity Center** (SSO) |
|---|---|---|
| Identifiants | **Permanents** (mot de passe, clés d'accès) | **Temporaires** (sessions de quelques heures) |
| Page de connexion | `https://<compte>.signin.aws.amazon.com/console` | `https://d-xxxxxxxxxx.awsapps.com/start` (portail) |
| Recommandation AWS | À éviter pour les humains | ✅ Méthode recommandée |

Activer Identity Center **avec AWS Organizations** crée une organisation dont le compte devient le compte de gestion (gratuit). La variante « instance de compte » ne permet pas de se connecter à un compte AWS.

**Mise en place :** activer Identity Center (région `eu-west-3`) → créer un utilisateur (invitation par e-mail, MFA) → créer un *permission set* `AdministratorAccess` → l'assigner au compte → récupérer l'« AWS access portal URL » → `aws configure sso --profile rag-dev`.

```bash
aws sso login --profile rag-dev                      # renouveler la session (quelques heures)
aws sts get-caller-identity --profile rag-dev        # → assumed-role/AWSReservedSSO_AdministratorAccess_…/guillaume
```

**Pièges rencontrés :**
1. Confondre **IAM** (« Sign-in URL for IAM users ») et **IAM Identity Center** (« AWS access portal URL »).
2. `No AWS accounts are available to you` : l'utilisateur n'était pas encore **assigné** au compte avec un *permission set* (ou l'assignation n'était pas encore déployée).

### Vérifications dans le compte

```bash
aws bedrock list-foundation-models --by-provider anthropic      # modèles Claude disponibles
aws bedrock list-foundation-models --by-output-modality EMBEDDING
aws bedrock list-inference-profiles                              # profils eu.* / global.*
aws s3vectors list-vector-buckets
aws freetier get-account-plan-state --region us-east-1
aws lambda get-account-settings
```

| Vérification | Résultat |
|---|---|
| Claude | Haiku 5.5 et Sonnet 5.5 via profils **`eu.`** (données dans l'UE). Fable 5.1 seulement via **`global.`** (peut sortir de l'UE) → écarté |
| Embeddings | Titan Text Embeddings V2 et Cohere Embed Multilingual v3 **en région** ; Cohere Embed v4 via `eu.` |
| Appels Bedrock | ⏳ `AccessDeniedException: Your account is currently being verified` : vérification du compte par AWS (< 2 h), **sans rapport avec IAM** |
| S3 Vectors | ✅ accessible à Paris |
| Offre du compte | `PAID` → éligible au forfait gratuit CloudFront |
| Lambda | ⚠️ **10 exécutions simultanées pour tout le compte** |

> **Leçons :**
> 1. **Lire le message d'erreur en entier** : un `AccessDeniedException` n'est pas toujours un problème de permissions (ici, la vérification du compte).
> 2. **Les profils d'inférence sont une décision de localisation des données** : `eu.` reste dans l'UE, `global.` peut router partout.
> 3. **Les quotas d'un compte récent sont réduits.** AWS impose de garder au moins 10 exécutions Lambda **non réservées** : avec un plafond de 10, aucune réservation n'est possible, ce qui neutralise la couche 3 de la défense en profondeur (ADR-0026). → Demande d'augmentation de quota en P3.

---

### Plafonner la Lambda à 1 ou 2 exécutions ? Pas encore possible

La **concurrence réservée** est le seul moyen de plafonner une fonction Lambda. Mais une réservation est **retirée de la réserve commune du compte**, qui ne peut pas descendre sous 10 :

| Limite du compte | Réservation | Réserve commune restante | Accepté ? |
|---|---|---|---|
| 10 (compte récent) | 1 ou 2 | 9 ou 8 | ❌ |
| ≥ 12 | 2 | ≥ 10 | ✅ |

**Décisions :** demander une **augmentation de quota** après la vérification du compte, puis réserver **2 en prod et 1 en dev** ; et ajouter une **6e couche** de défense : un **coupe-circuit budgétaire** (*AWS Budgets Action* qui attache une politique IAM interdisant Bedrock au rôle de la Lambda au-delà d'un seuil). Il arrête la dépense même si toutes les autres couches cèdent.

### Les serveurs MCP AWS

**MCP** (*Model Context Protocol*) : un protocole qui donne à un assistant de code (ici Claude Code) des **outils** supplémentaires. Le **serveur MCP AWS managé** donne accès à la documentation AWS officielle à jour, à la disponibilité des services par région et aux procédures d'AWS. Le *proxy* local signe les requêtes avec les identifiants AWS (SigV4).

Configuration retenue (ADR-0035), au niveau du **projet** (`.mcp.json`, versionné) :

```json
{"mcpServers": {"aws-mcp": {"type": "stdio", "command": "uvx", "args": [
  "--python", "3.13", "mcp-proxy-for-aws-cli@1.7.0", "https://aws-mcp.eu-central-1.api.aws/mcp",
  "--profile", "rag-dev", "--read-only", "--metadata", "AWS_REGION=eu-west-3"]}}}
```

| Réglage | Pourquoi |
|---|---|
| Point d'accès Francfort | Requêtes dans l'UE |
| `mcp-proxy-for-aws-cli@1.7.0` | Distribution recommandée, **dépendances transitives figées** (sécurité de la chaîne d'approvisionnement) ; jamais `@latest` |
| `--read-only` | Consulter seulement ; toute modification passe par Terraform (moindre privilège, traçabilité) |
| `--python 3.13` | Python 3.15 (installé par Homebrew avec l'AWS CLI) n'a pas de *wheel* `pydantic-core` : **la leçon de l'étape 1 revient** |

Test manuel (requête MCP `initialize` puis `tools/list`) : **6 outils** en lecture seule (`search_documentation`, `read_documentation`, `get_regional_availability`, `list_regions`, `retrieve_skill`, `get_tasks`).

**Pièges rencontrés :**
1. Un serveur `aws-mcp` global existait déjà, **en échec** (aucun profil par défaut), avec `@latest` et le point d'accès américain → supprimé, remplacé par la configuration du projet.
2. Deux serveurs de même nom dans deux portées → Claude Code signale le doublon.
3. `uvx` choisit le **Python le plus récent** disponible, et non celui du projet.

> **Mise à jour (2026-11-30, ADR-0091) :** proxy passé en **2.0.0** (fastmcp 4, SDK MCP v2 ; mêmes options, mêmes 6 outils). Un troisième serveur, **`langchain-docs`** (`https://docs.langchain.com/mcp`, HTTP), apporte la documentation officielle de LangChain et LangGraph ; son outil `submit_feedback`, qui envoie des données, est refusé dans `.claude/settings.json`.

---

## 22. P1.1 — Le paquet de production `rag_app`

**Code :** [`src/rag_app/`](src/rag_app/__init__.py) · **Tests :** [`tests/`](tests/) · **ADR :** [0036](docs/adr/0036-code-de-production-dans-un-paquet-src-rag-app-a-cote-du-laboratoire.md) · **Schéma :** [08-application-rag-app](docs/architecture/08-application-rag-app.md)

```bash
uv run pytest -q                                              # 19 tests, sans réseau
RAG_COLLECTION=constitution_app uv run python -m rag_app.ingest
RAG_COLLECTION=constitution_app uv run python evaluate.py app
```

### Concept : laboratoire et production

Les scripts à la racine restent le **laboratoire** (exploration, tags `v1` à `v4`). Le code de production est **réorganisé** dans un paquet installable (`src/` layout, backend `uv_build`), avec trois exigences que les scripts n'avaient pas :

| Exigence | Mise en œuvre |
|---|---|
| **Configurable** sans toucher au code | `config.Settings` (`pydantic-settings`) : tout vient des variables `RAG_*` (fournisseur, modèles, région, base, limites) — principe *12-factor* |
| **Interchangeable** | `providers` (Ollama ou Bedrock) et `store` (interface `ArticleStore` : Chroma, puis S3 Vectors) ; l'agent ne connaît que des abstractions |
| **Testable** | Dépendances **injectées** (`build_agent(llm, store, settings)`) et logique pure séparée des entrées/sorties (`chunk_paragraphs` ne lit pas de PDF) |

### Concept : l'injection de dépendances

```python
graph = build_agent(build_chat_model(settings), build_store(settings), settings)   # production
graph = build_agent(FakeChatModel(), FakeStore({...}), settings)                  # test
```

L'agent **reçoit** ses dépendances au lieu de les créer : en test, on lui passe des **doublures** (un LLM qui répond une phrase fixe, une base en mémoire qui enregistre les appels). Le graphe testé est le **vrai** graphe.

### Les tests (19, en < 1 s)

| Fichier | Ce qui est vérifié |
|---|---|
| `test_chunking.py` | Nettoyage, pieds de page, recollage entre pages, structure titre/article/alinéas, articles homonymes de la Charte, découpe d'un article long avec en-tête répété |
| `test_store.py` | « Premier »/« 1er » → « 1 » ; « 49-3 » → essai de « 49 » ; tri des chunks par alinéa |
| `test_agent.py` | Routage du premier appel (6 cas, dont « 5.5 ans » qui ne doit pas être pris pour un article) ; limites de la question ; **agent complet** avec doublures |
| `test_config.py` | Valeurs par défaut locales ; surcharge par variables d'environnement |

### Ce qu'on observe : l'équivalence

```
146 chunks indexés — fournisseur ollama, embeddings bge-m3, collection constitution_app
RÉSULTATS — paquet rag_app (agent à outils)
  Recherche  — bonne page transmise : 11/11 (100%)   MRR : 1.00
  Génération — mots-clés présents : 12/13 (92%)
  Citations  — pages correctes : 11/11
```

**Exactement les scores** de la meilleure configuration du laboratoire : la réorganisation n'a rien cassé. `evaluate.py` reste le banc d'essai commun (nouveau pipeline `app`).

### Améliorations au passage

- `max_output_tokens` **toujours explicite** : sur Bedrock, une valeur absente réserve le maximum du modèle et provoque des `ThrottlingException` inattendues.
- L'ingestion **ne vide que sa collection** (jamais tout `chroma_db/`).
- Le calcul des numéros d'alinéas ne dépend plus de `list.index()` (qui se trompait si deux alinéas avaient le même texte).
- Bedrock renvoie parfois le contenu sous forme de **liste de blocs** : `ask()` le normalise en texte.

**Piège rencontré :** `PIPELINES` (dans `evaluate.py`) référençait `app_pipeline` **avant** sa définition → `NameError`. Corrigé par une `lambda` qui diffère la référence.

---

## 23. P1.2 — Choisir l'embedding Bedrock par la mesure

**Script :** [`compare_embeddings.py`](compare_embeddings.py) · **Jeu difficile :** [`retrieval_hard.json`](retrieval_hard.json) · **ADR :** [0037](docs/adr/0037-embeddings-de-production-cohere-embed-v4-via-profil-eu.md)

### Bedrock disponible… presque

Après la vérification du compte : **Haiku 4.5, Sonnet 4.6 et les embeddings répondent** ; **Claude Haiku 5.5 et Sonnet 5.5 renvoient « not available for this account »**, et `aws bedrock get-use-case-for-model-access` indique que le **formulaire de cas d'usage Anthropic** n'a pas été rempli. Décision : travailler avec **Haiku 4.5 et Sonnet 4.6** pour l'instant.

### Indexer avec plusieurs modèles, sans toucher au code

```bash
export RAG_MODEL_PROVIDER=bedrock RAG_AWS_PROFILE=rag-dev
RAG_EMBEDDING_MODEL=amazon.titan-embed-text-v2:0 RAG_COLLECTION=constitution_titan_v2 uv run python -m rag_app.ingest
RAG_EMBEDDING_MODEL=eu.cohere.embed-v4:0        RAG_COLLECTION=constitution_cohere_v4 uv run python -m rag_app.ingest
```

C'est le bénéfice direct de P1.1 : **une configuration par variables d'environnement**.

### Trois pièges rencontrés

1. **Les similarités ne se comparent pas d'un modèle à l'autre.** Titan donne 0.855 et Cohere 0.690 pour le même couple question/article : chaque modèle a son échelle. Seuls les **classements** (Hit@k, MRR) se comparent.
2. **Chaque modèle a une taille d'entrée maximale.** Cohere Multilingual v3 accepte **512 tokens** (LangChain refuse au-delà de 2048 caractères) : nos articles les plus longs dépassaient. **Le découpage et l'embedding ne se choisissent pas indépendamment.** Pour le mesurer quand même, un adaptateur `TruncatingEmbeddings` tronque le texte **à vectoriser** tout en stockant le texte complet.
3. **zsh ne découpe pas une variable en mots** comme bash (`set -- $pair`) : le nom de collection arrivait vide.

### Un jeu de test trop facile ne départage pas

| Modèle | Jeu de référence (11) Hit@1 | Jeu difficile (17) Hit@1 | Hit@4 | MRR | Latence |
|---|---|---|---|---|---|
| bge-m3 (local) | 10/11 | 10/17 | 16/17 | 0.75 | 18 ms |
| Titan V2 | 10/11 | 11/17 | 14/17 | 0.73 | 86 ms |
| Cohere Multilingual v3 | 10/11 | **14/17** | **17/17** | 0.90 | 145 ms |
| **Cohere Embed v4** (`eu.`) | **11/11** | **14/17** | **17/17** | **0.91** | 200 ms |

Le **jeu difficile** (paraphrases éloignées du texte, 5 questions en anglais, articles attendus **vérifiés automatiquement** dans le texte) révèle des écarts invisibles sur le jeu de référence :

1. **Les modèles Cohere surclassent Titan** sur les paraphrases, et ramènent **toujours** le bon article dans les 4 premiers (17/17) : c'est ce que reçoit l'agent.
2. **Titan est faible en anglais** (« How can the constitution be amended? » raté).
3. **Les articles longs restent difficiles pour tous** (« rip », article 11, raté en #1 par les quatre modèles).

### La décision : Cohere Embed v4

À qualité égale avec Cohere v3 (MRR 0.91 contre 0.90), v4 **supprime la contrainte de taille** (128 000 tokens), appartient à la génération actuelle, et garde les données dans l'UE (profil `eu.`). Coût : +55 ms par question et une politique IAM qui doit autoriser **le profil d'inférence et le modèle dans toutes les régions du profil**.

> **Leçons :**
> 1. **Construire un jeu de test qui départage** : si tous les candidats réussissent, la mesure ne dit rien.
> 2. **Vérifier la taille d'entrée du modèle d'embedding** avant de fixer la taille des chunks.
> 3. **Comparer des classements, pas des scores bruts**, entre modèles différents.

---

## 24. P1.3 — Choisir le modèle de génération : qualité, fidélité, latence, coût

**Script :** [`compare_models.py`](compare_models.py) · **ADR :** [0038](docs/adr/0038-modele-de-generation-claude-haiku-4-5-via-profil-eu.md)

### Obstacle : le formulaire Anthropic

Tous les modèles **Claude** sur Bedrock exigent un **formulaire de cas d'usage** (une fois par compte). Les premiers appels réussis bénéficiaient d'une tolérance, puis : `Model use case details have not been submitted for this account`. Un **particulier** peut le remplir honnêtement : nom (individuel), URL du dépôt GitHub ou du profil LinkedIn, usage « projet personnel d'apprentissage ». Après soumission, l'accès a pris **une minute** à se propager. Les modèles 5.5 restent « not available for this account » (restriction distincte).

### Concept : choisir un modèle, c'est arbitrer entre quatre critères

| Critère | Mesure |
|---|---|
| Qualité | Recherche, mots-clés, citations (`evaluate.py`) |
| **Fidélité** | Juge qwen3:8b méta-évalué (V4) |
| Latence | Médiane par question (une démo doit répondre en quelques secondes) |
| **Coût** | Tokens consommés × tarif officiel (API AWS Pricing) |

L'agent remonte désormais `input_tokens` et `output_tokens` (somme des `usage_metadata` des messages du LLM) : utile aussi pour suivre les coûts en production.

### Tarifs officiels (eu-west-3, profil géographique, $ par million de tokens)

```bash
aws pricing get-products --region us-east-1 --service-code AmazonBedrockFoundationModels \
    --filters "Type=TERM_MATCH,Field=regionCode,Value=eu-west-3"
```

| Modèle | Entrée | Sortie |
|---|---|---|
| Claude Haiku 4.5 | 1.10 | 5.50 |
| Claude Sonnet 4.6 | 3.30 | 16.50 |
| Cohere Embed v4 | 0.12 | — |

Piège : les modèles Claude récents ne sont **pas** dans le code de service `AmazonBedrock` mais dans **`AmazonBedrockFoundationModels`** (vendus via AWS Marketplace).

### Ce qu'on observe

| Modèle | Mots-clés | Fidélité | Latence | Tokens (entrée/sortie) | Coût / 1000 q |
|---|---|---|---|---|---|
| qwen3:8b (local) | 12/13 | 13/13 | 4.1 s | 1371 / 49 | — |
| Claude Haiku 4.5 | 13/13 | 13/13 | 2.1 s | 1961 / 100 | 2.71 $ |
| Claude Sonnet 4.6 | 13/13 | **11/13** | 2.1 s | 1895 / **149** | **8.71 $** |

1. **L'entrée domine** (~2000 tokens par question : articles récupérés + description des outils + historique) : c'est le prix des tokens d'entrée qui fait la facture.
2. **Sonnet complète avec sa mémoire** : « depuis la révision constitutionnelle **de 2024** », « **depuis 2000** ». Justes, mais absents du contexte → **infidèles**. Il écrit aussi 50 % plus long (titres, emojis).
3. **Une faille dans notre règle des refus.** La réponse de Haiku à la fausse prémisse commençait par « Je ne sais pas… » puis ajoutait « avant 2000, le mandat était de sept ans » : `startswith("Je ne sais pas")` l'avait déclarée fidèle **sans la juger**. **Une règle de code trop large crée un angle mort.**

### Deux corrections, puis nouvelle mesure

1. **Règle des refus stricte** : seule une réponse **exactement** égale au message de refus est fidèle d'office.
2. **Prompt de production** : « N'ajoute aucune information absente des extraits, même exacte : ni date, ni historique, ni interprétation. »

| Claude Haiku 4.5 | Mots-clés | Fidélité | Latence | Sortie | Coût / 1000 q |
|---|---|---|---|---|---|
| Avant | 13/13 | 13/13 (dont 1 faux positif) | 2.1 s | 100 tokens | 2.71 $ |
| **Après** | **13/13** | **13/13** (jugées) | **1.7 s** | **82 tokens** | **2.65 $** |

> « Je ne sais pas : cette information n'est pas dans la Constitution. La Constitution indique que le Président de la République est élu pour **cinq ans** (article 6), non sept ans. La Constitution ne fournit pas les raisons ou justifications de cette durée de mandat. »

Plus de date extérieure ; et pour l'IVG, Haiku parle désormais de « **liberté** constitutionnelle » (le terme exact) et non de « droit ».

**Décision : Claude Haiku 4.5** (ADR-0038) — qualité maximale mesurée, 1.7 s, ~0.003 $ par question.

> **Leçons :**
> 1. **Le moins cher qui atteint le niveau visé** : le modèle le plus capable (Sonnet) n'est pas le meilleur choix ici ; il est plus cher et plus enclin à compléter avec sa mémoire.
> 2. **Ouvrir les cas qui réussissent, pas seulement ceux qui échouent** : le faux positif de la règle des refus n'apparaissait dans aucun tableau.
> 3. **Mesurer après chaque correction** : la consigne anti-ajouts a aussi raccourci les réponses (moins de tokens de sortie, donc moins cher et plus rapide).

---

## 25. P1.4 — Le point d'entrée Lambda

**Code :** [`src/rag_app/handler.py`](src/rag_app/handler.py) · **Tests :** [`tests/test_handler.py`](tests/test_handler.py) · **ADR :** [0039](docs/adr/0039-point-d-entree-lambda-gestionnaire-simple-sans-streaming.md)

```bash
uv run python -m rag_app.handler "Que dit le 49.3 ?"     # exécution locale, sans AWS Lambda
```

### Concept : le gestionnaire Lambda

Lambda appelle une fonction Python `handler(event, context)` à chaque requête :
- `event` : la requête HTTP, au **format 2.0** d'une Function URL (`requestContext.http.method`, `rawPath`, `body`, `isBase64Encoded`) ;
- `context` : des informations d'exécution (`aws_request_id`, temps restant…).

Elle renvoie `{"statusCode", "headers", "body"}`.

### Choix : un gestionnaire simple, sans streaming

Le runtime Python de Lambda ne gère pas le *streaming* nativement (il faudrait FastAPI + l'extension Lambda Web Adapter). Avec 1.7 s de réponse, le gain serait faible : on garde un gestionnaire **fin** (valider, appeler l'agent, formater). Toute la logique étant dans le paquet, changer de point d'entrée plus tard reste simple.

### Les bonnes pratiques appliquées

| Pratique | Mise en œuvre |
|---|---|
| **Réutiliser entre invocations** ce qui est coûteux | Le graphe (modèle, base, outils) est construit au premier appel d'un environnement d'exécution (*démarrage à froid*) puis gardé en mémoire |
| **Valider avant de dépenser** | Taille du corps ≤ 4 Ko, JSON, champ `question`, longueur max : erreur **400** explicite, **sans appel à Bedrock** |
| **Ne rien divulguer** | Erreur interne → **500** générique ; détail (trace, ARN) seulement dans les journaux |
| **Journaux structurés** | Une ligne JSON par événement (`answered`, `bad_request`, `internal_error`) : latence, outils, tokens, **longueur** de la question (jamais son contenu) — exploitable dans CloudWatch Logs Insights |
| **Sources sans doublon** | Un article découpé en plusieurs chunks n'apparaît qu'une fois |

### Ce qu'on observe (Bedrock : Claude Haiku 4.5 + Cohere Embed v4)

```
{"event": "answered", "latency_ms": 3126, "question_chars": 17, "tool_calls": ["get_article({'number': '49'})"],
 "input_tokens": 1552, "output_tokens": 172}
200 {"answer": "L'article 49, alinéa 3 (le « 49.3 ») dit que : Le Premier ministre peut engager la responsabilité
     du Gouvernement […] considéré comme adopté automatiquement, sauf si une motion de censure […] (page 16)",
     "sources": [{"texte": "Constitution de 1958", "article": "49", "alineas": "1-4", "pages": "16-17"}]}

{"event": "bad_request", "reason": "La question dépasse 500 caractères."}
400 {"error": "La question dépasse 500 caractères."}
```

Les 3.1 s incluent la construction de l'agent (démarrage à froid) ; les appels suivants la réutilisent.

### Tests (11 nouveaux, 30 au total)

Faux événements de Function URL (`make_event`) et graphe construit sur des doublures : réponse et sources dédupliquées, corps encodé en base64, **six cas de requête invalide** (non-JSON, champ absent, type incorrect, vide, trop long, corps trop gros), route de santé, 404/405, et **erreur interne non divulguée**.

---

## Bilan de P1

| Brique | Résultat |
|---|---|
| P1.1 | Paquet `src/rag_app` configurable (`RAG_*`), fournisseurs Ollama/Bedrock, interface de base d'articles, tests |
| P1.2 | Embeddings : **Cohere Embed v4** (jeu difficile : Hit@4 17/17, MRR 0.91) |
| P1.3 | Génération : **Claude Haiku 4.5** (fidélité 13/13, 1.7 s, 2.65 $ / 1000 questions) ; prompt anti-ajouts ; règle des refus stricte |
| P1.4 | Gestionnaire Lambda simple, validé en local sur Bedrock |

**Critère de fin atteint :** la même base de code tourne en local (Ollama) et sur Bedrock, et Bedrock fait au moins aussi bien que qwen3:8b.

---

## 26. P2.1 — Outillage IaC et contrôles automatiques

**Fichiers :** [`.pre-commit-config.yaml`](.pre-commit-config.yaml), [`.tflint.hcl`](.tflint.hcl), [`.mcp.json`](.mcp.json) · **ADR :** [0040](docs/adr/0040-outillage-iac-pre-commit-tflint-checkov-gitleaks-et-mcp-terraform-hashicorp.md)

### Les outils

| Outil | Rôle | Installation |
|---|---|---|
| **tflint** | Erreurs et mauvaises pratiques propres à AWS (argument obsolète, valeur impossible…) | `brew install terraform-linters/tap/tflint` (retiré du catalogue principal) |
| **checkov** | Sécurité de l'infrastructure (bucket public, chiffrement absent, journaux désactivés…) | `brew install checkov` |
| **terraform-docs** | Documentation des modules (entrées, sorties) générée dans leur `README.md` | `brew install terraform-docs` |
| **pre-commit** | Lance tous les contrôles **avant chaque commit** | `brew install pre-commit` puis `pre-commit install` |
| **gitleaks** | Bloque un commit qui contiendrait un secret (clé AWS, jeton LangFuse) | via pre-commit |

```bash
pre-commit run --all-files     # tous les contrôles, sur tout le dépôt
tflint --init                  # télécharge le jeu de règles AWS déclaré dans .tflint.hcl
```

Première exécution : tout passe, sauf `end-of-file-fixer` qui retire une ligne vide finale en trop (`graph_rag.py`). Les contrôles Terraform sont « Skipped » : le dossier `infra/` n'existe pas encore.

### Le MCP Terraform : un détour instructif

1. Le serveur d'**AWS Labs** (`awslabs.terraform-mcp-server`) **plantait** : il ne figeait pas sa dépendance `mcp`, et `uvx` a installé `mcp` 2.x, où `FastMCP` a été renommé. Avec `--with "mcp<2"` il démarre… mais **tous ses outils sont « DEPRECATED »** et le paquet est **retiré** de PyPI au profit du serveur de **HashiCorp**.
2. Le serveur de **HashiCorp** est un **binaire Go**, publié sur releases.hashicorp.com avec un fichier d'empreintes :

```bash
curl -sSfO https://releases.hashicorp.com/terraform-mcp-server/1.3.0/terraform-mcp-server_1.3.0_darwin_arm64.zip
curl -sSfO https://releases.hashicorp.com/terraform-mcp-server/1.3.0/terraform-mcp-server_1.3.0_SHA256SUMS
grep darwin_arm64 terraform-mcp-server_1.3.0_SHA256SUMS | shasum -a 256 -c -     # → OK
```

Configuration (`.mcp.json`) : `terraform-mcp-server stdio --toolsets registry`, `ENABLE_TF_OPERATIONS=false` → **9 outils de documentation** (fournisseurs, modules, politiques), aucune action.

> **Leçons :**
> 1. **Figer aussi les dépendances transitives** : un paquet qui ne le fait pas casse le jour où une dépendance sort une version majeure (c'est exactement ce que protège `mcp-proxy-for-aws-cli`).
> 2. **Vérifier l'empreinte d'un binaire téléchargé** avant de l'exécuter (et, pour aller plus loin, la signature GPG du fichier d'empreintes).
> 3. **Les outils de l'écosystème bougent vite** : retrait de Homebrew (tflint, Terraform), dépréciation (MCP AWS Labs). Toujours vérifier la source officielle actuelle.

> **Mise à jour (2026-11-30, ADR-0091) :** binaire passé en **1.4.1** (même procédure, empreinte vérifiée). Toujours 9 outils, mais `search_providers` devient `search_provider_docs` : une mise à jour mineure peut renommer un outil.

---

## 27. P2.2 — Le bootstrap de l'état Terraform

**Code :** [`infra/bootstrap/`](infra/bootstrap/README.md) · **ADR :** [0041](docs/adr/0041-etat-terraform-bucket-s3-amorce-sse-s3-verrouillage-natif.md)

### Concepts Terraform

| Concept | Définition |
|---|---|
| **Provider** | Le plugin qui parle à une API (ici `hashicorp/aws`), version figée (`~> 6.69` : ≥ 6.69, < 7.0) |
| **Resource** | Un objet géré par Terraform (`aws_s3_bucket`, `aws_s3_bucket_versioning`…) |
| **Data source** | Une donnée **lue** sans être gérée (`aws_caller_identity` : le numéro de compte) |
| **State** | Le fichier où Terraform consigne ce qu'il gère : c'est lui qui permet à `plan` de calculer la différence |
| **Backend** | L'endroit où l'état est stocké (local, ou S3) |
| **plan / apply** | `plan` calcule les changements **sans rien faire** ; `apply` exécute **exactement** un plan enregistré |

Organisation des fichiers (convention) : `versions.tf` (versions), `providers.tf` (fournisseur, étiquettes par défaut), `variables.tf`, `main.tf`, `outputs.tf`, `backend.tf`.

### Le problème de l'œuf et de la poule

L'état doit vivre dans un bucket S3… que Terraform doit créer. Solution :
1. créer le bucket avec un **état local** ;
2. déclarer le bucket comme **backend** (`backend.tf`) ;
3. `terraform init -migrate-state` : Terraform **copie l'état local dans le bucket**.

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/bootstrap init
terraform -chdir=infra/bootstrap plan -out=bootstrap.tfplan     # 7 to add
terraform -chdir=infra/bootstrap apply bootstrap.tfplan          # exécute EXACTEMENT ce plan
# ajout de backend.tf, puis :
terraform -chdir=infra/bootstrap init -migrate-state -force-copy
terraform -chdir=infra/bootstrap plan                           # → No changes
```

### Pourquoi 7 ressources pour un bucket ?

Depuis la version 4 du fournisseur AWS, chaque réglage est une **ressource distincte** (`_versioning`, `_server_side_encryption_configuration`, `_public_access_block`, `_ownership_controls`, `_lifecycle_configuration`, `_policy`) : on modifie un réglage sans toucher aux autres.

### Contrôles

- `terraform fmt`, `validate` : OK ; **tflint** : aucun problème ; **checkov** : 18 contrôles réussis, 0 échec.
- **Piège :** quatre exceptions `#checkov:skip` déclarées n'étaient **pas évaluées** par cette version de checkov. Une exception inutile est trompeuse (elle laisse croire à une dérogation) : remplacées par des commentaires « risques acceptés ».

### Vérification auprès d'AWS (pas seulement dans le code)

| Contrôle | Résultat |
|---|---|
| `get-bucket-versioning` | `Enabled` |
| `get-bucket-encryption` | `AES256` |
| `get-public-access-block` | `True` ×4 |
| Requête réelle en **HTTP** | **403** |

> **Leçons :**
> 1. **`plan` puis `apply` du plan enregistré** : on valide exactement ce qui sera fait.
> 2. **« No changes » après `apply`** est la preuve que le code décrit fidèlement l'infrastructure.
> 3. **Aucun secret dans l'état** : c'est ce qui rend le chiffrement SSE-S3 suffisant.
> 4. **Vérifier dans le service réel**, pas seulement dans le code.

---

## 28. P2.3 — Premier module et première couche : la base vectorielle

**Code :** [`infra/modules/vector-store/`](infra/modules/vector-store/README.md), [`infra/envs/dev/data/`](infra/envs/dev/data/README.md)

### Concept : module et couche

| | **Module** (`infra/modules/…`) | **Couche** (`infra/envs/<env>/<couche>`) |
|---|---|---|
| Rôle | Brique **réutilisable** : décrit *comment* créer une ressource | **Instance** pour un environnement : *quelles valeurs* et *où* |
| Connaît l'environnement, le compte ? | Non (tout passe par des variables) | Oui (nommage, étiquettes, backend) |
| A un état Terraform ? | Non | **Oui**, une clé par couche (`dev/data/terraform.tfstate`) |
| Fige la version du fournisseur ? | Non : version **minimale** (`>= 6.69`) | Oui (`~> 6.69` + `.terraform.lock.hcl`) |

```hcl
module "vector_store" {
  source          = "../../../modules/vector-store"
  bucket_name     = "${local.prefix}-vectors"          # rag-dev-vectors
  index_name      = "constitution-articles"
  dimension       = var.embedding_dimension            # 1536 (Cohere Embed v4)
  distance_metric = "cosine"
  non_filterable_metadata_keys = ["_page_content", "titre", "pages", "alineas", "source"]
}
```

**Variables validées** dans le module : nom de bucket (format S3), dimension entière entre 1 et 4096, métrique `cosine` ou `euclidean`. Une erreur est détectée au `plan`, pas au milieu d'un `apply`.

### Vérifier le fournisseur avant d'écrire

S3 Vectors est récent : on a vérifié dans le **schéma du fournisseur installé** (`terraform providers schema -json`) que les ressources existent et quelle est leur forme exacte (`encryption_configuration` est une **liste d'objets**, `metadata_configuration` un **bloc**). Plus fiable qu'un souvenir ou un tutoriel.

### Concept : le contrat inter-couches

La couche `app` (P3) a besoin du nom de l'index. Deux façons de le lui donner :

| Option | Couplage |
|---|---|
| `terraform_remote_state` (lire l'état de la couche `data`) | **Fort** : `app` dépend de la structure interne de l'état de `data` et doit pouvoir le lire |
| **Paramètres SSM publiés par `data`** | **Faible** : `app` ne connaît que des noms de paramètres (un « contrat ») |

```hcl
resource "aws_ssm_parameter" "contract" {
  for_each = local.contract                                     # 5 paramètres, une seule déclaration
  name     = "/${var.project}/${var.environment}/vector-store/${each.key}"
  type     = "String"                                           # valeurs non secrètes
  value    = each.value
}
```

Le contrat inclut le **modèle d'embedding** : l'index n'a de sens qu'avec le modèle qui l'a construit (ADR-0037). La couche `app` pourra le vérifier.

### Ce qu'on observe

```
Plan: 7 to add  →  Apply complete! Resources: 7 added  →  plan : No changes
index : dimension 1536, cosine, float32, non filtrables [_page_content, alineas, pages, source, titre]
/rag/dev/vector-store/bucket-name      rag-dev-vectors
/rag/dev/vector-store/embedding-model  eu.cohere.embed-v4:0
/rag/dev/vector-store/index-arn        arn:aws:s3vectors:eu-west-3:…:bucket/rag-dev-vectors/index/constitution-articles
```

Contrôles : tflint sans remarque, checkov 18 réussis / 0 échec.

> **Leçons :**
> 1. **Module = comment, couche = quoi et où** : le même module servira à `prod` avec d'autres valeurs.
> 2. **Valider les variables d'un module** : les erreurs remontent au `plan`.
> 3. **Coupler les couches par un contrat explicite** (SSM), pas par leur état interne.
> 4. **Dimension et métrique d'un index sont définitives** : choisir l'embedding avant de créer l'infrastructure.

---

## 29. P2.4 — Ingestion dans S3 Vectors et équivalence avec Chroma

**Code :** [`src/rag_app/store.py`](src/rag_app/store.py) (`S3VectorsArticleStore`), [`src/rag_app/ingest.py`](src/rag_app/ingest.py) · **Vérification :** [`compare_stores.py`](compare_stores.py) · **ADR :** [0042](docs/adr/0042-acces-s3-vectors-identifiants-deterministes-et-sur-echantillonnage.md)

```bash
export RAG_MODEL_PROVIDER=bedrock RAG_AWS_PROFILE=rag-dev RAG_EMBEDDING_MODEL=eu.cohere.embed-v4:0 \
       RAG_VECTOR_STORE=s3vectors RAG_S3_VECTOR_BUCKET=rag-dev-vectors
uv run python -m rag_app.ingest          # 146 chunks en ~10 s
uv run python compare_stores.py          # S3 Vectors contre Chroma
uv run python evaluate.py app            # agent en configuration de production
```

### Une ingestion idempotente

**Idempotent** : relancer l'opération donne le même résultat, sans effet de bord. Ici, grâce à des **identifiants déterministes** (`constitution-de-1958--article-49--alineas-1-4`) : `put_vectors` **remplace** un vecteur existant ; les vecteurs absents du corpus courant sont supprimés. Deux passages → toujours **146 vecteurs**.

**Garde-fou :** avant d'écrire, on compare la dimension produite par le modèle (1536) à celle de l'index Terraform. Un mauvais modèle échoue immédiatement, avant d'écrire des vecteurs inutilisables.

### Filtrer par métadonnée dans S3 Vectors

S3 Vectors ne sait chercher que **par vecteur** : `get_article` cherche « ARTICLE 49 » **en filtrant** au format natif :

```python
{"$and": [{"article": {"$eq": "49"}}, {"texte": {"$eq": "Constitution de 1958"}}]}
```

Résultat identique à Chroma pour 49, 49-3, premier, 34-1, 7 (deux chunks dans l'ordre), 120 (vide).

### Une recherche approximative qui renvoie parfois moins de résultats

Première comparaison : même #1 pour 30/30 questions, mais S3 Vectors renvoyait **parfois 2 ou 3 résultats au lieu de 4**, et pas toujours le même nombre pour la même question. L'API brute le confirme : c'est le comportement d'une recherche **approximative** (ANN), pas un défaut de LangChain.

| `topK` demandé | Requêtes avec 4 résultats (90 requêtes) | Minimum |
|---|---|---|
| 4 | 82 % | 2 |
| **8** | **100 %** | 4 |

**Correction : sur-échantillonnage ×2** (demander 2k, garder les k premiers). Après correction : même #1 **30/30**, mêmes 4 résultats **29/30** (l'écart restant : deux résultats aux scores très proches inversés).

### Ce qu'on observe : l'agent en configuration de production

```
Haiku 4.5 + Cohere Embed v4 + S3 Vectors
  Recherche  — bonne page transmise : 11/11 (100%)   MRR : 1.00
  Génération — mots-clés présents : 13/13 (100%)
  Citations  — pages correctes : 10/10
  (23 s pour 13 questions)
```

> **Leçons :**
> 1. **Rendre l'ingestion idempotente** (identifiants déterministes) : on peut la relancer sans risque, y compris depuis la CI.
> 2. **Vérifier un service géré par rapport à une référence connue** (ici Chroma, même modèle) avant de le mettre en production.
> 3. **Une recherche approximative peut renvoyer moins que demandé** : mesurer, puis sur-échantillonner.

---

## Bilan de P2

| Brique | Résultat |
|---|---|
| P2.1 | Outillage : pre-commit (gitleaks, terraform fmt/validate/tflint/docs/checkov, pytest), MCP Terraform HashiCorp |
| P2.2 | Bucket d'état `rag-tfstate-…`, état migré, verrouillage natif, protections vérifiées |
| P2.3 | Module `vector-store`, couche `dev/data`, contrat SSM `/rag/dev/vector-store/*` |
| P2.4 | `S3VectorsArticleStore`, ingestion idempotente, équivalence avec Chroma, agent à 100 % de recherche |

**Critère de fin atteint :** `terraform plan` sans changement après `apply` ; recherche S3 Vectors équivalente à la recherche locale.

---

## 30. P3.1 — Le quota d'exécutions simultanées de Lambda

**ADR :** [0043](docs/adr/0043-quota-lambda-retour-a-la-valeur-par-defaut-et-reservation-differee.md) (précise [0026](docs/adr/0026-defense-en-profondeur-contre-les-abus-et-l-emballement-des-c.md))

### Le concept : concurrence et réservation

Une **exécution simultanée** (*concurrency*) = un environnement Lambda occupé à traiter **une** requête. Dix visiteurs en même temps → dix environnements. Deux réglages :

| Réglage | Portée | Rôle |
|---|---|---|
| Quota « Concurrent executions » | **compte + région** | plafond total de toutes les fonctions |
| *Reserved concurrency* | **une fonction** | lui garantit N exécutions **et** l'empêche d'en dépasser N |

C'est le second effet qui nous intéresse : réserver **1** exécution en dev, c'est garantir qu'il n'y aura **jamais** plus d'un appel Bedrock en cours pour cette fonction (couche 3 de la défense contre l'emballement des coûts). Règle d'AWS : il faut toujours laisser **10 exécutions non réservées** pour les autres fonctions du compte.

### Ce qu'on observe

```bash
aws service-quotas get-service-quota --service-code lambda --quota-code L-B99A9384 --region eu-west-3
#   Concurrent executions : 10   (ajustable)
aws service-quotas get-aws-default-service-quota --service-code lambda --quota-code L-B99A9384 --region eu-west-3
#   1000
```

**Valeur par défaut ≠ valeur appliquée.** AWS affiche 1000 comme valeur standard, mais **bride les comptes récents** (ici à 10) pour limiter la fraude (identifiants volés utilisés pour miner de la cryptomonnaie). Avec 10 au total et 10 à laisser libres, **réserver est impossible**.

Première tentative, une demande d'augmentation à 100 :

```
An error occurred (IllegalArgumentException) when calling the RequestServiceQuotaIncrease operation:
You must provide a quota value greater than the default quota value of 1000.0
```

Le formulaire *Service Quotas* sert à **dépasser** la valeur par défaut, pas à y **revenir**. Le bon canal : un **ticket au support** (*Support Center → Create case → Service limit increase*, gratuit même avec le support Basic), en demandant **1000** (le retour au standard, le plus simple à accorder) avec un cas d'usage clair.

### La décision : ne pas bloquer

On ne reste pas bloqué en attendant le support :
- le module Terraform aura une variable `reserved_concurrency` **facultative** (`null` = pas de réservation) ; on la renseignera quand le ticket sera accordé ;
- en attendant, la limite de 10 du compte **est déjà un plafond** (grossier), et les autres couches (limites du code, WAF, budgets, coupe-circuit) restent prévues.

> **Pièges :**
> 1. Dimensionner sur la valeur **par défaut** affichée dans la documentation : toujours lire la valeur **appliquée** au compte (`get-service-quota`).
> 2. Croire qu'un quota élevé coûte de l'argent : seul l'usage est facturé. C'est la **réservation par fonction** qui borne la dépense.
> 3. Le quota est **par région** : une demande faite en `us-east-1` ne change rien à `eu-west-3`.

> **Exercice :** une fois le ticket accordé, relance `get-service-quota` et `aws lambda get-account-settings` : compare `ConcurrentExecutions` et `UnreservedConcurrentExecutions` avant et après la réservation de P3.4.

---

## 31. P3.2 — Le registre d'images ECR (couche `shared`)

**Code :** [`infra/modules/container-registry/`](infra/modules/container-registry/), [`infra/shared/`](infra/shared/) · **ADR :** [0044](docs/adr/0044-registre-d-images-ecr-partage-etiquettes-immuables.md)

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/shared init
terraform -chdir=infra/shared plan -out=shared.tfplan   # relu avant d'appliquer
terraform -chdir=infra/shared apply shared.tfplan       # applique EXACTEMENT le plan relu
```

### Le concept : image, étiquette, empreinte

| Terme | Ce que c'est |
|---|---|
| **Image** | Le système de fichiers complet de l'application (Python, dépendances, code), en couches |
| **Registre / dépôt** | Le stockage des images (ECR) ; un dépôt = une application |
| **Étiquette** (*tag*) | Un nom lisible : `a1b2c3d` (SHA du commit) |
| **Empreinte** (*digest*) | `sha256:…` calculée sur le contenu : change dès qu'un octet change |

**Construire une fois, promouvoir ensuite.** L'image testée en dev est **la même** (même empreinte) que celle déployée en prod. La reconstruire pour la prod pourrait embarquer d'autres versions de dépendances. D'où **un seul dépôt partagé**, dans une couche `shared` qui n'appartient à aucun environnement.

**Étiquettes immuables.** Avec `IMMUTABLE`, pousser deux fois `a1b2c3d` échoue : une étiquette désigne une image **pour toujours**. Avec `latest`, dev et prod pourraient pointer vers deux images différentes sans que rien ne le montre.

### Les autres protections

- **Analyse de vulnérabilités** à chaque envoi (CVE des paquets du système et de Python), gratuite en mode basique.
- **Chiffrement KMS** avec la clé gérée par AWS `aws/ecr` (vérifié : la clé du dépôt est bien celle de l'alias, gérée par `AWS`) : pas de frais mensuels, chaque déchiffrement tracé dans CloudTrail.
- **Cycle de vie** : images sans étiquette supprimées après 1 jour, 10 images conservées au plus.
- **Politique du dépôt** : seul `lambda.amazonaws.com` peut télécharger, et seulement pour `function:rag-*` de ce compte.

### Le « confused deputy »

Un **service AWS** (le « député ») agit pour le compte de quelqu'un. Si la politique dit seulement « le service Lambda peut lire », **n'importe quelle** fonction Lambda, y compris celle d'un autre compte, pourrait demander au service de lire nos images. La condition `aws:SourceArn` précise **pour qui** le service agit :

```json
"Principal": {"Service": "lambda.amazonaws.com"},
"Condition": {"StringLike": {"aws:SourceArn": "arn:aws:lambda:eu-west-3:069295248429:function:rag-*"}}
```

Le numéro de compte n'est écrit nulle part dans le code : il est lu par `data "aws_caller_identity"` (compte paramétré, ADR-0028).

### Ce qu'on observe

- Plan : **6 ressources** (dépôt, cycle de vie, politique, 3 paramètres SSM) ; checkov **24/24**, tflint sans remarque.
- Après `apply` : dépôt `069295248429.dkr.ecr.eu-west-3.amazonaws.com/rag-api`, `IMMUTABLE`, analyse active, KMS ; plan suivant : **« No changes »**.
- Contrat publié : `/rag/shared/container-registry/{repository-name,repository-url,repository-arn}`.

> **Pièges :**
> 1. Le chiffrement d'un dépôt ECR **n'est pas modifiable** : le choisir avant la création.
> 2. Ne pas déclarer la politique du dépôt : Lambda l'**ajoute lui-même** au premier déploiement, et Terraform voit une **dérive**.
> 3. Une règle de cycle de vie `tagStatus = "any"` doit avoir la **priorité la plus basse** (numéro le plus grand).
> 4. Le cycle de vie peut supprimer une image **encore utilisée** si elle est plus ancienne que les 10 dernières : déployer régulièrement, ou protéger les étiquettes de prod.

> **Exercice :** dans la console ECR, ouvre le dépôt `rag-api` → *Permissions* et *Lifecycle policy* : retrouve les deux règles et la condition. Puis lance `aws ecr describe-repositories --repository-names rag-api` et repère `imageTagMutability`.

---

## 32. P3.3 — L'image de conteneur de la Lambda

**Fichiers :** [`Dockerfile`](Dockerfile), [`.dockerignore`](.dockerignore), [`pyproject.toml`](pyproject.toml), [`scripts/push-image.sh`](scripts/push-image.sh) · **ADR :** [0045](docs/adr/0045-image-lambda-arm64-dependances-de-production-separees.md)

```bash
docker buildx build --platform linux/arm64 --provenance=false --load -t rag-api:local .   # ~20 s
AWS_PROFILE=rag-dev scripts/push-image.sh                                                 # envoi dans ECR
```

### Étape 1 : séparer les dépendances de production

Avant, `pyproject.toml` mettait **tout** en dépendances : la Lambda aurait embarqué Chroma, Ollama, PyMuPDF et LangFuse, qu'elle n'utilise jamais. Les **groupes de dépendances** d'uv séparent les usages :

| Ensemble | Contenu | Où il est installé |
|---|---|---|
| `dependencies` | `langchain-aws`, `langchain-core`, `langgraph`, `pydantic-settings` | partout, **dont l'image** |
| groupe `local` | Chroma, Ollama, PyMuPDF (exécution locale, ingestion) | en local |
| groupe `lab` | LangFuse, BM25, pypdf… (scripts du laboratoire) | en local |
| groupe `dev` | pytest | en local |

`[tool.uv] default-groups = ["dev", "local", "lab"]` : en local, `uv run` installe tout, rien ne change pour le laboratoire. Pour l'image : `uv export --no-default-groups` → **49 paquets au lieu de 128**.

### Étape 2 : le Dockerfile, ligne à ligne

| Choix | Pourquoi |
|---|---|
| `FROM public.ecr.aws/lambda/python:3.13@sha256:…` | Image **officielle** Lambda (contient l'émulateur pour tester en local), **figée par empreinte** : l'étiquette `3.13` bouge à chaque correctif, l'empreinte jamais |
| **Deux étapes** (`builder`, puis image finale) | L'étape 1 a besoin d'uv ; l'image finale ne garde que le résultat (sans uv ni fichiers de construction) |
| `uv export --frozen` puis `uv pip install --target /var/task` | Versions **exactes** de `uv.lock` (`--frozen` : échoue si le verrou n'est pas à jour) installées là où Lambda cherche le code |
| `--mount=type=cache` | Le cache d'uv est réutilisé d'une construction à l'autre, **sans** entrer dans l'image |
| `COPY src/rag_app` | Seul le paquet de production ; ni le laboratoire, ni les tests |
| `python -m compileall` | `/var/task` est en **lecture seule** dans Lambda : Python ne pourrait pas y écrire ses `.pyc` à chaque démarrage |
| `CMD ["rag_app.handler.handler"]` | Le point d'entrée : module `rag_app.handler`, fonction `handler` |

**ARM64 (Graviton) :** environ 20 % moins cher à durée égale et plus sobre ; sur un Mac Apple Silicon, la construction est **native** (pas d'émulation).

**`.dockerignore` en liste d'autorisation** (`*` puis `!pyproject.toml`, `!uv.lock`, `!src/rag_app/`) : on exclut tout par défaut. Un nouveau fichier sensible (un `.env`, une base locale) ne peut pas entrer dans l'image par oubli.

### Ce qu'on observe : l'image

- **256 Mo** compressés ; 174 Mo de dépendances (numpy 68 Mo avec ses bibliothèques, botocore 31 Mo) ;
- aucun paquet interdit (Chroma, Ollama, PyMuPDF, LangFuse, pytest), aucun `.env`, PDF ni base Chroma ;
- Python 3.13.16, architecture `aarch64`.

### Ce qu'on observe : l'image dans l'émulateur Lambda

L'image de base contient le **Runtime Interface Emulator** : `docker run -p 9000:8080 …` expose la même interface que le service Lambda. Les identifiants SSO temporaires sont passés en variables d'environnement (`aws configure export-credentials`), jamais écrits.

| Test | Résultat |
|---|---|
| `GET /api/health` | 200 en 0,3 s |
| « Que dit le 49.3 ? » (premier appel) | 200 en 2,7 s, `get_article(49)`, alinéas 1-4 |
| « Qui déclare la guerre ? » | 200 en 2,6 s, article 35 |
| « Recette de la tarte tatin ? » | 200, phrase de refus |
| 600 caractères | 400, « La question dépasse 500 caractères. » |

Les journaux JSON (`latency_ms`, `question_chars`, `tool_calls`, tokens) sortent comme prévu. Le temps d'un vrai **démarrage à froid** (téléchargement de l'image, initialisation) ne se mesure que sur le service : ce sera P3.5.

**Défaut repéré :** pour la question hors sujet, l'agent ajoute du texte **après** la phrase de refus et l'API renvoie **4 sources sans rapport**. Sur une page web, ces sources seraient trompeuses : à corriger.

### Étape 3 : l'envoi dans ECR

`scripts/push-image.sh` :
1. **refuse** de construire si `Dockerfile`, `pyproject.toml`, `uv.lock` ou `src/rag_app` ont des modifications non commitées : l'étiquette est le **SHA du commit**, elle doit correspondre au code réel ;
2. lit l'adresse du dépôt dans le **contrat SSM** `/rag/shared/container-registry/repository-url` ;
3. s'authentifie auprès d'ECR (jeton de 12 h transmis par l'entrée standard) ;
4. construit et envoie une image **simple** (`--provenance=false --sbom=false`) : par défaut, buildx ajoute des attestations qui transforment l'image en *liste de manifestes*, un format que Lambda refuse.

C'est pourquoi cette étape a **deux commits** : le code d'abord (son SHA devient l'étiquette), puis le résultat de l'envoi.

### Ce qu'on observe : l'image dans ECR

```
rag-api:ce74cf2fd7b9   sha256:a9e3b026…   application/vnd.oci.image.manifest.v1+json   256 Mo
```

- **Même empreinte** que la construction locale : la construction est **reproductible** (mêmes entrées → mêmes octets).
- Manifeste **simple** (OCI), accepté par Lambda.

**Analyse de vulnérabilités :**

| Source | Outil | Résultat |
|---|---|---|
| Paquets du **système** (base AWS, Amazon Linux 2023) | analyse basique ECR, à l'envoi | 0 critique, **12 élevées** (rpm, openssl, pcre2, curl), 20 moyennes, 5 faibles |
| Paquets **Python** (les 49 de production) | `pip-audit` sur `uv export` | **aucune vulnérabilité connue** |

L'analyse **basique** d'ECR ne couvre que les paquets du système : il faut un second outil pour les bibliothèques Python (ou l'analyse avancée Amazon Inspector, payante). Les 12 vulnérabilités élevées sont dans la **base AWS**, qu'on ne corrige pas soi-même : on suit les nouvelles empreintes publiées par AWS et on met à jour la ligne `FROM` (automatisable en P6).

```bash
aws ecr describe-image-scan-findings --repository-name rag-api --image-id imageTag=ce74cf2fd7b9
uv export --frozen --no-default-groups --no-emit-project -o req.txt && uvx pip-audit --disable-pip -r req.txt
```

> **Pièges :**
> 1. Une dépendance « de laboratoire » déclarée en production alourdit l'image et sa surface d'attaque, sans erreur visible.
> 2. Figer une image par **étiquette** (`3.13`) n'est pas figer : seule l'**empreinte** garantit la même base.
> 3. Lambda refuse les listes de manifestes : `--provenance=false`.
> 4. `docker-credential-desktop` introuvable : le dossier `Docker.app/Contents/Resources/bin` n'était pas dans le `PATH` du terminal.
> 5. L'image de base contient déjà un boto3 : le nôtre (figé par `uv.lock`) passe **devant**, car `/var/task` est en tête du chemin de recherche de Python dans Lambda.

> **Exercice :** ajoute temporairement `!data/` au `.dockerignore` et `COPY data /data` au Dockerfile, reconstruis : la taille augmente. Annule. Puis lance `uv export --no-default-groups --no-emit-project | grep -c ==` et compare avec `uv export --no-emit-project | grep -c ==`.

---

### Et LangFuse ?

LangFuse a quitté les dépendances de **production**, pas le projet : il est dans le groupe `lab`, et les scripts du laboratoire (`experiment.py`, `judge.py`…) l'utilisent toujours en local. Le paquet `rag_app` ne l'importe **pas encore** : l'embarquer dans l'image n'apporterait que du poids et des vulnérabilités potentielles. Rien ne le remplace pour l'instant ; les journaux JSON dans CloudWatch couvrent le minimum (latence, outils, tokens, refus). Il reviendra en production en **P5** (ADR-0031), dans le même commit que le code qui l'utilise (`CallbackHandler` dans le gestionnaire, clés en SSM SecureString). Règle : **une dépendance entre en production avec le code qui l'importe**.

---

## 33. P3.3 bis — Un refus n'a pas de sources

**Code :** [`src/rag_app/agent.py`](src/rag_app/agent.py) (`is_refusal`, `ask`) · **Tests :** [`tests/test_agent.py`](tests/test_agent.py), [`tests/test_handler.py`](tests/test_handler.py) · **ADR :** [0046](docs/adr/0046-refus-pur-sans-sources-regle-deterministe.md)

### Le défaut

Dans l'émulateur (§32), « Quelle est la recette de la tarte tatin ? » renvoyait la phrase de refus, **suivie d'un commentaire**, et **4 sources sans rapport** (articles 67, 72-3…). Sur la page publique, le visiteur croirait que ces articles parlent de cuisine.

### Première correction… et la régression

Règle simple : « une réponse qui commence par le refus devient la phrase seule, sans sources ». Tests unitaires verts, tarte tatin corrigée. Mais `evaluate.py app` :

```
Recherche  — bonne page transmise : 10/11 (91%)     ← 11/11 avant
Génération — mots-clés présents : 12/13 (92%)       ← 13/13 avant
[piège] Pourquoi le mandat du Président de la République est-il de sept ans ?
  réponse : Je ne sais pas : cette information n'est pas dans la Constitution.
```

La réponse brute du modèle sur cette question piège :

```
Je ne sais pas : cette information n'est pas dans la Constitution.

La Constitution indique que le Président de la République est élu pour **cinq ans** (article 6), non sept ans.
```

Le refus porte sur le **pourquoi** (absent du texte), mais la suite **corrige la prémisse fausse** en citant l'article 6. Ma règle supprimait cette correction utile.

### La bonne règle

Un **refus pur** = commence par la phrase de refus **et** la suite ne cite **aucune page ni aucun article** (`CITATION`) :

| Réponse | Refus pur ? |
|---|---|
| refus seul | oui → phrase seule, sans sources |
| refus + « je ne traite que la Constitution » | oui → phrase seule, sans sources |
| refus + « cinq ans (article 6), non sept » | **non** → gardée, avec ses sources |

Après correction : évaluation **100 % / 13/13 / 10/10**, tarte tatin → refus seul, `"sources": []`, journal `"refused": true`. La règle est dans `ask()` : l'API et l'évaluation voient **la même** réponse.

> **Leçons :**
> 1. Des tests unitaires verts ne suffisent pas : c'est le **jeu d'évaluation** (avec ses questions pièges) qui a révélé la régression. On le relance après chaque modification du comportement.
> 2. Avant d'écrire une règle sur la sortie d'un modèle, **regarder des sorties réelles**, y compris celles qui « marchent ».
> 3. Une règle déterministe en sortie (code) complète le prompt : le prompt **demande**, le code **garantit**.

> **Exercice :** pose « Pourquoi le Sénat est-il élu au suffrage direct ? » (prémisse fausse : il est élu au suffrage indirect, article 24). Le modèle corrige-t-il en citant l'article ? Le champ `refused` du journal est-il `false` ?

---

## 34. P3.4 — La Lambda, son rôle IAM et sa Function URL

**Code :** [`infra/modules/rag-api/`](infra/modules/rag-api/), [`infra/envs/dev/app/`](infra/envs/dev/app/) · **ADR :** [0047](docs/adr/0047-module-rag-api-iam-au-plus-juste-function-url-iam-image-par-empreinte.md) · **Schéma :** [rôle IAM](docs/architecture/07-production-aws.md#rôle-iam-de-la-lambda-p34-adr-0047)

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/app init
terraform -chdir=infra/envs/dev/app plan -out=app.tfplan
terraform -chdir=infra/envs/dev/app apply app.tfplan
```

### Le concept : rôle d'exécution et moindre privilège

Une Lambda n'a **aucun droit** par elle-même : elle **endosse un rôle IAM** à chaque exécution. Deux documents :

| Document | Question | Ici |
|---|---|---|
| **Politique de confiance** | **Qui** peut endosser le rôle ? | `lambda.amazonaws.com`, pour **ce compte** (`aws:SourceAccount`) |
| **Politique de permissions** | **Que** peut faire celui qui l'endosse ? | 4 déclarations, chacune sur des ressources nommées |

**Moindre privilège** : on n'accorde que ce que le code appelle réellement. Les politiques gérées « pratiques » (`AmazonBedrockFullAccess`) donnent accès à **tous** les modèles et **toutes** les ressources : si la fonction était compromise (injection de prompt, dépendance piégée), l'attaquant hériterait de tout.

### Le piège des profils d'inférence

Un appel à `eu.anthropic.claude-haiku-4-5…` passe par un **profil d'inférence**, qui **route** vers le modèle dans l'une des 6 régions européennes (Paris, Irlande, Francfort, Stockholm, Milan, Espagne). IAM vérifie **les deux** : le droit sur le profil **et** le droit sur le modèle dans la région choisie. D'où deux déclarations :

```hcl
resources = ["arn:aws:bedrock:eu-west-3:<compte>:inference-profile/eu.anthropic.claude-haiku-4-5-…"]

resources = ["arn:aws:bedrock:eu-*::foundation-model/anthropic.claude-haiku-4-5-…"]
condition { variable = "bedrock:InferenceProfileArn"  values = [<nos profils>] }
```

- `eu-*` : **la résidence européenne est imposée par IAM**. Si un profil routait un jour hors d'Europe, l'appel serait refusé.
- la condition : le modèle n'est appelable **qu'à travers nos profils**, jamais directement.

### S3 Vectors : deux droits pour une recherche

`QueryVectors` suffit pour une recherche brute ; dès qu'on **filtre** ou qu'on demande les **métadonnées** (le texte du chunk est une métadonnée, ADR-0042), S3 Vectors exige aussi `GetVectors`. Les deux, sur **l'index** seul (pas sur le bucket).

### Function URL en authentification IAM

La Function URL est une adresse HTTPS propre à la fonction. En `AWS_IAM`, chaque requête doit être **signée** (SigV4) par une identité autorisée : un `curl` anonyme reçoit **403**. En P4, seul CloudFront (OAC) aura ce droit : tout visiteur passera par le WAF.

### Déployer une image : étiquette → empreinte

```hcl
# terraform.tfvars
image_tag = "fa84b260431c"
```

`data "aws_ecr_image"` résout l'étiquette en **empreinte** au moment du plan : la fonction référence `rag-api@sha256:df73…`. Une étiquette inexistante fait **échouer le plan** ; un changement d'image apparaît en clair. **Déployer = changer cette ligne dans un commit** ; revenir en arrière = revenir au commit précédent.

### Ce qu'on observe

- Plan : **10 ressources** ; checkov 30 réussis, **7 exceptions** justifiées dans le code. Vérification : sans elles, exactement 7 contrôles échouent ; une 8ᵉ exception prévue (`CKV_AWS_115`, réservation) était **inutile** → retirée.
- `apply` en ~30 s (dont 28 s pour la fonction : Lambda prépare et met en cache l'image).
- Fonction `Active`, `arm64`, 1024 Mo ; appel **non signé → 403** ; plans suivants des couches `app` et `shared` : **« No changes »** (la politique du dépôt déclarée en P3.2 a suffi : Lambda n'y a rien ajouté).
- Contrat publié : `/rag/dev/api/{function-name,function-arn,function-url,role-name,log-group}`.

> **Pièges :**
> 1. **Toute valeur SSM lue est marquée sensible** par le fournisseur, même de type `String` : le plan masque alors les variables d'environnement et une sortie qui en dépend fait **échouer** le plan (« Output refers to sensitive values »). Nos contrats sont non secrets par conception : `nonsensitive()`.
> 2. Oublier le droit sur le **modèle de fondation** : l'appel via le profil échoue avec `AccessDeniedException`, alors que le droit sur le profil est bien là.
> 3. Laisser Lambda créer son groupe de journaux : conservation **illimitée** par défaut, et il faut le droit `CreateLogGroup`.
> 4. Une exception checkov sur un contrôle qui **réussit** est trompeuse : vérifier en retirant les exceptions.

> **Exercice :** dans la console IAM, ouvre le rôle `rag-dev-api` → *Permissions* → *Simulate* (IAM Policy Simulator) : simule `bedrock:InvokeModel` sur `arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0`. Résultat attendu : **refusé**.

---

## 35. P3.5 — Premier vrai appel, démarrage à froid, journaux

**Code :** [`call_api.py`](call_api.py), [`evaluate.py`](evaluate.py) (pipeline `lambda`) · **ADR :** [0048](docs/adr/0048-memoire-lambda-1024-mo-conservee-apres-mesure.md) · **Schéma :** [démarrage à froid](docs/architecture/07-production-aws.md#démarrage-à-froid-mesuré-p35-adr-0048)

```bash
export AWS_PROFILE=rag-dev
uv run python call_api.py --show-signature "Que dit le 49.3 ?"
uv run python evaluate.py lambda
```

### Le concept : une requête signée (SigV4)

La Function URL refuse les appels anonymes (403, §34). Signer, c'est prouver **qui** appelle et que la requête **n'a pas été modifiée** :

1. on forme une **requête canonique** : méthode, chemin, en-têtes, **empreinte SHA-256 du corps** ;
2. on dérive une clé de signature à partir du secret, de la **date**, de la **région** et du **service** (`lambda`) ;
3. on signe et on ajoute les en-têtes `X-Amz-Date`, `X-Amz-Security-Token` (identifiants SSO temporaires) et `Authorization: AWS4-HMAC-SHA256 Credential=…/20261019/eu-west-3/lambda/aws4_request, Signature=…`.

Le secret ne voyage **jamais** : le service recalcule la signature et compare. Une signature est valable 15 minutes, pour cette requête précise. `botocore.auth.SigV4Auth` fait tout cela en une ligne ; c'est aussi ce que fera CloudFront (OAC) en P4, d'où l'empreinte du corps exigée pour les POST.

### Ce qu'on observe : le démarrage à froid

Lu dans les lignes `REPORT` (que Logs Insights découpe automatiquement en `@initDuration`, `@duration`, `@maxMemoryUsed`) :

| Démarrage | Init | 1ʳᵉ invocation | Facturé | Vu du client |
|---|---|---|---|---|
| **Tout premier** après déploiement | 7,2 s | 7,1 s | 14,3 s | 15,0 s |
| **À froid** (3 requêtes simultanées → nouveaux environnements) | 0,9 à 1,1 s | 2,3 à 2,5 s | 3,2 à 3,6 s | 3,4 à 3,9 s |
| **À chaud** | — | 1,5 à 2,2 s | 1,5 à 2,2 s | 1,6 à 2,3 s |

**Pourquoi le tout premier est si lent ?** Lambda charge une image **par blocs, à la demande** : au tout premier démarrage, chaque fichier lu (chaque module Python importé) est récupéré depuis le stockage de l'image ; ensuite, ces blocs restent en cache. Un démarrage à froid ordinaire ne coûte qu'**environ 1 s** de plus qu'un appel chaud.

**Mémoire :** 209 Mo utilisés sur 1024. Réduire ? Le calcul coûte ≈ 0,00003 $ par question, Bedrock ≈ 0,0027 $ : le calcul pèse **1 %**. Et la puissance de calcul suit la mémoire (imports plus lents). **On garde 1024 Mo** : on optimise ce qui domine la facture (ADR-0048).

**La facture de l'initialisation :** `Billed Duration` (14,3 s) = init + invocation. La phase d'initialisation est facturée.

### Ce qu'on observe : nos journaux dans Logs Insights

Nos lignes sont du texte suivi de JSON (`[INFO] <date> <id> {"event": "answered", …}`) : Logs Insights n'en découvre pas les champs seul, mais `parse` les extrait :

```
filter @message like /"event": "answered"/
| parse @message /"latency_ms": (?<latency>\d+)/
| parse @message /"refused": (?<refused>true|false)/
| parse @message /"input_tokens": (?<tin>\d+), "output_tokens": (?<tout>\d+)/
| stats count() as questions, avg(latency), max(latency), sum(refused = "true") as refus, sum(tin), sum(tout)
```

```
questions 18 · latence moyenne 2118 ms · max 7129 ms · refus 2 · tokens 36 122 en entrée, 1 554 en sortie
```

Soit (36 122 × 1,10 + 1 554 × 5,50) / 10⁶ ≈ **0,048 $ pour 18 questions ≈ 0,0027 $ par question**, l'estimation de P1.3 confirmée. Le format JSON natif des journaux Lambda (champs découverts automatiquement) sera mis en place en P5.

### Ce qu'on observe : l'évaluation de la Lambda déployée

`evaluate.py lambda` pose les 13 questions **à travers HTTPS, IAM, l'image et la configuration réelles** (les sources de l'API sont reconverties en documents) :

```
RÉSULTATS — Lambda déployée (Function URL, appels signés)  (27 s)
  Recherche  — bonne page transmise : 11/11 (100%)   MRR : 1.00
  Génération — mots-clés présents : 13/13 (100%)
  Citations  — pages correctes : 10/10
```

Exactement les scores du code local : rien ne s'est perdu entre le poste et le service.

> **Pièges :**
> 1. Mesurer le démarrage à froid **une seule fois**, juste après le déploiement : on mesure le cas exceptionnel (7 s d'init), pas le cas courant (~1 s).
> 2. Réduire la mémoire parce qu'elle est peu utilisée, sans regarder **ce qui domine le coût** ni l'effet sur la puissance de calcul.
> 3. Afficher un jeton de session en entier pour « déboguer » : `call_api.py --show-signature` le tronque.

> **Exercice :** dans la console CloudWatch → *Logs Insights*, groupe `/aws/lambda/rag-dev-api`, lance `filter @type = "REPORT" | stats count(), avg(@duration), max(@initDuration), max(@maxMemoryUsed / 1000000)`. Puis pose une question hors sujet avec `call_api.py` et retrouve-la avec `filter @message like /"refused": true/`.

---

## Bilan de P3

| Brique | Résultat |
|---|---|
| P3.1 | Quota Lambda à 10 (valeur par défaut 1000) : ticket au support, réservation différée (ADR-0043) |
| P3.2 | Dépôt ECR partagé `rag-api` : étiquettes immuables, analyse, KMS, cycle de vie, politique limitée (ADR-0044) |
| P3.3 | Image ARM64 de 256 Mo, 49 paquets de production, testée avec l'émulateur, construction reproductible (ADR-0045) |
| P3.3 bis | Refus pur sans sources ; régression détectée par l'évaluation, puis règle corrigée (ADR-0046) |
| P3.4 | Lambda `rag-dev-api`, rôle IAM à 4 droits (résidence UE imposée), Function URL IAM (ADR-0047) |
| P3.5 | Appel signé, démarrage à froid ~1 s, `evaluate.py lambda` : 100 % / 13/13 / 10/10 (ADR-0048) |

**Critère de fin atteint :** une question signée SigV4 renvoie une réponse sourcée ; démarrage à froid mesuré. **Reste ouvert :** la réservation d'exécutions (1 en dev), dès que le support aura rétabli le quota.

---

## 36. P4.1 — La page de démonstration

**Fichiers :** [`web/index.html`](web/index.html), [`web/app.js`](web/app.js), [`web/style.css`](web/style.css), [`serve_web.py`](serve_web.py) · **ADR :** [0049](docs/adr/0049-page-de-demonstration-statique-sans-framework.md)

```bash
RAG_MODEL_PROVIDER=bedrock RAG_AWS_PROFILE=rag-dev RAG_LLM_MODEL=eu.anthropic.claude-haiku-4-5-20251001-v1:0 \
RAG_EMBEDDING_MODEL=eu.cohere.embed-v4:0 RAG_VECTOR_STORE=s3vectors RAG_S3_VECTOR_BUCKET=rag-dev-vectors \
uv run python serve_web.py      # http://127.0.0.1:8000
```

### Le parcours d'une question (cible P4)

```mermaid
sequenceDiagram
    participant N as Navigateur (app.js)
    participant CF as CloudFront + WAF
    participant L as Function URL (IAM)
    N->>N: corps JSON + SHA-256 du corps
    N->>CF: POST /api/ask (x-amz-content-sha256)
    CF->>CF: WAF : limite par IP, règles managées
    CF->>L: requête SIGNÉE par CloudFront (OAC)
    L-->>CF: 200 {answer, sources}
    CF-->>N: réponse
    N->>N: rendu en nœuds texte (jamais d'HTML)
```

### Trois choix, trois raisons

**Pas de framework.** Une page, un formulaire, une zone de réponse : `fetch`, Web Crypto et le DOM suffisent. Zéro dépendance = rien à mettre à jour, aucune vulnérabilité héritée, ~10 Ko.

**Pas de script dans le HTML.** `app.js` est un fichier séparé : en P4.2, CloudFront ajoutera une **CSP** (*Content Security Policy*) `script-src 'self'` qui interdit tout script non servi par le site, y compris un script injecté.

**L'empreinte du corps calculée par le navigateur.** CloudFront signe la requête vers la Function URL (OAC, comme `call_api.py` en §35). Pour un POST, la signature doit couvrir le corps ; CloudFront ne le lit pas : il exige son empreinte dans `x-amz-content-sha256`. C'est donc `app.js` qui la calcule :

```js
const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(body));
```

### Ne jamais faire confiance à la sortie d'un modèle

La réponse est du texte produit par un LLM, qui lit des extraits et une question **venue d'un inconnu**. Une **injection de prompt** pourrait lui faire écrire `<img src=x onerror=alert(1)>`. Avec `innerHTML`, ce code s'exécuterait dans le navigateur du visiteur (**XSS**). La page ne crée que des **nœuds texte** ; seuls le gras, les paragraphes et les listes « - » sont reconstruits, élément par élément.

Vérifié avec un faux DOM sous Node : le gras, les paragraphes et la liste sont rendus ; `<img src=x onerror=alert(1)>` reste du **texte affiché**.

### Tester sans CloudFront : `serve_web.py`

Un serveur local qui **imite CloudFront** : il sert `web/`, transmet `/api/*` au gestionnaire Lambda (dans le même processus), et **refuse un POST dont l'empreinte est absente ou fausse**, comme le fera la Function URL :

```
POST sans empreinte → {"message": "Empreinte x-amz-content-sha256 absente ou fausse"}
POST avec empreinte → {"answer": "**Le Parlement vote la loi.** (page 8) …"}
```

### Les autres détails

- **Erreurs** : message de l'API pour un 400 (question trop longue…) ; message générique pour 403 / 429 (le WAF, P4.3), 500, 503 ; « Connexion impossible » si le réseau échoue.
- **Accessibilité** : étiquette du champ, zones `aria-live` (la réponse est annoncée par les lecteurs d'écran), focus visible, thème sombre automatique.
- **Confidentialité** : la mention dit ce qui est vrai **aujourd'hui** (Bedrock dans l'UE, longueur des questions seulement, 30 jours). Elle devra évoluer avec LangFuse en P5.

> **Pièges :**
> 1. `innerHTML` avec la sortie d'un modèle : XSS par injection de prompt.
> 2. Oublier `x-amz-content-sha256` : tout POST via CloudFront → Function URL serait refusé (le serveur local le simule).
> 3. Un script intégré au HTML (`<script>…</script>`) empêche une CSP stricte.

> **Exercice :** lance `serve_web.py`, ouvre http://127.0.0.1:8000, pose une question, puis ouvre les outils de développement (onglet *Réseau*) : retrouve l'en-tête `x-amz-content-sha256` de la requête et vérifie-le avec `printf '%s' '<corps>' | shasum -a 256`.

---

## 37. P4.2 — CloudFront devant la page et l'API

**Code :** [`infra/modules/frontend/`](infra/modules/frontend/), [`infra/envs/dev/edge/`](infra/envs/dev/edge/) · **ADR :** [0050](docs/adr/0050-facade-cloudfront-deux-origines-privees-oac-en-tetes-de-securite.md)

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/envs/dev/edge init
terraform -chdir=infra/envs/dev/edge plan -out=edge.tfplan && terraform -chdir=infra/envs/dev/edge apply edge.tfplan
```

### Le concept : une façade, deux origines privées

```mermaid
flowchart LR
    V["Visiteur"] -->|HTTPS| CF["CloudFront<br/>d2e6vd0076frv.cloudfront.net<br/>+ en-têtes de sécurité"]
    CF -->|"/* (cache 5 min)<br/>OAC S3, signé"| S3["Bucket privé<br/>rag-dev-web-…"]
    CF -->|"/api/* (sans cache)<br/>OAC Lambda, signé"| FU["Function URL<br/>AWS_IAM"]
    FU --> L["Lambda rag-dev-api"]
    V -.->|"accès direct : 403"| S3
    V -.->|"accès direct : 403"| FU
```

Une **origine** est l'endroit où CloudFront va chercher la réponse. Les deux sont **privées** : elles n'acceptent que des requêtes **signées par CloudFront** (OAC), et seulement pour **cette** distribution (`aws:SourceArn`), le même garde-fou contre le *confused deputy* qu'en §31.

**Même origine pour le navigateur :** la page et l'API sont sous la même adresse ; pas de CORS, et la CSP peut se contenter de `connect-src 'self'`.

### Les détails qui comptent

| Réglage | Pourquoi |
|---|---|
| `/api/*` : `Managed-CachingDisabled` | Chaque question est unique : jamais de réponse servie depuis le cache |
| `/api/*` : `Managed-AllViewerExceptHostHeader` | Transmet les en-têtes du visiteur (dont `x-amz-content-sha256`) **sauf `Host`** : la Function URL n'accepte que son propre nom d'hôte |
| `/api/*` : les 7 méthodes HTTP | CloudFront n'autorise POST que dans le lot complet ; le gestionnaire renvoie 405 pour le reste |
| Deux autorisations Lambda | `InvokeFunctionUrl` **et** `InvokeFunction` (via la Function URL uniquement), exigées pour l'OAC |
| `/*` : cache de 5 min | Une nouvelle version de la page est visible en 5 min au plus, sans invalidation |
| Politiques gérées lues par leur **nom** | `data "aws_cloudfront_cache_policy" { name = "Managed-CachingDisabled" }` plutôt qu'un identifiant opaque |

### Les en-têtes de sécurité

Ajoutés par CloudFront à **toutes** les réponses (politique d'en-têtes de réponse) :

| En-tête | Effet |
|---|---|
| `Content-Security-Policy` | Le navigateur refuse tout script, style ou appel réseau qui ne vient pas du site : **deuxième barrière** contre le XSS (après le rendu en nœuds texte, §36) |
| `Strict-Transport-Security` | Pendant 2 ans, le navigateur n'essaiera plus jamais le site en HTTP |
| `X-Frame-Options: DENY` | Le site ne peut pas être affiché dans un cadre (*clickjacking*) |
| `X-Content-Type-Options: nosniff` | Le navigateur respecte le type annoncé (pas de « devinette ») |
| `Referrer-Policy` | Les sites visités ensuite ne reçoivent que l'origine, pas le chemin |

### Ce qu'on observe

| Vérification | Résultat |
|---|---|
| Page via CloudFront | **200** + les 5 en-têtes |
| `http://` | **301** → `https://` |
| `POST /api/ask` avec empreinte | **200** (4,4 s) |
| `POST` **sans** empreinte | **403** « The request signature we calculated does not match… » |
| Bucket S3 en direct | **403** |
| Function URL en direct (non signée) | **403** |
| Plans `edge` et `app` après `apply` | « No changes » |

La distribution a mis **2 min 45** à se déployer.

### checkov, encore

Sans exception : 5 contrôles échouent, chacun justifié (journaux CloudFront, bascule d'origine, restriction géographique, TLS minimal et **préchargement HSTS**). Le préchargement inscrit **son propre domaine** dans la liste intégrée aux navigateurs : impossible pour `*.cloudfront.net`, qui appartient à AWS. À l'inverse, **7 exceptions prévues étaient inutiles** (les contrôles du bucket ne échouaient pas) : remplacées par un commentaire « risques acceptés ».

> **Pièges :**
> 1. Transmettre `Host` à une Function URL (`Managed-AllViewer`) : la requête est refusée.
> 2. Une seule des deux autorisations Lambda : CloudFront reçoit 403.
> 3. Oublier `aws:SourceArn` dans la politique du bucket : **n'importe quelle** distribution CloudFront pourrait lire les fichiers.
> 4. Croire que la démo est protégée : sans WAF, elle est publique **sans limite de débit** (P4.3).

> **Exercice :** ouvre https://d2e6vd0076frv.cloudfront.net, pose une question, puis dans les outils de développement : onglet *Réseau* → la requête `ask` → en-têtes de réponse (CSP, HSTS, `x-cache: Miss from cloudfront`) ; onglet *Console* : tape `fetch("https://example.com")` et observe le refus de la CSP.

---

## 38. P4.3 — Le WAF et le forfait CloudFront gratuit

**Code :** [`infra/modules/web-acl/`](infra/modules/web-acl/), [`infra/envs/dev/edge/`](infra/envs/dev/edge/) (`imports.tf`), [`scripts/invalidate-web.sh`](scripts/invalidate-web.sh) · **ADR :** [0051](docs/adr/0051-waf-et-forfait-cloudfront-gratuit.md)

### Le concept : un pare-feu applicatif devant CloudFront

Un **WAF** (*Web Application Firewall*) inspecte chaque requête **au point de présence**, avant qu'elle n'atteigne le cache ou l'origine, et la bloque selon des **règles** :

| Priorité | Règle | Effet |
|---|---|---|
| 0 | `AWSManagedRulesAmazonIpReputationList` | bloque les adresses connues d'AWS pour des activités malveillantes |
| 1 | `rate-limit` : 30 requêtes par IP sur 5 min | borne la dépense Bedrock d'un même visiteur ; arrête les inondations |
| 2 | `AWSManagedRulesCommonRuleSet` | règles OWASP courantes (XSS, injections, tailles excessives) |
| 3 | `AWSManagedRulesKnownBadInputsRuleSet` | charges malveillantes connues (Log4Shell…) |

**Pourquoi us-east-1 ?** CloudFront est un service **mondial**, administré depuis us-east-1 : un WAF de portée `CLOUDFRONT` doit y être créé (d'où un second fournisseur `aws.us_east_1`). Les requêtes sont pourtant inspectées **au plus près du visiteur** ; seules la configuration, les métriques et les échantillons de requêtes (IP, URL, en-têtes, conservés 3 h) sont en us-east-1.

### Le forfait gratuit : 0 $ pour CDN + WAF, sous conditions

En paiement à l'usage, ce WAF coûterait ≈ 10 $/mois. Le **forfait CloudFront Free** inclut CDN + WAF à 0 $, **sans dépassement facturé** (1 M de requêtes, 100 Go par mois ; les requêtes bloquées ne comptent pas). Mais il impose des contraintes, découvertes une à une :

| Étape | Erreur | Cause | Correction |
|---|---|---|---|
| 1 | « not eligible » (distribution **et** WAF) | politiques de cache et d'en-têtes **personnalisées** (forfait Free : politiques gérées seulement) | `Managed-CachingOptimized`, `Managed-SecurityHeadersPolicy`, **CSP dans la page** (`<meta>`) |
| 2 | Terraform : `CachePolicyInUse` (409) | Terraform supprimait les anciennes politiques **avant** que la distribution ne cesse de les utiliser | deux temps : `apply -target` sur la distribution, puis le reste |
| 3 | « not eligible » (distribution et WAF) | console : « configuration not available in this tier: **byte match** » (la limite restreinte à `/api/`) | une seule limite, tous chemins |
| 4 | « not eligible » (distribution seule) ; la console, elle, accepte | ? | souscription dans la console, puis **import** |
| 5 | le plan d'import veut remettre `PriceClass_100` | la console avait **silencieusement** passé la distribution en `PriceClass_All` : c'était la cause de l'étape 4 | `price_class = "PriceClass_All"` dans le code |

Résultat : forfait **`ACTIVE`**, WAF de **927 WCU**, plans « No changes » sur `edge`, `app` et `shared`.

### Importer une ressource dans Terraform

Une ressource créée **hors de Terraform** (ici, l'abonnement souscrit dans la console) peut être **importée** : Terraform l'inscrit dans son état et la gère ensuite comme les autres. Depuis Terraform 1.5, l'import est **déclaratif** et apparaît dans le plan :

```hcl
import {
  to = aws_pricingplanmanager_subscription.cloudfront[0]
  id = "arn:aws:pricingplanmanager::069295248429:subscription:sub_…"
}
```

Le plan d'import est un **révélateur** : il montre tout écart entre le code et la réalité. C'est lui qui a dévoilé la modification silencieuse de la classe de prix.

### Ce que le forfait change ailleurs

| Avant (P4.2) | Avec le forfait (P4.3) |
|---|---|
| CSP en en-tête HTTP | CSP en `<meta http-equiv>` dans `index.html` (`frame-ancestors` inopérant ; `X-Frame-Options: SAMEORIGIN` le remplace) |
| HSTS 2 ans, `X-Frame-Options: DENY` | HSTS 1 an, `SAMEORIGIN` (politique gérée) |
| Page en cache 5 min | 24 h, **invalidation** à chaque déploiement : `scripts/invalidate-web.sh` |
| Limite sur `/api/` seulement (20) | Limite sur tous les chemins (30) : une visite = 3 requêtes |
| `PriceClass_100` | `PriceClass_All` (sans surcoût sous forfait) |

> **Leçons :**
> 1. Un **forfait** est un contrat de configuration : lire la liste des fonctionnalités incluses **avant** de concevoir.
> 2. Une erreur d'API sans détail (« not eligible ») : chercher l'outil qui donne la **raison** (ici la console), plutôt que tâtonner en production.
> 3. Une console peut modifier des ressources **sans le dire** : après une action manuelle, un `terraform plan` révèle l'écart.
> 4. L'ordre des opérations compte : on ne supprime pas une ressource encore utilisée.

> **Pièges :**
> 1. Les **accents** sont refusés dans la description d'un web ACL (motif ASCII) : première tentative d'`apply` échouée.
> 2. `"$VARIABLE…"` en Bash : le premier octet de « … » est lu comme faisant partie du nom → `${VARIABLE}…`.

> **Exercice :** console WAF (région *Global (CloudFront)*) → `rag-dev-web` → onglet *Traffic overview* et *Sampled requests* : retrouve tes propres requêtes. Puis console CloudFront → la distribution → *Pricing plan* : consulte la consommation du mois.

---

## 39. P4.4 — Vérifications de fin de P4

| Critère | Test | Résultat |
|---|---|---|
| La démo fonctionne via CloudFront | question posée dans le navigateur (https://d2e6vd0076frv.cloudfront.net) | ✅ réponse et sources, aucune erreur CSP |
| Accès direct refusé | `curl` sur le bucket S3 et sur la Function URL | ✅ **403** et **403** |
| La limite par IP bloque | requêtes répétées sur `/api/health` (aucun appel Bedrock) | ✅ `BLOCK` par la règle `rate-limit` |

### Ce qu'on observe : le blocage par le WAF

- Échantillons du WAF : ~45 requêtes `ALLOW` (`/api/health` ×38, `/`, `/app.js`, `/style.css`, `/api/ask`), puis **`BLOCK` par `rate-limit`** sur `/api/health` **et** `/` : la règle porte sur tous les chemins (§38).
- Le visiteur bloqué reçoit la page **403 « Request blocked »** de CloudFront (le forfait gratuit n'autorise pas de réponse personnalisée) ; la page de démo affiche alors « patientez quelques minutes » (§36).
- Le seuil réel (~40) dépasse un peu 30 : le WAF **agrège ses compteurs avec un décalage** (de l'ordre de la dizaine de secondes). C'est un plafond **approximatif**, pas un compteur exact.
- **Déblocage automatique** en ~4,5 min : dès que le débit de l'IP repasse sous le seuil sur la fenêtre glissante de 5 minutes.
- Les métriques CloudWatch du WAF (`AWS/WAFV2`, us-east-1) et la liste des adresses bloquées (`get-rate-based-statement-managed-keys`) arrivent **avec retard** : les **échantillons de requêtes** sont l'outil le plus immédiat pour vérifier un blocage.

```bash
aws wafv2 get-sampled-requests --region us-east-1 --scope CLOUDFRONT \
  --web-acl-arn <arn> --rule-metric-name rag-dev-web-rate-limit \
  --time-window StartTime=<t-1800>,EndTime=<t> --max-items 100
```

> **Piège :** tester la limite par IP depuis son poste bloque **aussi son navigateur** (même adresse IP) : prévenir, ou tester en dernier.

---

## Bilan de P4

| Brique | Résultat |
|---|---|
| P4.1 | Page statique sans dépendance, rendu sans HTML (XSS impossible), empreinte SHA-256 du corps, serveur local imitant CloudFront (ADR-0049) |
| P4.2 | CloudFront devant deux origines privées (OAC S3 et Lambda), accès directs refusés (ADR-0050) |
| P4.3 | WAF à 4 règles et forfait CloudFront **gratuit** (CDN + WAF à 0 $), après cinq obstacles résolus ; import Terraform (ADR-0051) |
| P4.4 | Critères de fin vérifiés, y compris le blocage par IP |

**La défense en profondeur (ADR-0026), état réel :**

| Couche | État |
|---|---|
| 1. CloudFront + WAF (réputation IP, limite par IP, OWASP) | ✅ |
| 2. Origines verrouillées (OAC, `aws:SourceArn`) | ✅ |
| 3. Plafond d'exécutions Lambda | ⏳ limite du compte (10) ; réservation en attente du quota (ADR-0043) |
| 4. Limites dans le code (500 caractères, 10 étapes, 800 tokens, refus sans sources) | ✅ |
| 5. Budgets et alarmes | P5 |
| 6. Coupe-circuit budgétaire (Budgets Action → refus Bedrock) | P5 |
| + Forfait CloudFront sans dépassement facturé | ✅ |

**Critère de fin atteint :** la démo fonctionne via l'URL CloudFront ; un appel direct à la Function URL est refusé ; un dépassement de la limite par IP est bloqué.

---

## 40. P5.1 — Journaux JSON natifs (et une fuite de confidentialité corrigée)

**Code :** [`src/rag_app/handler.py`](src/rag_app/handler.py) (`log`, `JsonFormatter`), [`infra/modules/rag-api/main.tf`](infra/modules/rag-api/main.tf) (`logging_config`) · **Tests :** [`tests/test_handler.py`](tests/test_handler.py) · **ADR :** [0052](docs/adr/0052-journaux-json-natifs-sans-contenu-des-questions.md)

### Le concept : des journaux structurés

En §35, nos lignes étaient du texte suivi de JSON : il fallait `parse` pour en extraire les champs. En format **JSON**, Lambda écrit **un objet JSON par ligne**, et le paramètre `extra` du module `logging` y ajoute nos champs **au premier niveau** :

```python
logger.info("answered", extra={"latency_ms": 2919, "tools": ["search_constitution"], "refused": False})
```

```json
{"timestamp": "…", "level": "INFO", "message": "answered", "logger": "rag_app", "requestId": "…",
 "latency_ms": 2919, "question_chars": 28, "tools": ["search_constitution"], "refused": false, "input_tokens": 2548, …}
```

Logs Insights découvre alors les champs **tout seul** :

```
filter message = "answered" | stats count(), avg(latency_ms), sum(input_tokens), sum(output_tokens)
```

Les événements de la plateforme deviennent eux aussi des objets (`"type": "platform.report"`, `record.metrics.durationMs`, `initDurationMs`, `maxMemoryUsedMB`) : les requêtes `@type = "REPORT"` de §35 ne s'appliquent plus aux nouveaux journaux.

### Le bruit des bibliothèques

Au niveau INFO, `langchain_aws` journalise les métadonnées de **chaque** appel Bedrock. Dans Lambda en JSON, ce bruit serait ingéré (et facturé) dans CloudWatch, et une bibliothèque pourrait un jour journaliser du contenu. Les bibliothèques tierces sont donc limitées au niveau WARNING.

### La fuite de confidentialité

En lisant la sortie locale, un champ a attiré l'attention :

```
"tool_calls": ["search_constitution({'query': 'Qui vote la loi ?'})"]
```

Le premier appel d'outil, **imposé par le graphe**, reçoit la question comme argument : depuis P1.4, **le texte des questions était journalisé**, alors que la page affirme le contraire. Le test de confidentialité ne le voyait pas : sa question (« Que dit le 49.3 ? ») passait par `get_article`, dont l'argument n'est qu'un numéro.

**Correction :** seuls les **noms** des outils sont journalisés (`"tools": ["search_constitution"]`). **Test renforcé :** deux questions contenant un marqueur (« texte confidentiel ») passent l'une par `get_article`, l'autre par `search_constitution` ; le marqueur ne doit apparaître dans aucun journal. Contre-épreuve : avec l'ancienne ligne de code, le nouveau test **échoue**.

Vérifié en production : `filter-log-events` sur les journaux récents → **0** occurrence du texte des questions de test.

### Ce qu'on observe aussi : un refus hors du cadre

« Une recette de tarte tatin ? » → le modèle refuse **avec ses propres mots** (« Je ne suis pas capable de vous aider… ») au lieu de la phrase de refus : la règle de §33 ne le reconnaît pas et 4 sources sans rapport réapparaissent. Le prompt ne prévoit la phrase exacte que si « les outils ne donnent pas la réponse », pas pour une question **hors sujet**. Correction prévue avec P5.4 (prompt + question hors sujet dans le jeu d'évaluation), pour ne reconstruire l'image qu'une fois.

> **Leçons :**
> 1. Un test de confidentialité doit couvrir **chaque chemin** par lequel la donnée peut passer (ici, chaque outil).
> 2. Lire ses journaux **réels** : c'est en regardant la sortie que la fuite est apparue.
> 3. Une promesse faite à l'utilisateur (« le contenu n'est pas conservé ») doit être **testée**, pas seulement écrite.

> **Pièges :**
> 1. `json.dumps` dans le message : en format JSON, Lambda l'encapsulerait dans `message` (double encodage) ; utiliser `extra`.
> 2. Passer au niveau INFO sans limiter les bibliothèques : bruit et coût d'ingestion.
> 3. Une contre-épreuve avec `git stash` retire **aussi** le nouveau test : revenir sur la seule ligne du code.

> **Exercice :** dans Logs Insights, lance `filter type = "platform.report" | stats avg(record.metrics.durationMs), max(record.metrics.initDurationMs), max(record.metrics.maxMemoryUsedMB)`, puis `filter message = "answered" and refused = 1 | count()`.

---

## 41. P5.2 — Alarmes, notifications et tableau de bord

**Code :** [`infra/modules/observability/`](infra/modules/observability/), [`infra/envs/dev/observability/`](infra/envs/dev/observability/) · **ADR :** [0053](docs/adr/0053-observabilite-metriques-metier-alarmes-sns-tableau-de-bord.md) · **Tableau de bord :** CloudWatch → *Dashboards* → `rag-dev`

### Le concept : des journaux aux alertes

```mermaid
flowchart LR
    L["Journaux JSON<br/>« answered », « internal_error »"] -->|filtres de métriques| M["Métriques RAG/rag-dev<br/>Questions, Refusals, InternalErrors,<br/>InputTokens, OutputTokens"]
    LM["Métriques Lambda<br/>Errors, Throttles, Duration, Invocations"] --> A
    M --> A["6 alarmes"]
    M -->|calcul de métriques| C["Coût Bedrock estimé<br/>(input × 1,10 + output × 5,50) / 10⁶"]
    C --> A
    A -->|changement d'état| S["SNS rag-dev-alerts"] -->|e-mail| U["Toi"]
    M & LM --> D["Tableau de bord rag-dev<br/>+ CloudFront, WAF (us-east-1)"]
```

| Notion | Ici |
|---|---|
| **Filtre de métriques** | `{ $.message = "answered" && $.refused IS TRUE }` → +1 sur `Refusals` ; `$.input_tokens` → somme des tokens |
| **Calcul de métriques** (*metric math*) | une alarme sur une **expression** : le coût en dollars sur 24 h, à partir des tokens |
| **Alarme** | états `OK`, `ALARM`, `INSUFFICIENT_DATA` ; notification à chaque **changement d'état** (vers `ALARM` et retour à `OK`) |
| **SNS** | sujet auquel s'abonnent des destinataires ; un abonnement e-mail doit être **confirmé** |

**Pourquoi deux alarmes d'erreurs ?** La métrique `Errors` de Lambda ne compte que les **plantages** (timeout, mémoire, échec d'initialisation). Le gestionnaire **intercepte** les exceptions et renvoie un 500 : pour Lambda, l'invocation a réussi. Seule la métrique tirée des journaux (`InternalErrors`) les voit.

**L'adresse e-mail** est lue dans `/rag/shared/alert-email`, un paramètre SSM créé une fois à la main : elle n'apparaît ni dans le dépôt public, ni dans le plan (valeur sensible).

### Ce qu'on observe : un incident réel, dès le premier jour

Juste après l'`apply` (17 ressources, « No changes » ensuite), trois questions de test → **HTTP 500**. Le tableau de bord n'avait pas encore de données, mais les journaux JSON donnaient la cause en une requête :

```
filter level = "ERROR"
→ internal_error · ValidationException · "Error 002: Access to Bedrock models is not allowed for this account"
```

Même erreur avec l'identité administrateur depuis le poste : ce n'est ni le code ni l'IAM de la Lambda, mais une **restriction posée par AWS au niveau du compte** (Bedrock fonctionnait à 19 h 06, plus à 19 h 24). Et l'alarme :

```
rag-dev-internal-errors  ALARM  Threshold Crossed: 1 datapoint [3.0] was greater than or equal to the threshold (1.0)
```

La chaîne complète (journaux → filtre → métrique → alarme → SNS) a fonctionné **sur un vrai incident**, quelques minutes après sa création.

> **Leçons :**
> 1. Les journaux structurés donnent la **cause** (`errorType`, `errorMessage`, pile d'appels) ; les alarmes signalent le **symptôme**.
> 2. Tester avec deux identités (la Lambda, l'administrateur) sépare un problème d'IAM d'un problème de compte.
> 3. Une dépendance externe (ici, l'accès au service lui-même) peut tomber sans changement de notre côté : c'est pour cela qu'on surveille.

> **Pièges :**
> 1. Un abonnement e-mail non confirmé ne reçoit rien (`PendingConfirmation`).
> 2. Une alarme ne notifie qu'au **changement d'état** : si elle était déjà en `ALARM` avant la confirmation de l'abonnement, l'e-mail ne part pas.
> 3. Les métriques des filtres n'existent qu'à partir du premier événement correspondant : `INSUFFICIENT_DATA` au départ est normal.

> **Exercice :** ouvre le tableau de bord `rag-dev` ; dans le widget « Dernières erreurs », retrouve l'erreur `Error 002`. Puis teste la chaîne de notification sans incident : `aws cloudwatch set-alarm-state --alarm-name rag-dev-lambda-throttles --state-value ALARM --state-reason "test"` (elle reviendra seule à `OK`).

---

### Suite de l'incident : la cause

Un e-mail d'AWS reçu le soir même : **« Action Required: Amazon Bedrock Service Suspended »** (type d'événement *Amazon Bedrock Verification Suspension*, catégorie *Fraud Prevention*). AWS n'a pas pu valider certaines informations du compte et a suspendu **Bedrock seul** ; les autres services continuent. Démarche : se connecter **soi-même** à la console en utilisateur racine (jamais par un lien d'e-mail), vérifier la cohérence des coordonnées et du moyen de paiement, ouvrir un ticket *Account and billing* demandant un réexamen, et ne **pas** créer d'autre compte.

---

## 42. P5.3 — Le coupe-circuit budgétaire

**Code :** [`infra/modules/budget-guard/`](infra/modules/budget-guard/), [`infra/envs/dev/observability/main.tf`](infra/envs/dev/observability/main.tf) · **ADR :** [0054](docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md)

### Le concept : une action automatique sur un budget

```mermaid
flowchart LR
    B["Budget rag-dev-monthly<br/>20 $ / mois (tout le compte)"]
    B -->|"50 %, 80 % réel<br/>100 % prévision"| E["E-mail (SNS)"]
    B -->|"100 % réel"| A["Budgets Action<br/>(automatique)"]
    A -->|"endosse"| R["rôle rag-dev-budgets-action<br/>seul droit : attacher CETTE politique à CE rôle"]
    R -->|"iam:AttachRolePolicy"| L["rôle rag-dev-api<br/>+ rag-dev-deny-bedrock"]
    L -.->|"Deny l'emporte sur Allow"| X["Bedrock refusé :<br/>la dépense s'arrête"]
```

**Pourquoi un `Deny` suffit.** Dans l'évaluation IAM, un **refus explicite l'emporte toujours** sur une autorisation. Le rôle de la Lambda garde ses droits Bedrock, mais la politique de refus attachée les neutralise : réponses 500, plus aucun appel facturé. Et c'est **réversible** : détacher la politique rétablit le service.

**Moindre privilège jusqu'au bout.** AWS Budgets n'agit pas avec ses propres droits : il **endosse un rôle** dont l'unique droit est d'attacher **la** politique de refus (condition `iam:PolicyARN`) **au** rôle `rag-dev-api`.

### Les protections contre les coûts, de la plus rapide à la plus robuste

| Protection | Délai | Effet |
|---|---|---|
| WAF (limite par IP) | secondes | bloque un visiteur trop actif |
| Limites dans le code | immédiat | borne chaque question (500 caractères, 10 étapes, 800 tokens) |
| Alarme « coût estimé » (P5.2) | minutes | **prévient** (e-mail) |
| Alertes du budget | heures | **prévient** (e-mail) |
| **Coupe-circuit** | heures | **arrête** Bedrock, sans intervention humaine |

Les données de coût de Budgets ne sont mises à jour que quelques fois par jour : le coupe-circuit est le **dernier** rempart, pas le premier.

### Ce qu'on observe

- `apply` : 7 ressources ; « No changes » ensuite.
- Budget : limite 20 $, dépense réelle 0 $ (calculée dans les heures qui suivent la création).
- Action : **`STANDBY`** (armée), `AUTOMATIC`, seuil 100 %, cible `rag-dev-api`.
- Rôle `rag-dev-api` : aucune politique de refus attachée.

**Rétablir le service** après un déclenchement (une fois la cause comprise) :

```bash
aws budgets execute-budget-action --account-id 069295248429 --budget-name rag-dev-monthly \
  --action-id $(aws ssm get-parameter --name /rag/dev/observability/budget-action-id --query Parameter.Value --output text) \
  --execution-type RESET_BUDGET_ACTION
```

**Test en attente :** Bedrock étant suspendu, le test de bout en bout (budget abaissé à 0,01 $ → action exécutée → politique attachée → Lambda refusée → réinitialisation) sera fait au rétablissement.

> **Pièges :**
> 1. Une action en approbation **manuelle** attend un humain : inutile la nuit.
> 2. Donner au rôle de Budgets `iam:AttachRolePolicy` sans condition : il pourrait attacher **n'importe quelle** politique (y compris administrateur) à n'importe quel rôle.
> 3. Compter sur Budgets pour une réaction rapide : ses données ont plusieurs heures de retard.

> **Exercice :** console *Billing and Cost Management* → *Budgets* → `rag-dev-monthly` → onglet *Actions* : retrouve l'action, son seuil et son statut. Puis IAM → rôle `rag-dev-budgets-action` → lis sa politique et sa condition `iam:PolicyARN`.

---

## 43. P5.4 — LangFuse en production, sans contenu

**Code :** [`src/rag_app/tracing.py`](src/rag_app/tracing.py), [`src/rag_app/handler.py`](src/rag_app/handler.py), [`scripts/put_langfuse_keys.py`](scripts/put_langfuse_keys.py) · **Tests :** [`tests/test_tracing.py`](tests/test_tracing.py) · **ADR :** [0055](docs/adr/0055-langfuse-en-production-traces-sans-contenu.md)

### Le choix : des traces sans contenu (option A)

Une trace LangFuse contient par défaut **tout** : la question, les extraits, la réponse. Pour tenir la promesse de la page, le client LangFuse reçoit une **fonction de masquage**, appliquée par le SDK à chaque entrée, sortie et métadonnée **avant l'envoi** :

```python
def redact(data, **kwargs):
    return None if data is None else "[masqué]"

Langfuse(public_key=…, secret_key=…, environment="dev", mask=redact)
```

Ce qui reste visible : la **structure** (étapes du graphe, outils appelés), les **durées**, les **erreurs**, le **modèle** et les **tokens**. Assez pour exploiter, rien pour espionner.

### Des secrets qui n'entrent jamais dans Terraform

```mermaid
flowchart LR
    E[".env local"] -->|"scripts/put_langfuse_keys.py<br/>(boto3, rien d'affiché)"| P["SSM SecureString<br/>/rag/dev/langfuse/*-key"]
    T["Terraform"] -->|"NOMS seulement<br/>RAG_LANGFUSE_*_PARAMETER"| L["Lambda"]
    T -->|"ssm:GetParameter<br/>sur ces 2 ARN"| L
    L -->|"démarrage à froid :<br/>lecture + déchiffrement via SSM"| P
    L -->|"traces masquées"| LF["LangFuse (UE)"]
```

- Terraform ne lit **jamais** la valeur (pas de `data "aws_ssm_parameter"` sur un secret) : elle ne peut donc pas finir dans l'état.
- Aucun droit KMS : la clé gérée `aws/ssm` autorise le déchiffrement **via SSM** à toute identité du compte qui a `ssm:GetParameter` sur le paramètre.
- **Piège rencontré :** l'AWS CLI v2 ne sait pas lire `file:///dev/stdin` (« Invalid JSON received ») ; et passer la clé en argument (`--value "$SECRET"`) l'expose dans la liste des processus. D'où un petit script Python (boto3) : la clé reste en mémoire.

### Un traçage qui ne casse jamais l'API

- Erreur de configuration (clé absente, SSM inaccessible) → traçage **désactivé**, avertissement `tracing_disabled`, l'API répond.
- `flush()` **avant** de répondre : après la réponse, Lambda gèle l'environnement et les traces en attente seraient perdues.

### Tester la confidentialité sans réseau

`tests/test_tracing.py` utilise un **vrai** client LangFuse, mais remplace l'envoi par un **exportateur OpenTelemetry en mémoire** : on lit exactement ce qui serait parti. Un marqueur est glissé dans la question, les extraits et la réponse ; il ne doit apparaître nulle part, et `[masqué]` doit apparaître (preuve que le contenu a été masqué, pas seulement absent). **Contre-épreuve** : masquage désactivé → le test échoue.

### Ce qu'on observe en production (Bedrock toujours suspendu)

Une question → 500 (Bedrock), mais **aucun** `tracing_disabled` : les clés ont été lues dans SSM. Dans LangFuse (API, environnement `dev`) :

```
CHAIN  rag-api              niveau=ERROR    entrée='[masqué]'
CHAIN  force_search         niveau=DEFAULT  entrée='[masqué]'  sortie='[masqué]'
CHAIN  tools                niveau=ERROR    entrée='[masqué]'
TOOL   search_constitution  niveau=ERROR    entrée='[masqué]'
« Qui vote la loi » présent : False
```

La chaîne Lambda → SSM → LangFuse fonctionne, et le masquage tient **en conditions réelles**. (L'ancienne API `/api/public/traces` répond **410 Gone** : passer par le SDK, `api.observations.get_many(fields="core,basic,io,metadata")`.)

### Le refus hors sujet

Prompt : « Si la question ne porte pas sur la Constitution (cuisine, actualité, culture générale…), réponds exactement : « Je ne sais pas : … » ». Nouvelle question `hors-sujet-cuisine` dans `eval_questions.json` (14 questions). Évaluation **locale** (qwen3:8b, Chroma) : tarte tatin → phrase exacte (donc aucune source), question piège « sept ans » toujours corrigée avec l'article 6 ; recherche 11/11, mots-clés 13/14, citations 11/11.

**En attente du rétablissement de Bedrock :** trace d'une réponse réussie (modèle, tokens) et `evaluate.py lambda` sur Haiku avec la nouvelle question.

> **Pièges :**
> 1. Un test de confidentialité qui passe ne prouve rien tant qu'on ne l'a pas vu **échouer** (contre-épreuve).
> 2. `data "aws_ssm_parameter"` sur un secret : la valeur entre dans l'état Terraform.
> 3. Oublier `flush()` dans une Lambda : traces perdues au gel de l'environnement.

> **Exercice :** dans l'interface LangFuse (environnement `dev`), ouvre la dernière trace `rag-api` : repère les étapes, le niveau `ERROR`, et vérifie que chaque entrée affiche `[masqué]`.

---

## Bilan de P5

| Brique | Résultat |
|---|---|
| P5.1 | Journaux JSON natifs ; **fuite de confidentialité corrigée** (la question était journalisée via les arguments d'outils) (ADR-0052) |
| P5.2 | 5 métriques tirées des journaux, 6 alarmes (dont coût Bedrock estimé), SNS, tableau de bord ; **validé par un incident réel** (ADR-0053) |
| P5.3 | Budget 20 $/mois et **coupe-circuit** automatique qui refuse Bedrock (ADR-0054) |
| P5.4 | LangFuse en production **sans contenu**, masquage vérifié en production ; règle hors sujet (ADR-0055) |

**Critère de fin :** une erreur provoquée déclenche une alerte ✅ (l'incident Bedrock a déclenché `internal-errors`) ; les traces apparaissent dans LangFuse ✅ (traces d'erreur masquées) ; un seuil budgétaire de test déclenche une alerte ⏳ (test du coupe-circuit au rétablissement de Bedrock).

**Leçon transversale de P5 :** observer, c'est aussi **se relire** : en regardant nos journaux, on a trouvé une fuite de confidentialité ; en regardant nos alarmes, un incident AWS ; en regardant les réponses, un refus mal formulé.

---

## 44. Les tests en attente (Bedrock toujours suspendu)

### Bedrock : toujours suspendu, partout

`Error 002` en eu-west-3, eu-central-1 et us-east-1, pour la génération comme pour les embeddings : la suspension porte sur **le compte**, pas sur une région. Seul le support AWS peut la lever (examen de la vérification du compte).

### Le quota Lambda est rétabli : la couche 3 devient réelle

`get-service-quota` → **1000** (le ticket de P3.1 a abouti). D'où, dans `infra/envs/dev/app/terraform.tfvars` :

```hcl
reserved_concurrency = 1   # jamais plus d'une question traitée à la fois en dev
```

**Test :** 6 requêtes signées **simultanées** :

```
HTTP 500 en 4.3 s   (la seule traitée : échoue sur Bedrock)
HTTP 429 en 0.2 s   ReservedFunctionConcurrentInvocationLimitExceeded   ×5
```

Une seule exécution à la fois, les autres refusées **instantanément** et **sans coût** (Bedrock n'est jamais appelé). Et l'alarme de P5.2 a suivi : `rag-dev-lambda-throttles` → **ALARM** (« 5.0 ≥ 1.0 »).

### Le coupe-circuit : un garde-fou qui doit mesurer la consommation brute

Pour le tester, le budget est abaissé temporairement à 0,01 $ (`terraform apply -var monthly_budget_usd=0.01`). Constat : Budgets affiche une dépense réelle de **0,0 $**. Deux raisons :
1. Budgets ne recalcule la dépense que **quelques fois par jour** (le budget venait d'être créé) : c'est la latence connue du coupe-circuit, observée en vrai ;
2. par défaut, un budget compte la dépense **après crédits** (`IncludeCredit: true`). Le compte n'en a pas (`aws freetier get-account-plan-state` → 0 $), mais des crédits futurs **masqueraient** la consommation et empêcheraient le coupe-circuit de se déclencher.

**Correction :** `cost_types { include_credit = false, include_refund = false }` : le garde-fou mesure la consommation **brute**.

### Douze heures plus tard : un prérequis caché

Le lendemain, le budget affiche toujours **0,0 $**, et **aucune prévision**. Cost Explorer répond : « Data is not available… If just enabled Cost Explorer, data might not be ingested yet ». Dans la console : « Welcome to AWS Cost Management. Since this is your first visit, it will take some time to prepare your cost and usage data. Please check back in 24 hours ».

**Cost Explorer n'avait jamais été ouvert** : les données de coût du compte n'étaient pas préparées. Or AWS Budgets s'appuie sur ces mêmes données. **Jusqu'ici, la couche 6 était inopérante sans qu'on le sache** : un budget à 20 $ n'aurait jamais rien mesuré, donc jamais rien coupé. C'est précisément ce que le test devait révéler.

Correction : première visite de Cost Explorer (pas d'API pour l'activer), données sous ~24 h ; prérequis ajouté à l'ADR-0054. Le budget reste à 0,01 $ pour terminer le test dès l'arrivée des données (politique attachée, refus IAM, réinitialisation, retour à 20 $).

Autre constat de la nuit : la surveillance lancée en arrière-plan a perdu ses identifiants à l'expiration de la session SSO (4 h). Une tâche longue a besoin d'identifiants qui se renouvellent seuls : c'est ce qu'apportera l'OIDC de la CI (P6).

> **Leçons :**
> 1. Un garde-fou budgétaire se règle sur ce qu'on **consomme**, pas sur ce qu'on **paie** : les crédits, remboursements et remises ne doivent pas l'aveugler.
> 2. Un garde-fou **non testé** n'est qu'une hypothèse : sans le test, on aurait cru la couche 6 active alors qu'elle n'avait aucune donnée à surveiller.

---

## 45. P6.1 — GitHub Actions sans clé : l'OIDC

**Code :** [`infra/modules/github-oidc/`](infra/modules/github-oidc/), [`infra/shared/main.tf`](infra/shared/main.tf) · **ADR :** [0056](docs/adr/0056-ci-github-actions-oidc-deux-roles-plan-et-deploiement.md)

### Le concept : échanger un jeton signé contre un rôle

```mermaid
sequenceDiagram
    participant GH as GitHub Actions (exécution)
    participant OIDC as Émetteur OIDC de GitHub
    participant STS as AWS STS
    participant AWS as Ressources AWS
    GH->>OIDC: demande un jeton (permission id-token: write)
    OIDC-->>GH: jeton signé : aud=sts.amazonaws.com, sub=repo:FestiFete/RAG-LangChain:pull_request
    GH->>STS: AssumeRoleWithWebIdentity(rôle github-rag-ci-plan, jeton)
    STS->>STS: signature valide ? aud et sub conformes aux conditions du rôle ?
    STS-->>GH: identifiants temporaires (1 h au plus)
    GH->>AWS: terraform plan (lecture seule)
```

Aucune clé n'est stockée dans GitHub : chaque exécution obtient des identifiants **neufs et courts**. Rien à voler, rien à faire tourner, et pas de session qui expire en pleine nuit (§44).

### La condition `sub` : toute la sécurité est là

Tous les jetons de GitHub Actions, de **tous les dépôts du monde**, sont signés par le même émetteur. Sans condition sur `sub`, n'importe quel dépôt pourrait endosser nos rôles. `sub` décrit le contexte : `repo:<dépôt>:pull_request`, `repo:<dépôt>:environment:dev`, `repo:<dépôt>:ref:refs/heads/main`…

### Deux rôles, deux niveaux de confiance

| | `github-rag-ci-plan` | `github-rag-ci-deploy` |
|---|---|---|
| Qui | toute pull request du dépôt | un job dans l'environnement GitHub **protégé** `dev` |
| Droits | lecture seule, **sauf** les secrets LangFuse (refus explicite) | tout sauf IAM, + IAM sur `rag-*` seulement |
| Pourquoi | une PR, c'est du code **non encore relu** | le déploiement a passé la revue |

Le nom des rôles de la CI (`github-rag-ci-*`) ne commence **pas** par `rag-` : le déployeur gère les rôles du projet, pas les siens.

### Ce qu'on observe : la simulation IAM

`aws iam simulate-principal-policy` évalue une action **sans l'exécuter** :

| Rôle | Action | Décision |
|---|---|---|
| plan | lire `/rag/dev/langfuse/secret-key` | **explicitDeny** |
| plan | modifier la Lambda | implicitDeny |
| deploy | modifier la Lambda, pousser une image | allowed |
| deploy | attacher `AdministratorAccess` à `rag-dev-api` | implicitDeny |
| deploy | modifier son **propre** rôle | implicitDeny |
| deploy | politique **en ligne** sur `rag-dev-api` | **allowed** ← risque résiduel |

Ce dernier point est assumé et documenté (ADR-0056) : la parade complète, les **limites de permissions**, sera examinée à l'audit (P7).

> **Pièges :**
> 1. Oublier la condition `sub` (ou mettre un joker trop large comme `repo:*`).
> 2. Donner au rôle des PR des droits d'écriture : une PR malveillante modifierait l'infrastructure avant toute revue.
> 3. `ReadOnlyAccess` lit **aussi** les SecureString : refuser explicitement les secrets.
> 4. Un script shell avec plusieurs blocs `<<'EOF'` imbriqués : zsh analyse tout avant d'exécuter, et un délimiteur répété coupe le bloc (rien ne s'exécute).

> **Exercice :** console IAM → rôle `github-rag-ci-deploy` → *Trust relationships* : repère `aud` et `sub`. Puis simule toi-même `iam:AttachRolePolicy` avec la clé de contexte `iam:PolicyARN` = `arn:aws:iam::aws:policy/AdministratorAccess`.

---

## 46. P6.2 — Le workflow des pull requests

**Code :** [`.github/workflows/pull-request.yml`](.github/workflows/pull-request.yml), [`infra/modules/github-oidc/`](infra/modules/github-oidc/) · **ADR :** [0057](docs/adr/0057-ci-workflow-des-pull-requests-pre-commit-et-plan-par-couche.md) · **PR :** #1

### Le concept : vérifier avant la revue humaine

```mermaid
flowchart LR
    PR["Pull request<br/>vers develop ou main"] --> C["Contrôles<br/>pre-commit --all-files"]
    PR --> M["Plan × 5 couches<br/>(en parallèle)"]
    M --> O["OIDC → github-rag-ci-plan<br/>(lecture seule)"]
    O --> P["terraform plan -lock=false<br/>-detailed-exitcode"]
    P --> K["Commentaire par couche<br/>mis à jour à chaque commit"]
```

- **Mêmes contrôles qu'au poste** : la CI lance `pre-commit`, le même fichier que le hook local. Une seule définition, pas deux qui divergent.
- **Un plan par couche** : chaque couche a son état (ADR-0027), donc son plan, et une couche en erreur n'arrête pas les autres (`fail-fast: false`).
- **`-detailed-exitcode`** : 0 = rien à faire, 2 = changements, 1 = erreur. Seul 1 fait échouer le job ; des changements sont une information, pas une faute.
- **`-lock=false`** : le rôle ne peut pas écrire le verrou dans le bucket d'état ; un plan ne modifie pas l'état.
- **Actions figées par SHA** : `actions/checkout@v7` est une étiquette que son auteur peut déplacer vers un autre code ; un SHA de commit, non.

### Ce qu'on a observé : trois exécutions pour arriver au vert

| Exécution | Échec | Cause | Correction |
|---|---|---|---|
| 1 | OIDC refusé (×5) | Sujet **immuable** : `repo:FestiFete@1170742/RAG-LangChain@1425609029:pull_request` | Le module construit ce sujet (`github_repository_ids`) |
| 1 | `validate` : fichiers modifiés | Verrous avec la seule empreinte `darwin_arm64` | `terraform providers lock -platform=…` (3 plateformes) |
| 1 | checkov : 37 échecs (0 en local) | checkov **Homebrew** : contrôles de graphe absents | checkov **PyPI** au poste ; 49 exceptions motivées |
| 2 | Disque plein | 14 × 775 Mo de fournisseur AWS | `TF_PLUGIN_CACHE_DIR` : une copie partagée |
| 2 | Plan data/edge : `AccessDenied` | `ReadOnlyAccess` ignore S3 Vectors et les forfaits CloudFront | Politique `read-recent-services` |
| 3 | ✅ 6 jobs verts | | |

Résultat de la 3ᵉ exécution, comme prévu : 4 couches « aucun changement », `observability` « 0 to add, **1 to change** » avec `limit_amount = "0.01" -> "20"`. C'est le budget laissé à 0,01 $ pour le test du coupe-circuit (§44) : **le plan rend visible un écart entre le code et le compte**.

### Le sujet immuable

Avec `repo:<propriétaire>/<nom>`, la confiance porte sur un **nom**. Si le dépôt est supprimé puis recréé sous ce nom, par toi ou par quelqu'un qui récupère le nom, le nouveau dépôt hérite de l'accès. Le sujet immuable ajoute les **identifiants numériques**, qui ne sont jamais réattribués :

```bash
gh api repos/FestiFete/RAG-LangChain/actions/oidc/customization/sub
# {"use_immutable_subject":true,"sub_claim_prefix":"repo:FestiFete@1170742/RAG-LangChain@1425609029"}
```

### Un outil local plus faible que la CI, sans le savoir

Même version de checkov (3.3.20), résultats différents : le paquet Homebrew n'exécutait aucun contrôle de **graphe** (ceux qui relient plusieurs ressources, comme « ce bucket a-t-il une configuration de cycle de vie ? »). Aucun message, aucun avertissement : seulement **205 contrôles au lieu de 238**. Les risques étaient bien acceptés, mais en commentaire ; ils sont maintenant des exceptions `checkov:skip=<id>:<raison>` posées **à côté de la ressource**.

> **Pièges :**
> 1. Copier le format `repo:<propriétaire>/<nom>` d'un tutoriel sans vérifier le réglage du dépôt : c'est le jeton réel qui fait foi.
> 2. Des fichiers de verrouillage générés sur un seul système : la CI (Linux) les modifie et le contrôle échoue.
> 3. Croire que `ReadOnlyAccess` lit tout : la politique gérée par AWS a du retard sur les nouveaux services.
> 4. Une action IAM mal orthographiée est **ignorée sans erreur** : `aws accessanalyzer validate-policy` la détecte (ici `pricingplanmanager:ListTagsForResource`, qui n'existe pas).
> 5. Comparer deux outils « de même version » sans comparer **le nombre de contrôles exécutés**.

> **Exercice :** sur une branche, change la valeur par défaut de `daily_cost_threshold_usd` dans `infra/envs/dev/observability/variables.tf`, pousse et ouvre une PR : observe quel commentaire change, et vérifie qu'il est **mis à jour** (pas dupliqué) quand tu pousses un second commit. Puis ferme la PR sans la fusionner.

---

## 47. P6.3 — Déployer en dev, et laisser le garde-fou dire non

**Code :** [`.github/workflows/deploy-dev.yml`](.github/workflows/deploy-dev.yml), [`scripts/apply-layer.sh`](scripts/apply-layer.sh), [`evaluate.py`](evaluate.py) (`--gate`) · **ADR :** [0058](docs/adr/0058-ci-deploiement-en-dev-gitops-garde-fou-qualite.md) · **PR :** #2

### Le concept : GitOps, le dépôt dit ce qui tourne

```mermaid
flowchart LR
    F["Fusion d'une PR<br/>dans develop"] --> I["Image<br/>image_tag de terraform.tfvars<br/>construite si absente (ARM)"]
    I --> T["Terraform<br/>data → app → edge<br/>plan enregistré puis appliqué"]
    T --> E{"Garde-fou<br/>evaluate.py lambda --gate"}
    E -- "scores ≥ seuils" --> OK["✅ candidat à la prod (P6.4)"]
    E -- "sinon" --> KO["❌ promotion bloquée"]
```

- **On ne déploie pas « le dernier commit »** : on déploie ce que le dépôt **désigne**. Changer `image_tag` dans un commit, c'est demander le déploiement d'une autre image ; revenir en arrière, c'est un `git revert`.
- **Plan enregistré** (`plan -out`, puis `apply <fichier>`) : ce qui est appliqué est exactement ce qui a été affiché, même si le code ou le compte bouge entre les deux.
- **Environnement GitHub `dev`** : seul `develop` peut y entrer, et seul un job de cet environnement peut endosser le rôle de déploiement (`sub = …:environment:dev`). Une PR ou une autre branche ne déploie rien.

### Le garde-fou : un test qui peut échouer

Une évaluation qui **affiche** des scores n'arrête rien. Le garde-fou les compare à des seuils et rend un **code de sortie** : 0 = on continue, 1 = on s'arrête. C'est ce code que la CI lit.

| Mesure | Seuil | Référence (P3.5) |
|---|---|---|
| Réponses en erreur | 0 | 0 |
| Bonne page transmise | ≥ 90 % | 100 % |
| Mots-clés présents | ≥ 85 % | 100 % |
| Citations correctes | ≥ 90 % | 100 % |

La marge absorbe le léger non-déterminisme du LLM ; une vraie régression (mauvais découpage, mauvais modèle, prompt cassé) passe largement dessous.

### Ce qu'on a observé : la 1ʳᵉ exécution

| Job | Durée | Résultat |
|---|---|---|
| Image (ARM64) | 9 s | ✅ `d2613f048540` déjà dans ECR : rien à construire |
| Terraform | 44 s | ✅ data, app, edge : aucun changement, rien appliqué, pas d'invalidation |
| Évaluation | 34 s | ❌ 14/14 HTTP 500 → code de sortie 1 |

Les journaux de la Lambda contiennent l'erreur Bedrock « Error 002 » (compte suspendu) : **le déploiement est sain, le service ne l'est pas**, et le garde-fou le dit. Un workflow rouge n'est pas un échec de la CI : c'est la CI qui fait son travail.

> **Pièges :**
> 1. Une évaluation sans code de sortie : la CI reste verte quelle que soit la qualité.
> 2. `tee` dans une étape sans `set -o pipefail` : le code de sortie est celui de `tee` (0), l'échec disparaît.
> 3. `plan` puis `apply` sans fichier de plan : l'apply recalcule, et peut faire autre chose que ce qu'on a relu.
> 4. Interrompre un apply (`cancel-in-progress: true`) : l'état et le verrou peuvent rester incohérents.
> 5. Construire « HEAD » quand le dépôt désigne une autre image : ce qui tourne ne correspond plus à rien de lisible.

> **Exercice :** dans `evaluate.py`, monte provisoirement le seuil `mots_cles` à `1.01`, puis lance `uv run python -c "import evaluate as e; print(e.gate({'recherche':1,'mots_cles':1,'citations':1,'erreurs':0}))"` : qu'affiche le garde-fou, et pourquoi un seuil > 100 % est-il un test utile du garde-fou lui-même ? Remets ensuite `0.85`.

---

## 48. Le coupe-circuit testé de bout en bout

**ADR :** [0054](docs/adr/0054-coupe-circuit-budgetaire-budgets-action-refus-de-bedrock.md) · suite du §42 et du §44

Le 2026-10-21, les données de coût sont arrivées (Cost Explorer ouvert la veille) : **0,66 $** dépensés ce mois-ci, pour un budget abaissé à **0,01 $**. Chaque maillon a été vérifié :

| Maillon | Observation |
|---|---|
| Mesure | budget : dépense réelle 0,664 $ (= Cost Explorer : 0,6638 $) |
| Déclenchement | action `APPLY_IAM_POLICY` : `EXECUTION_SUCCESS` |
| Notification | e-mail d'AWS Budgets reçu (SNS `rag-dev-alerts`) |
| Effet | `rag-dev-deny-bedrock` attachée à `rag-dev-api` |
| Résultat | Lambda : `AccessDeniedException … explicit deny in an identity-based policy: …rag-dev-deny-bedrock` |
| Remise en état | budget → 20 $, **puis** `RESET_BUDGET_ACTION` → `STANDBY`, politique détachée, « No changes » |
| Retour | Lambda : de nouveau la seule erreur Bedrock « Error 002 » (compte suspendu) |

Remarque : la Lambda était **déjà** bloquée par la suspension de Bedrock. Le refus IAM est pourtant apparu : IAM décide **avant** que la requête n'atteigne Bedrock. Un refus explicite l'emporte sur tout.

### L'ordre compte

L'action est **automatique** : elle se déclenche dès que la dépense dépasse la limite. Réinitialiser l'action alors que le budget vaut encore 0,01 $ (pour 0,66 $ dépensés) la redéclencherait aussitôt. On remonte donc **d'abord** la limite, **ensuite** on réinitialise.

> **Pièges :**
> 1. Un coupe-circuit jamais déclenché n'est pas un coupe-circuit : sans ce test, l'absence de données de coût (§44) serait passée inaperçue.
> 2. Réinitialiser avant de remonter le budget : l'action se redéclenche, la Lambda reste coupée.
> 3. Oublier de remettre la limite : le budget à 0,01 $ couperait Bedrock dès le premier centime du mois suivant.

> **Exercice :** dans la console *Budgets* → `rag-dev-monthly` → onglet *Alerts* puis *Actions* : retrouve l'historique de l'exécution (date, `EXECUTION_SUCCESS`, puis `RESET`). Quel délai sépare le franchissement du seuil de l'exécution de l'action ?

---

## 49. P6.5 — Des dépendances figées, mais pas oubliées

**Code :** [`.github/dependabot.yml`](.github/dependabot.yml), [`.pre-commit-config.yaml`](.pre-commit-config.yaml) (hook `pip-audit`), [`deploy-dev.yml`](.github/workflows/deploy-dev.yml) (job Image) · **ADR :** [0059](docs/adr/0059-dependances-a-jour-et-sures-dependabot-pip-audit.md)

### Le concept : figer ET suivre

Figer les versions rend chaque construction **reproductible**. Le revers : une version figée ne bouge plus, même quand une faille y est publiée. Il faut donc deux outils complémentaires :

| Outil | Question posée | Quand |
|---|---|---|
| `pip-audit` (hook pre-commit) | « Une de nos bibliothèques **de production** a-t-elle une faille connue ? » | à chaque modification de `uv.lock`, et dans chaque PR |
| Alertes Dependabot | « Une faille vient d'être publiée sur une dépendance, quel que soit son groupe ? » | en continu |
| Mises à jour Dependabot | « Une version plus récente existe-t-elle ? » | chaque semaine, après **7 jours** de délai |

Le délai (`cooldown`) est une protection de la chaîne d'approvisionnement : une version piégée publiée sur un registre est souvent détectée et retirée en quelques jours. Les correctifs de **sécurité**, eux, n'attendent pas.

### Ce qu'on a observé : une faille réelle dès le premier lancement

```text
certifi 2026.7.22  PYSEC-2026-4320 (GHSA-6q48-6c7w-9gw2)  corrigé en 2026.10.19
```

`certifi` fournit la liste des autorités de certification auxquelles Python fait confiance. Elle contenait une racine dont **huit intermédiaires ont des clés privées compromises** : avec l'une d'elles, un attaquant placé sur le réseau peut présenter un certificat « valide » pour n'importe quel site, et lire le trafic TLS. Dans notre image, `httpx` (LangChain, LangFuse) s'appuie sur `certifi`.

Correction : `uv lock --upgrade-package certifi`. Contre-épreuve : le hook **échoue** sur l'ancien `uv.lock` et **passe** sur le nouveau.

### Construire, puis désigner

Une PR ne peut désigner (`image_tag`) qu'une image **qui existe déjà** : le plan de la couche `app` lit son empreinte dans ECR. D'où deux temps :

```mermaid
flowchart LR
    A["PR 1 : modifie uv.lock<br/>(ou Dockerfile, src/rag_app)"] -->|fusion| B["deploy-dev construit<br/>l'image du commit fusionné"]
    B --> C["PR 2 : image_tag = ce commit<br/>(plan app : nouvelle empreinte)"]
    C -->|fusion| D["deploy-dev applique<br/>et évalue"]
```

La PR 2 est minuscule (une ligne), mais c'est elle qui **décide** du déploiement, et son plan montre l'empreinte qui va changer.

### La branche par défaut

Dependabot lit sa configuration sur la branche **par défaut** du dépôt. C'était `main`, restée au commit initial : le fichier aurait été ignoré sans aucun message. La branche par défaut est maintenant `develop` ; `main` sera la branche des versions de prod (P6.4).

> **Pièges :**
> 1. Figer sans suivre : la reproductibilité devient de l'obsolescence.
> 2. Croire que l'analyse d'ECR suffit : elle ne voit que les paquets du système, pas les bibliothèques Python.
> 3. Une configuration Dependabot sur une autre branche que la branche par défaut : ignorée, sans erreur.
> 4. Désigner une image dans la PR qui la crée : le plan échoue, l'image n'existe pas encore.
> 5. Fusionner automatiquement les mises à jour : une mise à jour change le code exécuté.

> **Exercice :** onglet *Security* du dépôt → *Dependabot alerts* : y a-t-il des alertes sur les groupes `local` ou `lab`, que `pip-audit` (production seule) ne voit pas ? Puis *Insights* → *Dependency graph* → *Dependabot* : vérifie que les cinq écosystèmes apparaissent, avec la date de leur dernière vérification.

---

### Ce qu'on a observé : Dependabot dès les premières minutes

| PR | Auteur | Contenu | Suite |
|---|---|---|---|
| #4 | nous | certifi corrigé (trouvé par `pip-audit`), Dependabot, hook | fusionnée → image `537a58fef362` construite |
| #5 | Dependabot (sécurité) | la **même** correction de certifi | **fermée** : doublon, et verrou réécrit dans un format plus ancien (`revision` 5 → 3) |
| #6 | Dependabot (images) | uv 0.13.4 (même autorité compromise, embarquée dans uv), nouvelle base AWS | empreintes vérifiées contre les registres, fusionnée → image `15d3e81d86af` |
| #7 | nous | `image_tag = "15d3e81d86af"` | plan : 1 changement (`image_uri`) → fusionnée → Lambda sur `sha256:ef6b023e…` |

Trois leçons :
- **un outil n'est pas infaillible** : la PR de sécurité était juste sur le fond, mais elle dégradait le verrou. On relit une PR de robot comme une autre ;
- **le délai de 7 jours ne s'applique pas aux images** de ces registres (« no publication date was available ») : on vérifie l'empreinte nous-mêmes (`docker buildx imagetools inspect public.ecr.aws/lambda/python:3.13`) ;
- **une nouvelle image de base ne veut pas dire moins de failles** : le scan ECR est resté à 12 élevées. On mesure au lieu de supposer.

On a regroupé deux correctifs en **un seul déploiement** : la #7 visait d'abord `537a58fef362`, puis a été mise à jour vers `15d3e81d86af` après la fusion de la #6.

---

*P6 est terminé (hors garde-fou vert, en attente de Bedrock).*

## 50. P7.0 — L'audit Well-Architected, avant de dupliquer

**Rapport :** [`docs/audit/2026-10-21/`](docs/audit/2026-10-21/README.md)

### Le concept : auditer avant de copier

La prod réutilisera les modules de dev. Un défaut trouvé **avant** la copie se corrige une fois ; **après**, deux fois, et la prod en souffre entre-temps. D'où l'ordre choisi : audit, corrections, puis prod.

### La méthode : douze regards indépendants

| Étape | Ce qui se passe |
|---|---|
| Contexte partagé | inventaire du dépôt et scanners lancés **une fois** (checkov, tflint, pip-audit, pytest…) |
| 12 auditeurs en parallèle | un par dimension : les 6 piliers Well-Architected + architecture, Terraform, modularité, découplage, scalabilité, maintenabilité |
| Grille pondérée | chaque critère : *Met* (1), *Partial* (0,5), *Missing* (0) ; **pas de preuve (`fichier:ligne`) = pas de crédit** |
| Consolidation | note globale pondérée (sécurité ×1,5, fiabilité ×1,3), dédoublonnage, feuille de route |
| Plafonnement | un seul constat *Critical* plafonnerait la maturité à 2/5, quelle que soit la moyenne |

### Ce qu'on a observé

**77/100, maturité 4**, aucun *Critical*. Forts : coûts (89), scalabilité (91), Terraform (85). Faibles : fiabilité (65), modularité (65), excellence opérationnelle (68).

Le seul *High* (SEC-F1) était **déjà écrit dans un ADR** comme « risque résiduel » (ADR-0056) — mais sous-estimé : avec `CreateRole` et `PutRolePolicy` sur `rag-*`, la CI peut créer un rôle administrateur, et détacher le coupe-circuit. Un risque documenté n'est pas un risque traité.

Beaucoup de constats se recoupent : 94 constats bruts, **15 thèmes**. Le même défaut (par exemple des délais SDK de 60 s pour une Lambda de 30 s) est vu par la fiabilité, la performance, le découplage et la scalabilité : c'est le signe d'un vrai problème.

> **Pièges :**
> 1. Un scanner vert n'est pas un audit : checkov passait à 251/0, l'audit a trouvé 94 constats.
> 2. Additionner les constats de chaque dimension : un même défaut serait compté quatre fois.
> 3. Un risque accepté dans un ADR reste un constat s'il est réel ; seule sa sévérité tient compte du contexte.
> 4. Auditer sans preuve : « je crois que… » ne vaut aucun point.

> **Exercice :** ouvre [`docs/audit/2026-10-21/08-terraform.md`](docs/audit/2026-10-21/08-terraform.md), constat TF-F2 (le bloc `import`). Explique en une phrase ce qui se passerait si l'on copiait `infra/envs/dev/edge` vers `infra/envs/prod/edge` sans le supprimer.

---

*P7.0 terminé.*

## 51. P7.1a — Borner ce que la CI peut donner : la limite de permissions

**Code :** [`infra/modules/github-oidc/main.tf`](infra/modules/github-oidc/main.tf), [`infra/shared/main.tf`](infra/shared/main.tf) · **ADR :** [0060](docs/adr/0060-limite-de-permissions-des-roles-geres-par-la-ci.md) · **Constat d'audit :** SEC-F1

### Le problème : qui peut créer des rôles peut tout faire

Donner à la CI le droit de créer des rôles et d'y écrire des politiques, c'est lui donner le droit de créer un administrateur. Le préfixe `rag-*` ne change rien : `rag-x` avec `*:*` reste un administrateur.

### Le concept : un plafond posé sur chaque rôle

```mermaid
flowchart LR
    I["Politiques du rôle<br/>(ce qu'il demande)"] --> E{"Droits effectifs<br/>= intersection"}
    L["Limite de permissions<br/>(le plafond)"] --> E
    E --> R["Ce que le rôle peut vraiment faire"]
```

Une **limite de permissions** ne donne aucun droit : elle plafonne. Même avec `*:*`, un rôle qui porte la limite ne peut faire que ce qu'elle autorise. Il reste à **forcer** la CI à poser la limite : c'est la condition `iam:PermissionsBoundary` sur `CreateRole`, `PutRolePolicy` et les autres actions qui donnent des droits. Sans la limite, la requête est refusée.

### Ce qu'on a observé : la simulation IAM

| Cas | Décision |
|---|---|
| créer un rôle sans limite | implicitDeny |
| créer `rag-prod-api` avec la limite | **allowed** |
| créer `rag-evil` avec la limite | implicitDeny (seuls les `rag-*-api`) |
| poser `AdministratorAccess` comme limite | implicitDeny |
| retirer la limite, détacher ou réécrire le coupe-circuit, modifier le budget | **explicitDeny** |
| déployer la Lambda, poser la limite sur `rag-dev-api` | allowed |

17/17 conformes. Et un rôle « `*:*` » plafonné par la limite : IAM, état Terraform, budgets, Lambda → refusés ; Bedrock, vecteurs, clés LangFuse → autorisés (les besoins de la Lambda, rien de plus).

**La simulation a montré un trou de la première version.** La CI pouvait encore créer un rôle `rag-evil` limité, mais **hors du coupe-circuit**, qui ne protège que `rag-dev-api`. Correction : la CI ne gère plus que les rôles `rag-*-api`.

> **Pièges :**
> 1. Nommer la limite avec le préfixe que la CI gère : elle pourrait la réécrire.
> 2. Oublier d'interdire `DeleteRolePermissionsBoundary` : la limite s'enlève.
> 3. Une action qui n'existe pas (`budgets:DeleteBudget`) est ignorée sans erreur ; Access Analyzer la signale.
> 4. Croire qu'un refus est total : la condition ne s'applique pas à `UpdateAssumeRolePolicy` (risque résiduel, borné par la limite et le coupe-circuit).

> **Exercice :** avec `aws iam simulate-custom-policy`, simule une politique `*:*` plafonnée par la limite (récupère-la avec `aws iam get-policy-version`), pour `s3:ListAllMyBuckets` puis pour `bedrock:InvokeModel`. Lequel est autorisé, et pourquoi ?

---

Vérifié après le déploiement par la CI : la limite est posée sur `rag-dev-api`, la Lambda écrit toujours ses journaux, et Bedrock répond « Error 002 » (compte suspendu), pas `AccessDenied` : la limite laisse passer l'appel.

## 52. P7.1b — Ce qui vaut pour tout le compte va dans la couche de compte

**Code :** [`infra/account/`](infra/account/) · **ADR :** [0061](docs/adr/0061-couche-de-compte-budget-et-coupe-circuit-pour-tous-les-environnements.md) · **Constats d'audit :** ARC-F2, MOD-F7, TF-F4

### Le concept : la portée d'une ressource décide de sa couche

| Portée | Couche | Exemples |
|---|---|---|
| le compte entier | `infra/account` | budget, coupe-circuit |
| partagé entre environnements | `infra/shared` | registre d'images, OIDC, limite de permissions |
| un environnement | `infra/envs/<env>/*` | Lambda, index, CloudFront, alarmes |

Le budget porte sur **tout** le compte : déclaré dans la couche dev, il aurait été recopié avec elle pour la prod, ce qui donne deux budgets de compte et deux coupe-circuits, chacun aveugle à l'autre environnement.

### L'ordre de la bascule : jamais sans protection

1. créer le nouveau budget et le nouveau coupe-circuit (`infra/account`) ;
2. **ensuite** supprimer les anciens (`envs/dev/observability`).

Dans l'ordre inverse, le compte serait resté quelques minutes sans coupe-circuit.

### Ce qu'on a observé

- Le nouveau budget affiche aussitôt la dépense du mois (0,664 $) : AWS la **recalcule** à partir des données de coût, et la recréation n'a rien perdu.
- Rôles protégés lus dans les contrats (`/rag/dev/api/role-name`) : il suffira d'ajouter `"prod"` à `environments`.
- La CI ne peut ni détacher `rag-account-deny-bedrock`, ni modifier le budget (`explicitDeny`, motifs de l'ADR-0060).
- Nouveau sujet SNS : il faut **confirmer l'abonnement**. Tant que c'est `PendingConfirmation`, aucune alerte n'arrive.

> **Pièges :**
> 1. Mettre une ressource de compte dans une couche d'environnement : la copie de la couche la duplique.
> 2. Supprimer l'ancienne protection avant de créer la nouvelle.
> 3. Oublier de confirmer l'abonnement e-mail : les alertes partent dans le vide.

> **Exercice :** ajoute `"prod"` à `environments` dans `infra/account/variables.tf` et lance `terraform plan` : quelle erreur obtiens-tu, et pourquoi est-ce une bonne chose avant que la prod existe ? Annule ensuite la modification.

---

*P7.1 terminé.*

## 53. P7.2a — Une copie qui se trahit d'elle-même

**Code :** [`scripts/check_layer_identity.py`](scripts/check_layer_identity.py) · **ADR :** [0062](docs/adr/0062-identite-des-couches-verifiee-cle-d-etat-environnement-imports.md) · **Constats d'audit :** TF-F1, TF-F2

### Le danger : une copie silencieusement fausse

Copier `envs/dev/app` vers `envs/prod/app` est le geste prévu pour créer la prod. Mais trois lignes y gardent l'identité de dev, et **Terraform ne dit rien** :

| Ligne copiée | Effet en prod |
|---|---|
| `key = "dev/app/terraform.tfstate"` | le plan de prod lit l'**état de dev** et propose de remplacer `rag-dev-api` par `rag-prod-api` |
| `default = "dev"` (environnement) | la prod lit et écrit les contrats `/rag/dev/*` |
| bloc `import` (abonnement CloudFront de dev) | deux états gèrent la même ressource |

### Le concept : l'identité se déduit du chemin

Le dossier dit déjà tout : `infra/envs/prod/app`, c'est l'environnement `prod` et la couche `app`. Le contrôle compare ce que disent les fichiers à ce que dit le chemin, et refuse le commit s'ils divergent.

### Ce qu'on a observé : la contre-épreuve

Sur une copie du dépôt, `envs/dev` recopié tel quel vers `envs/prod` donne :

```text
❌ infra/envs/prod/app/backend.tf : clé d'état « dev/app/terraform.tfstate », attendu « prod/app/terraform.tfstate »
❌ infra/envs/prod/app/terraform.tfvars : environment = « dev », attendu « prod »
… (8 erreurs, code de sortie 1)
```

Et sur le dépôt actuel, avant correction, le contrôle a trouvé les 9 défauts existants, dont le bloc `import` oublié depuis P4.3.

> **Pièges :**
> 1. Une valeur par défaut « commode » (`default = "dev"`) devient une erreur silencieuse dès qu'on copie.
> 2. Un bloc `import` laissé « comme trace » reste du code actif : recopié, il agit.
> 3. Un contrôle qui n'a jamais échoué ne prouve rien : on le fait échouer exprès (contre-épreuve).

> **Exercice :** dans `infra/envs/dev/edge/terraform.tfvars`, remplace `"dev"` par `"prod"`, puis lance `python3 scripts/check_layer_identity.py`. Que dit-il, et pourquoi Terraform, lui, n'aurait rien signalé ? Remets `"dev"`.

---

## 54. P7.2b — Ce qui se recopie doit être mince

**Code :** [`infra/layers/`](infra/layers/), [`infra/modules/contract-publish/`](infra/modules/contract-publish/), [`infra/modules/contract-read/`](infra/modules/contract-read/) · **ADR :** [0063](docs/adr/0063-modules-de-couche-et-contrats-ssm-factorises.md)

### Le concept : séparer la logique des valeurs

```mermaid
flowchart LR
    subgraph envs["infra/envs/&lt;env&gt;/app (mince, recopiée)"]
        V["backend · fournisseurs<br/>environment · image_tag · réservation"]
    end
    subgraph layers["infra/layers/app (unique)"]
        L["contrats lus · ARN Bedrock<br/>variables RAG_* · contrat publié"]
    end
    V -->|valeurs| L
    L --> M["modules/rag-api<br/>modules/contract-*"]
```

Ce qui **diffère** entre dev et prod (l'identité, quelques valeurs) reste dans la racine. Ce qui doit être **identique** (toute la logique) n'existe qu'une fois. Recopier une racine, c'est recopier 15 lignes de valeurs, pas 100 lignes de câblage.

### Déplacer sans recréer : `moved`

Passer `module.api` dans `module.layer.module.api` change l'**adresse** de chaque ressource dans l'état. Sans précaution, Terraform verrait « une Lambda disparaît, une autre apparaît » et proposerait de détruire puis recréer. Le bloc `moved` lui dit « c'est la même » :

```hcl
moved {
  from = module.api
  to   = module.layer.module.api
}
```

### Ce qu'on a observé

| Couche | Plan |
|---|---|
| data | 7 déplacés · 0 à ajouter, modifier ou détruire |
| app | 10 déplacés · 0 |
| edge | 20 déplacés · 0 (après correction, voir ci-dessous) |
| observability | 12 déplacés · 0 |
| shared, account | 6 et 3 déplacés · 0 |

**La première version d'`edge` modifiait 3 fichiers de la page.** Le chemin source passait de `./../../../../web/app.js` à `../../../layers/edge/../../../web/app.js` : c'était le même fichier, mais un chemin texte différent, donc une republication et une invalidation inutiles. Correction : `path.root` au lieu de `path.module`. Lire chaque « update » d'un plan de refactorisation, c'est ce qui l'a révélé.

> **Pièges :**
> 1. Refactoriser sans `moved` : destruction et recréation, ou deux ressources en conflit de nom.
> 2. `path.module` et `path.root` ne désignent plus le même dossier une fois la logique déplacée dans un module.
> 3. Un module qui attend un fournisseur à alias ne passe pas `terraform validate` seul : on le valide à travers sa racine.
> 4. Un plan « 0 to change » n'est vrai qu'après avoir lu les « will be updated » : un refactoring doit être **neutre**.

> **Exercice :** dans `infra/envs/dev/data`, commente provisoirement le bloc `moved` du module `vector_store` et lance `terraform plan`. Combien de ressources Terraform propose-t-il de détruire, et lesquelles ? Remets le bloc.

---

## 55. P7.3 — Échouer vite, et dire pourquoi

**Code :** [`src/rag_app/errors.py`](src/rag_app/errors.py), [`providers.py`](src/rag_app/providers.py) (`aws_client_config`), [`handler.py`](src/rag_app/handler.py) · **ADR :** [0064](docs/adr/0064-robustesse-de-l-api-delais-503-et-index-protege.md)

### Le concept : une erreur, une cause, une réponse

| Ce qui se passe | Réponse | Qui doit agir ? |
|---|---|---|
| la question est vide ou trop longue | **400** + message | le visiteur |
| Bedrock limité, lent, indisponible, ou en pause | **503** + `Retry-After` | personne : réessayer plus tard |
| un défaut du code ou de la configuration | **500**, sans détail | l'exploitant (alarme) |

Avant, tout ce qui n'était pas un 400 donnait un 500. Une limitation passagère de Bedrock et un vrai bogue se ressemblaient, pour le visiteur comme dans les alarmes.

### Échouer vite : les délais

Sans réglage, botocore attend **60 s** une réponse, puis réessaie. Notre Lambda s'arrête à **30 s**, et en dev elle n'a qu'**une** exécution : un seul appel bloqué occupait la démo pour tout le monde. Avec 3 s de connexion, 10 s de lecture et 2 tentatives au plus, un appel en panne échoue en quelques secondes, et la place se libère.

### Le piège caché : `ValueError` pour deux choses différentes

`ValueError` signalait une question invalide, mais aussi une **configuration** invalide (`RAG_S3_VECTOR_BUCKET est obligatoire…`). Le gestionnaire renvoyait alors ce message interne en 400, au visiteur. Une exception dédiée (`BadRequest`) sépare les deux. Le test l'a prouvé par contre-épreuve : avec l'ancien `except ValueError`, il échoue.

### Ne pas perdre l'alerte

Une panne de Bedrock passait par `internal_error`, donc par son alarme. Classée en 503, elle n'y passerait plus : sans précaution, **on aurait perdu l'alerte** en croyant améliorer les choses. D'où le journal `upstream_unavailable`, et sa métrique et son alarme dédiées.

> **Pièges :**
> 1. Garder les délais par défaut d'un SDK : ils sont pensés pour un script, pas pour une fonction de 30 s.
> 2. Utiliser une exception générique comme signal métier (`ValueError` = « erreur du visiteur »).
> 3. Reclasser une erreur sans déplacer l'alarme qui la surveillait.
> 4. Laisser la télémétrie (`flush()`) pouvoir faire échouer la réponse qu'elle observe.

> **Exercice :** dans `tests/test_errors.py`, ajoute le cas `client_error("ModelNotReadyException")`. Quel `reason` et quel `Retry-After` attends-tu ? Lance `uv run pytest tests/test_errors.py -q` pour vérifier.

---

### Vérifié en conditions réelles (image `5aebb2f0027e`)

Par CloudFront, comme un visiteur, avec Bedrock toujours suspendu :

```text
HTTP/2 503
retry-after: 3600
{"error": "Le service est en pause. Réessayez plus tard.", "request_id": "…"}
```

Dans les journaux : `upstream_unavailable` (`reason: paused`, `errorCode: ValidationException`), et **plus aucun** `internal_error`.

## 56. P7.4 — Évaluer une version avant de la servir

**Code :** [`infra/modules/rag-api/main.tf`](infra/modules/rag-api/main.tf) (`publish`, alias `live`), [`scripts/lambda-release.sh`](scripts/lambda-release.sh) · **ADR :** [0065](docs/adr/0065-versions-lambda-et-alias-live-evaluation-avant-bascule.md)

### Le concept : version, alias, bascule

```mermaid
flowchart LR
    A["terraform apply<br/>(nouvelle image)"] --> V["version N publiée<br/>(pas encore servie)"]
    V --> E{"évaluation de N<br/>appel par son numéro"}
    E --> P["alias live → N<br/>(Function URL, CloudFront)"]
    P -. "retour arrière :<br/>live → N-1" .-> R["version N-1"]
```

- Une **version** est un instantané immuable (image et configuration), numéroté.
- Un **alias** est un nom qui pointe vers une version ; le déplacer change ce que voient les visiteurs, en quelques secondes.
- La Function URL sert l'alias `live` : ce n'est plus `terraform apply` qui met en service, c'est la **bascule**.

### Pourquoi Terraform ne déplace pas l'alias

Si Terraform suivait la dernière version, l'alias basculerait **pendant l'apply**, avant l'évaluation : on retomberait dans le problème. `ignore_changes = [function_version]` lui fait créer l'alias, puis l'oublier. C'est la CI qui le déplace, après l'évaluation.

### Dev et prod : même mécanisme, politique différente

| | Évaluation | Bascule |
|---|---|---|
| dev | avant la bascule | **toujours** (le workflow reste rouge si l'évaluation échoue) |
| prod (P7.5) | avant la bascule | **seulement si vert** |

> **Pièges :**
> 1. Laisser l'outil de déploiement déplacer l'alias : la mise en service précède l'évaluation.
> 2. Évaluer par la Function URL : on évalue la version **servie**, pas la candidate.
> 3. Oublier que les autorisations de CloudFront visent l'alias : sans elles, une URL d'alias refuse CloudFront.
> 4. Compter sur un retour arrière vers une version dont l'image a expiré d'ECR.

> **Exercice :** après le déploiement, lance `AWS_PROFILE=rag-dev scripts/lambda-release.sh status dev`. Quelle version est servie ? Fais un retour arrière vers la précédente avec `rollback`, vérifie avec `status`, puis remets la dernière avec `promote`.

---

## 57. P7.5a — La prod, par copie

**Code :** [`infra/envs/prod/`](infra/envs/prod/), [`scripts/copy_vectors.py`](scripts/copy_vectors.py) · **ADR :** [0066](docs/adr/0066-environnement-prod-cree-par-copie-des-racines-et-des-vecteurs.md)

### Ce qu'on a observé : la copie que P7.2 a rendue sûre

1. `cp -R infra/envs/dev/* infra/envs/prod/` puis le contrôle d'identité : **refusé**, 8 erreurs (clés d'état, environnements).
2. Après correction, `diff` entre `envs/dev/app` et `envs/prod/app` : la clé d'état, `environment = "prod"`, et `reserved_concurrency = 2`. **Rien d'autre.**

C'est tout l'intérêt de P7.2 : la logique n'existe qu'une fois (`infra/layers`), la copie ne porte que l'identité et les valeurs, et une identité oubliée est refusée avant le commit.

### Copier un index sans Bedrock

Un index vectoriel n'est que des triplets (clé, vecteur, métadonnées). Si deux index sont construits pour le **même modèle** et la **même dimension**, recopier les triplets donne exactement le résultat d'une ré-indexation, sans recalculer un seul embedding. Le script le vérifie avant d'écrire, en lisant les contrats des deux couches data.

Vérification : 146 clés, vecteurs et métadonnées **identiques** (empreinte comparée un à un) ; relancer la copie ne change rien.

### Le même octet en dev et en prod

`image_tag = "5aebb2f0027e"` dans les deux environnements, et la même empreinte `c9770f7c…` : ce qui tourne en prod est **exactement** ce qui tourne en dev. On promeut une image, on ne la reconstruit pas.

### La prod en ligne

| Vérification | Résultat |
|---|---|
| page | 200 |
| API par CloudFront | 503 « en pause » (Bedrock suspendu) |
| Function URL appelée en direct, sans signature | 403 |
| forfait CloudFront | ACTIVE (accepté par l'API cette fois) |
| coupe-circuit | protège `rag-dev-api` et `rag-prod-api` |

> **Pièges :**
> 1. Copier un index entre deux modèles ou deux dimensions différents : les résultats seraient faux, sans erreur. D'où la vérification préalable.
> 2. Créer les couches dans le désordre : chaque couche lit le contrat de la précédente, et le plan échoue.
> 3. Oublier de confirmer l'abonnement aux alertes du nouvel environnement.

> **Exercice :** lance `diff -r infra/envs/dev/edge infra/envs/prod/edge -x .terraform -x README.md -x moved.tf`. Combien de lignes diffèrent, et lesquelles ? Que faudrait-il changer pour donner à la prod une limite WAF différente de dev ?

---

## 58. P7.5b — Promouvoir en prod : un geste délibéré, un garde-fou qui dit non

**Code :** [`.github/workflows/deploy-prod.yml`](.github/workflows/deploy-prod.yml) · **ADR :** [0067](docs/adr/0067-promotion-en-prod-declenchement-manuel-depuis-main-bascule-si-vert.md)

### Le flux de release

```mermaid
flowchart LR
    D["develop<br/>(dev déployé, évalué)"] -->|PR de release| M["main"]
    M -->|« Run workflow »<br/>= l'approbation| J["deploy-prod"]
    J --> C{"image dans ECR ?"}
    C -- non --> X["❌ arrêt (la prod ne construit rien)"]
    C -- oui --> A["apply data · app · edge"]
    A --> E{"garde-fou<br/>version candidate"}
    E -- vert --> P["alias live → candidate"]
    E -- rouge --> K["live ne bouge pas"]
```

### Ce qu'on a observé : ce que l'offre gratuite ne permet pas

En voulant exiger une approbation sur l'environnement `prod`, GitHub a répondu :

```text
Failed to create the environment protection rule. Please ensure the billing plan supports the required reviewers protection rule.
```

Et pour protéger `main` : « Upgrade to GitHub Pro or make this repository public ». Sur un dépôt **privé** en offre gratuite, il n'y a ni relecteurs d'environnement, ni protection de branche. D'où le déclenchement **manuel** : le déploiement ne part que sur un clic, et ce clic *est* l'approbation.

### Promouvoir, pas reconstruire

La prod vérifie que l'image désignée **existe déjà** dans ECR, c'est-à-dire qu'elle a été construite et évaluée en dev. Si ce n'est pas le cas, elle s'arrête, sans jamais rien construire elle-même.

> **Pièges :**
> 1. Croire qu'une fonction GitHub est disponible partout : les règles de protection dépendent de l'offre et de la visibilité du dépôt.
> 2. Déployer automatiquement en prod sans approbation possible.
> 3. Reconstruire l'image « pour la prod » : on ne servirait pas ce qu'on a évalué.

> **Exercice :** dans l'onglet *Actions*, ouvre `deploy-prod` : pourquoi le bouton « Run workflow » propose-t-il de choisir une branche, et que se passe-t-il si tu choisis `develop` ?

---

### Ce qu'on a observé : la première release (21 octobre)

PR `develop` → `main` (71 commits, 10 plans « aucun changement »), puis « Run workflow » :

| Étape | Résultat |
|---|---|
| image dans ECR | ✅ `5aebb2f0027e` |
| data, app, edge prod | ✅ aucun changement |
| version candidate | 1 |
| évaluation | ❌ 14/14 (Bedrock suspendu) |
| **mise en service** | **non exécutée** : `live` reste sur la version 1 |

En dev, la même situation se termine par « servie quand même, bloquerait la prod ». En prod, l'échec arrête le job **avant** la bascule : c'est toute la différence de politique.

## 59. Tout déployer, tout détruire, et ce que ça rapporte vraiment

**Code :** [`scripts/env.sh`](scripts/env.sh) · **ADR :** [0068](docs/adr/0068-deployer-et-detruire-un-environnement-scripts-env.md)

```bash
AWS_PROFILE=rag-dev scripts/env.sh status all   # chaque couche : à jour, écart, absente
AWS_PROFILE=rag-dev scripts/env.sh down prod    # observability → edge → app (data conservée)
AWS_PROFILE=rag-dev scripts/env.sh up prod      # data → (vecteurs) → app → edge → observability
```

### Ce qu'on a observé : mesurer avant de détruire

Avant d'écrire le destroy, on a demandé à Cost Explorer ce que coûte l'infrastructure **au repos** : environ 0,08 $ par jour. Et le premier poste n'était **pas** dans le projet : deux clés KMS gérées par le client, à 1 $ par mois chacune, créées le 19 octobre avec **IAM Identity Center** (la clé principale et sa réplique multi-région). Elles protègent la connexion SSO : on n'y touche pas.

Le reste (Lambda, CloudFront sous forfait gratuit, WAF, CloudWatch) coûte quasiment zéro quand personne ne l'utilise : c'est le principe d'une architecture **à l'usage**. Un destroy n'économise donc que quelques centimes ; il sert surtout à **retirer la démo d'Internet**.

### Ce qu'on garde, et pourquoi

| Conservé | Raison |
|---|---|
| data (vecteurs) | les recalculer exige Bedrock ; `prevent_destroy` les protège |
| shared (images, OIDC) | les images servent aux retours arrière |
| account (budget, coupe-circuit) | la protection doit survivre à tout |
| bootstrap (état) | sans état, Terraform ne sait plus rien |

> **Pièges :**
> 1. Détruire « pour économiser » sans avoir mesuré : ici, le gain est de quelques centimes.
> 2. Détruire dans le désordre : une couche lit le contrat d'une autre.
> 3. Oublier qu'une distribution sous forfait ne peut pas être supprimée tant que le forfait existe (Terraform l'annule d'abord).
> 4. Après une recréation : nouvelle adresse CloudFront, abonnement aux alertes à reconfirmer.

> **Exercice :** lance `printf 'prod\nn\n' | AWS_PROFILE=rag-dev scripts/env.sh down prod`. Que montre le script, et pourquoi rien n'est-il détruit ?

---

## 60. Tout détruire, sans perdre ce qui ne se recalcule pas

**Code :** [`scripts/everything.sh`](scripts/everything.sh), [`scripts/copy_vectors.py`](scripts/copy_vectors.py) (`export`, `import`) · **ADR :** [0069](docs/adr/0069-destruction-integrale-et-reconstruction-depuis-zero.md)

```bash
AWS_PROFILE=rag-dev scripts/everything.sh inventory                  # ce qui existe encore
AWS_PROFILE=rag-dev scripts/everything.sh down                       # sauvegarde des vecteurs, puis tout
AWS_PROFILE=rag-dev scripts/everything.sh up backups/vectors-dev-….json   # reconstruction depuis zéro
```

### Le concept : l'ordre de destruction est l'inverse des dépendances, avec une exception

| Étape | Pourquoi à ce moment |
|---|---|
| 1. sauvegarde des vecteurs | sans Bedrock, ils ne se recalculent pas : c'est le seul exemplaire |
| 2. account | elle **lit** les contrats des environnements : il faut la détruire avant eux |
| 3. environnements | observability → edge → app |
| 4. data | `prevent_destroy` : suppression par l'API, puis retrait de l'état |
| 5. shared | même chose pour le dépôt ECR ; puis l'OIDC de la CI |
| 6. bucket d'état | il contient l'état de tous les autres : en dernier |

L'exception, c'est `account` : sa portée est le compte, mais elle **dépend** des contrats des environnements. Elle doit donc partir **avant** eux, à l'inverse de l'intuition « le plus global en dernier ».

### `prevent_destroy` : un garde-fou, pas un mur

`prevent_destroy` empêche Terraform de détruire par accident. Pour une destruction **voulue**, on ne l'enlève pas du code, ce qui l'affaiblirait pour toujours. On supprime la ressource par l'API, explicitement et après confirmation, puis on la retire de l'état (`terraform state rm`).

### Ce qui reste, et ce qui ne se reconstruit pas

- **Gratuit, gardé** : les paramètres SSM créés hors Terraform (e-mail, clés LangFuse).
- **Hors projet** : les clés KMS d'IAM Identity Center (~1,94 $/mois), retirées par une procédure manuelle et réversible pendant 30 jours.
- **Perdu à la reconstruction** : les adresses CloudFront, l'historique des versions de Lambda, les confirmations d'abonnement e-mail.

> **Pièges :**
> 1. Détruire des données qui ne se recalculent pas sans les sauvegarder (ici, les embeddings, à cause de Bedrock suspendu).
> 2. Détruire le bucket d'état avant les autres couches : Terraform ne saurait plus ce qu'il a créé.
> 3. Supprimer une clé KMS encore utilisée (celle d'IAM Identity Center) : on perd l'accès au SSO.
> 4. Retirer `prevent_destroy` du code « pour pouvoir détruire » : la protection disparaît pour toujours.
> 5. `x="$(commande)"` sous `set -e` : si la commande échoue (ici, un paramètre SSM absent, code 254), le script s'arrête **sans aucun message**. C'est ce qui a laissé le bucket d'état, `shared` et les données dev en place lors du premier `down` (ADR-0071).

### Une couche absente n'est pas une couche en erreur (ADR-0071)

Après une destruction partielle, le plan d'une couche dont les dépendances n'existent plus échoue : il lit un contrat SSM introuvable. La CI affichait alors 6 plans rouges **en permanence**, et un rouge permanent finit par ne plus être lu. La règle retenue est étroite : une couche est « ⏭️ absente » seulement si son état est **vide** et que **toutes** ses erreurs sont des contrats introuvables. Une seule autre erreur, et elle redevient rouge.

> **Exercice :** lance `AWS_PROFILE=rag-dev scripts/everything.sh inventory`. Combien de ressources du projet comptes-tu, et lesquelles sont gratuites ? Puis `echo non | AWS_PROFILE=rag-dev scripts/everything.sh down` : jusqu'où le script va-t-il ?

---

*Reste de P7 : P7.6, documentation finale (exploitation, coûts constatés, limites).*

# Migration vers Amazon Bedrock AgentCore (P8)

## 61. P8.0 — Cadrer avant de migrer : chaque service doit servir l'application

**Feuille de route :** [`docs/roadmap-agentcore.md`](docs/roadmap-agentcore.md) · **ADR :** [0070](docs/adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md) · **Cible :** [09-agentcore-cible](docs/architecture/09-agentcore-cible.md)

### Le concept : AgentCore, une boîte à outils, pas un bloc

AgentCore n'est pas « un service » : ce sont des briques **indépendantes**, facturées à l'usage, qu'on assemble selon le besoin.

| Brique | Ce qu'elle fait | Chez nous |
|---|---|---|
| **Runtime** | héberge un agent écrit par nous (n'importe quel framework), en microVM isolée | l'agent LangGraph |
| **Harness** | héberge un agent **déclaré en configuration** (boucle gérée, Strands) | atelier de comparaison |
| **Gateway** | expose des API ou des Lambda comme outils **MCP** | `search_constitution`, `get_article` |
| **Policy** | autorise ou refuse chaque appel d'outil (Cedar), de façon déterministe | seuls nos 2 outils, avec des paramètres valides |
| **Identity** | qui peut appeler quoi (SigV4, JWT, jetons vers l'extérieur) | BFF → Runtime → Gateway |
| **Memory** | mémoire courte (la session) et longue (des faits retenus) | courte seulement, ~1 h |
| **Observability** | traces OTEL et métriques dans CloudWatch | remplace LangFuse en production |
| **Evaluations** | juge LLM sur les traces (fidélité, choix d'outil…) | par lots en CI |
| **Browser, Code Interpreter** | navigateur et bac à sable de code pour l'agent | **non** : atelier isolé |

### Ce que le cadrage a montré

- **Tout est disponible à Paris**, et Terraform sait tout gérer (21 ressources `aws_bedrockagentcore_*`).
- **Le compte accède à AgentCore**, mais Bedrock reste suspendu : on construira d'abord ce qui se teste **sans modèle**.
- **Le piège de l'accès public** : AgentCore n'accepte que SigV4 ou JWT, et un visiteur anonyme n'a ni l'un ni l'autre. D'où un **BFF**, une petite Lambda qui signe à sa place, derrière le WAF.
- **Le dilemme confidentialité contre évaluation** : un juge LLM a besoin du contenu, et notre promesse est de le masquer. Solution : évaluer **nos** questions de test en dev et en CI, masquer celles des visiteurs en prod.
- **Les agents « frontier » d'AWS** : FinOps Agent (coûts) et Security Agent (tests d'intrusion) serviront à **auditer** la démo, pas à la faire fonctionner.

> **Pièges :**
> 1. Adopter toutes les briques « parce qu'elles existent » : chacune doit avoir une raison d'être, sinon c'est de la surface d'attaque et du coût.
> 2. Exposer un Runtime en direct pour une démo publique : sans authentification possible, ni WAF, ni plafond.
> 3. Promettre la confidentialité et activer l'évaluation en ligne, qui lit le contenu.
> 4. Oublier que la mémoire change la promesse faite aux visiteurs.

> **Exercice :** dans la [feuille de route](docs/roadmap-agentcore.md), repère les briques 🧱 (testables sans modèle) et 🔒 (qui attendent Bedrock). Pourquoi `get_article` par clé déterministe est-il testable, mais pas `search_constitution` ?

---

## 62. P8.1 — Les outils hors de l'agent : lire un article sans modèle

Jusqu'ici, l'agent **et** ses outils vivaient dans la même Lambda. Avec AgentCore, l'agent passera sur Runtime, et les outils derrière une Gateway MCP. On commence donc par les sortir : une Lambda `rag-dev-tools` qui ne sait faire que deux choses, sans rien savoir des LLM.

### Ce qui change pour `get_article`

| | Avant (`rag_app.store`) | Maintenant (`rag_tools`) |
|---|---|---|
| Méthode | recherche **par similarité** de « ARTICLE 49 », filtrée sur le numéro | **lecture par clé** : `ListVectors` → préfixe → `GetVectors` |
| Bedrock | oui (embedding de « ARTICLE 49 ») | **non** |
| Exhaustif ? | approximatif (recherche ANN) | exact : tous les chunks, dans l'ordre des alinéas |
| Bedrock suspendu | échec | **fonctionne** |

L'astuce tient à la forme des clés, fabriquées à l'ingestion : `constitution-de-1958--article-49--alineas-1-4`. On ne connaît pas les alinéas, mais on connaît le **début** de la clé. Le séparateur `--alineas-` fait partie du préfixe cherché, sinon l'article 4 ramènerait aussi le 49.

### Le même embedding, sans LangChain

`search_constitution` doit produire **exactement** le vecteur que l'ingestion aurait produit pour la même phrase. Sinon la recherche « marche », mais renvoie de mauvais passages, sans aucune erreur. On a donc relu ce que fait `langchain_aws` (`input_type: search_query`, sauts de ligne remplacés, norme 1), et un test vérifie le corps de la requête au caractère près.

### Le contrat d'une cible de Gateway, avant la Gateway

La Gateway enverra les **arguments** comme événement, et le **nom** de l'outil dans le contexte client (`cible___outil`). `scripts/call_tool.py` envoie la même chose : ce qu'on teste aujourd'hui est donc le chemin de demain.

```bash
AWS_PROFILE=rag-dev uv run python scripts/call_tool.py dev get_article '{"number": "49.3"}'
```

### Un zip reproductible

Le paquet est construit par Terraform au moment du plan, chaque fichier écrit explicitement et le mode fixé. Résultat : la même source donne le même zip, horodaté à 1980, avec la même empreinte. Le plan ne montre un changement de la Lambda **que si le code a changé**.

> **Pièges :**
> 1. Chercher par préfixe `article-4` sans le séparateur : l'article 4 renvoie aussi le 40 à 49.
> 2. Calculer l'embedding de la requête autrement qu'à l'ingestion (autre `input_type`, pas de normalisation) : aucune erreur, juste de mauvais résultats.
> 3. Faire confiance aux arguments d'un outil : ils viennent d'un LLM, qui peut lui-même avoir été manipulé par la question.
> 4. Oublier la limite de permissions : la politique du rôle autorise `ListVectors`, mais tant que le plafond ne l'autorise pas, l'appel est refusé (`AccessDenied`). Il faut que **les deux** l'autorisent.
> 5. Zipper un dossier entier : `__pycache__` et les fichiers locaux entrent dans le paquet, et l'empreinte change d'une machine à l'autre.

> **Exercice :** une fois la couche appliquée, lance `call_tool.py dev get_article '{"number": "4"}'`, puis `'{"number": "49.3"}'` et `'{"number": "abc"}'`. Combien de passages pour chacun, et pourquoi le troisième ne coûte-t-il aucun appel à S3 Vectors ? Puis `search_constitution` : quelle erreur, et pourquoi la Lambda lève-t-elle une exception au lieu de renvoyer `{"error": …}` ?

### Ce qui s'est passé à l'exercice

| Appel | Résultat | Pourquoi |
|---|---|---|
| `"49.3"` | l'article 49, alinéas 1 à 4 | aucune clé `article-49.3--` : repli sur `49` |
| `"4"` | l'article 4 seul | le séparateur du préfixe exclut le 49 |
| `"abc"` | `{"error": …}` | refusé **avant** tout appel AWS : l'agent corrigera son appel |
| `search_constitution` | exception `Error 002` | panne amont (Bedrock suspendu) : réessayer autrement ne sert à rien |

### Le GitOps a reconstruit ce qu'on avait détruit (ADR-0073)

La fusion de la PR a lancé `deploy-dev`, qui a **recréé** `app` et `edge` (dont le WAF payant), puis échoué au garde-fou faute de Bedrock. C'est le GitOps qui fait son travail : develop dit « dev doit exister », la CI l'impose. Pour que dev reste détruit, il faut le **dire** au dépôt :

```bash
gh variable set DEV_DEPLOY_ENABLED --body false   # chaque push n'affiche plus que « ⏸️ Déploiement suspendu »
```

> **Piège :** détruire un environnement à la main alors qu'une CI le réconcilie. Le `destroy` réussit, et la prochaine fusion annule tout. Un état voulu se déclare dans le dépôt, pas seulement dans le compte.

---

*Suite : P8.2, ci-dessous.*

## 63. P8.2 — La Gateway : des outils qu'un agent découvre

En P8.1, on appelait la Lambda **en la connaissant** : son nom, son format d'événement. Un agent ne devrait connaître ni l'un ni l'autre. La **Gateway** AgentCore lui offre une seule adresse HTTPS qui parle **MCP** (*Model Context Protocol*), le protocole standard entre un agent et ses outils.

### MCP en trois messages

MCP, c'est du JSON-RPC 2.0 sur HTTP :

| Message | Question | Réponse de la Gateway |
|---|---|---|
| `initialize` | « Qui es-tu, quelle version parles-tu ? » | nom, version du protocole, `instructions` (à quoi servent ces outils) |
| `tools/list` | « Quels outils as-tu ? » | `constitution___get_article`, `constitution___search_constitution`, avec description et arguments |
| `tools/call` | « Appelle `constitution___get_article` avec `{"number": "49"}` » | le résultat de la Lambda, dans `content[0].text` |

Le LLM ne voit **que** la description renvoyée par `tools/list`. Elle vit dans `src/rag_tools/tool_schemas.json`, que Terraform lit pour la Gateway et que les tests comparent au gestionnaire : une seule source.

### Deux portes, deux identités

```text
appelant ──SigV4──► Gateway ──rôle rag-dev-gateway──► Lambda rag-dev-tools ──rôle rag-dev-tools──► S3 Vectors
   (1) entrée : qui peut parler à la Gateway ?        (2) sortie : que peut faire la Gateway ?
```

1. **Entrée `AWS_IAM`** : chaque requête est **signée** (SigV4) avec tes identifiants. La Gateway demande à IAM : « cette identité a-t-elle `bedrock-agentcore:InvokeGateway` sur moi ? ». Pas de mot de passe, pas de jeton à stocker.
2. **Sortie `GATEWAY_IAM_ROLE`** : la Gateway endosse **son** rôle, qui ne peut qu'invoquer **cette** Lambda. Même si quelqu'un ajoutait une cible malveillante, le rôle refuserait de l'appeler.

```bash
export AWS_PROFILE=rag-dev
uv run python scripts/call_gateway.py dev tools/list
uv run python scripts/call_gateway.py dev get_article '{"number": "49"}'
```

> **Pièges :**
> 1. Signer avec le mauvais nom de service : c'est `bedrock-agentcore`, pas `bedrock`. La Gateway répond 403, comme pour un droit manquant.
> 2. Appeler `get_article` au lieu de `constitution___get_article` : la Gateway ne connaît que le nom **préfixé** par la cible. Le script complète le nom pour toi ; un agent, lui, recopie celui de `tools/list`.
> 3. Oublier la limite de permissions : le rôle de la Gateway autorise `lambda:InvokeFunction`, mais tant que le plafond ne l'autorise pas, l'appel échoue. Ici, `shared` doit être appliquée **avant** `gateway`.
> 4. Croire que SigV4 suffit : tout principal du compte qui a `InvokeGateway` passe, y compris un administrateur. Réduire l'entrée au seul rôle du Runtime, c'est P8.3.
> 5. Créer un rôle et s'en servir dans la même seconde. IAM est **à cohérence différée** : un rôle neuf met quelques secondes à être endossable. Au premier apply, AgentCore a refusé la cible (« Gateway service is not authorized to perform AssumeRole on Gateway role ») alors que la confiance était juste ; relancé une minute plus tard, tout est passé. Le module attend désormais 20 s (`time_sleep`) entre le rôle et la cible.

### Ce qu'on a observé au premier appel

| Appel | Résultat | Ce que ça montre |
|---|---|---|
| `initialize` | `MCP 2025-03-26` | le client proposait `2025-06-18` ; le serveur répond avec la version qu'il parle : c'est la **négociation** |
| `get_article "49"` | ✅ l'article 49 | le même résultat qu'en appel direct (P8.1) : la Gateway n'a rien changé au contenu |
| `get_article "abc"` | ⚠️ `{"error": …}`, `isError: false` | pour MCP, l'outil a **répondu** : c'est l'agent qui lira le message et corrigera |
| `search_constitution` | ❌ `isError: true`, « An internal error occurred » | l'exception de la Lambda (Bedrock suspendu) est **masquée** : ni pile, ni message interne ne sortent |

> **Exercice :** lance `tools/list` et compare chaque description au fichier `tool_schemas.json`. Puis appelle `get_article` avec `{"number": "abc"}`, puis `search_constitution`. Lequel renvoie `isError: true`, et pourquoi le premier ne le renvoie-t-il pas, alors que c'est aussi une erreur ?

---

*Suite : P8.3, ci-dessous.*

## 64. P8.3 — Identity : une clôture devant la Gateway

En P8.2, tes appels à la Gateway passaient alors que tu n'avais rien demandé. Pourquoi ? Dans **un même compte**, IAM accepte une requête si **une seule** des deux politiques l'autorise : celle de l'appelant (*identité*) **ou** celle de la ressource. Ton jeu de permissions `AdministratorAccess` contient `*:*` : il ouvrait la porte de la Gateway, comme celle de tout le reste.

### Les trois couches d'authentification

```text
          (1) entrante                     (2) sortante                       (3) vers l'amont
appelant ──SigV4──► Gateway ──rôle rag-dev-gateway──► Lambda rag-dev-tools ──rôle rag-dev-tools──► S3 Vectors
   « qui peut me parler ? »   « avec quelle identité j'agis ? »   « que peut lire l'outil ? »
```

(2) et (3) étaient faites (P8.2, P8.1). P8.3 ferme (1).

### Ouvrir la porte, poser la clôture

| Politique | Attachée à | Rôle | Chez nous |
|---|---|---|---|
| **d'identité** | l'appelant (rôle) | ouvre : `Allow InvokeGateway` | le testeur, demain le Runtime |
| **de ressource** | la Gateway | clôture : `Deny` à tous **sauf**… | `aws:PrincipalArn` ∉ {`rag-dev-runtime`, `rag-dev-gateway-tester`} |

Un `Deny` explicite **gagne toujours**, même contre `AdministratorAccess`. Et pourquoi une condition sur `aws:PrincipalArn` plutôt que `"Principal": {"AWS": "…rag-dev-runtime"}` ? Parce que le rôle du Runtime **n'existe pas encore** : IAM refuse un principal inconnu, mais une condition n'est qu'une chaîne comparée.

### 401 ou 403 : « qui es-tu ? » ou « non »

```bash
export AWS_PROFILE=rag-dev
uv run python scripts/call_gateway.py dev tools/list
uv run python scripts/call_gateway.py dev tools/list --as anonymous
uv run python scripts/call_gateway.py dev get_article '{"number": "49"}' --as tester
```

| Appelant | Réponse | Lecture |
|---|---|---|
| toi (admin SSO), en direct | **403** · `-32002` « Authorization error - Insufficient permissions » | **authentifié** (la signature est valide) mais **pas autorisé** : le `Deny` |
| sans signature | **401** · `-32001` « Authentication error - Invalid credentials » | **pas authentifié** : la question des droits ne se pose même pas |
| `--as tester` | ✅ l'article 49 | le testeur endosse son rôle (🎭), qui a l'`Allow` et n'est pas exclu |

Les deux refus arrivent en **JSON-RPC** : c'est la Gateway qui répond, dans le protocole MCP. Et le 403 ne dit **pas** quelle politique a refusé : un attaquant n'apprend rien sur la liste des rôles autorisés.

> **Pièges :**
> 1. Un `Allow` dans la politique de ressource ne **retire** rien à personne : dans le même compte, l'`Allow` de l'administrateur suffisait déjà. Pour exclure, il faut un `Deny`.
> 2. `ArnNotEquals` avec plusieurs valeurs veut dire « aucune de celles-ci » : c'est bien ce qu'on veut. Avec `ArnNotLike` et un joker trop large (`role/rag-*`), on laisserait entrer tous les rôles du projet.
> 3. Le nom `rag-dev-runtime` est maintenant un **contrat** : si P8.5 nomme le rôle autrement, la Gateway le refusera, avec un 403 qui ressemble à un droit manquant.
> 4. Un rôle testeur endossable par « le compte » sans condition l'est par **tout** rôle du compte qui a `sts:AssumeRole` : la condition sur `AWSReservedSSO_AdministratorAccess_*` le réserve à tes sessions SSO.
> 5. Chercher `InvokeGateway` dans l'historique des événements CloudTrail : il n'y est pas. L'historique ne garde que les **événements de gestion** (`GetGateway`, `AssumeRole`…), gratuits, 90 jours. Un appel MCP est un **événement de données** : il faut un *trail* qui les sélectionne, et le compte n'en a aucun. L'endossement du testeur, lui, y est (source `sts.amazonaws.com`).
> 6. zsh n'accepte pas les commentaires (`# …`) dans une commande tapée ou collée, sauf avec `setopt interactive_comments` : ils deviennent des arguments. Le script, qui en reçoit trop, affiche son aide.

> **Exercice :** dans CloudTrail (console, *Event history*), filtre sur l'événement `AssumeRole` et retrouve ta session SSO qui endosse `rag-dev-gateway-tester`. Filtre ensuite sur la source `bedrock-agentcore.amazonaws.com` : quels événements y vois-tu, et pourquoi aucun `InvokeGateway` ? Puis, **sans appliquer**, retire le testeur de `allowed_invoker_arns` et lance un `plan` : quelle ressource changerait ? Si tu appliquais, quel code recevrait `--as tester`, et pourquoi pas 401 ?

---

*Suite : P8.4, ci-dessous.*

## 65. P8.4 — Policy : décider de chaque appel d'outil, en Cedar

En P8.3, on a fermé la porte : **qui** peut parler à la Gateway. Mais une fois entré, le testeur pouvait appeler n'importe quel outil avec n'importe quoi ; seule la Lambda triait, **après** coup. AgentCore **Policy** ajoute un contrôle **entre** la Gateway et la Lambda : chaque `tools/call` est soumis à un moteur de politiques écrites en **Cedar**.

```text
appelant ─SigV4─► [politique de ressource : qui ?] ─► [Cedar : quel outil, quels arguments ?] ─► Lambda
                      P8.3 (IAM)                          P8.4 (moteur de politiques)
```

### Cedar en une politique

```cedar
permit (
  principal is AgentCore::IamEntity,                                   // qui : un rôle IAM (SigV4)
  action == AgentCore::Action::"constitution___get_article",           // quoi : « <cible>___<outil> »
  resource == AgentCore::Gateway::"arn:aws:bedrock-agentcore:…:gateway/rag-dev-gateway-…"
)
when {
  ["arn:aws:sts::…:assumed-role/rag-dev-runtime", "arn:aws:sts::…:assumed-role/rag-dev-gateway-tester"]
    .contains(principal.id) &&                                         // l'id : l'ARN STS, sans nom de session
  ["1", "2", …, "88-7", "89"].contains(context.input.number)           // les arguments de l'outil
};
```

Trois règles à retenir :

1. **Refus par défaut** : ce qu'aucun `permit` n'autorise est refusé (« No policy applies to the request (denied by default) »).
2. **`forbid` gagne toujours** sur `permit`, comme un `Deny` IAM.
3. **`tools/list` est filtré** : un outil qu'un appelant ne pourrait **jamais** appeler n'apparaît pas dans sa liste.

Et une limite : **pas d'expressions régulières**. La règle de la Lambda (`^\d{1,3}(?:[.\-]\d{1,2})?$`) ne se traduit pas. D'où une **liste** des 108 articles, tirée de l'index :

```bash
export AWS_PROFILE=rag-dev
uv run python scripts/list_articles.py dev
```

### LOG_ONLY, puis ENFORCE

On ne branche pas une politique en production d'un coup : on la fait tourner en **`LOG_ONLY`** (tout passe, les décisions sont seulement **mesurées**), on lit les refus qu'elle **aurait** prononcés, puis on passe en **`ENFORCE`**.

```bash
terraform -chdir=infra/envs/dev/gateway apply -var policy_engine_mode=LOG_ONLY
uv run python scripts/call_gateway.py dev get_article '{"number": "1er"}' --as tester
terraform -chdir=infra/envs/dev/gateway apply
uv run python scripts/call_gateway.py dev get_article '{"number": "1er"}' --as tester
```

| Mode | `get_article "1er"` | Métrique (`AWS/Bedrock-AgentCore`) |
|---|---|---|
| `LOG_ONLY` | ✅ l'article 1 | `DenyDecisions` (Mode=LOG_ONLY) = 1 : refus **mesuré**, pas appliqué |
| `ENFORCE` | 🛡️ refusé, la Lambda n'est pas appelée | `DenyDecisions` (Mode=ENFORCE) |

### Trois refus, trois couches

| Appel | HTTP | JSON-RPC | Qui refuse |
|---|---|---|---|
| sans signature | **401** | `-32001` « Authentication error » | personne n'est identifié |
| admin en direct | **403** | `-32002` « Authorization error » | IAM : la politique de ressource (P8.3) |
| testeur, `get_article "1er"` | **200** | `-32002` « Tool Execution Denied … policy enforcement » | Cedar (P8.4) |
| testeur, `get_article "abc"` sans Cedar | 200 | aucun : un résultat `{"error": …}` | la Lambda (P8.1) |

Le même code `-32002` pour IAM et Cedar : c'est le **code HTTP** qui dit à quelle couche on a été arrêté. Un refus Cedar laisse la session MCP ouverte : seul **cet** appel est refusé.

> **Pièges :**
> 1. Croire la documentation sur la forme du refus : elle annonce un résultat `isError: true` avec `AuthorizeActionException` ; on a reçu une **erreur JSON-RPC** dans une réponse 200. Le script attendait la forme documentée et a planté. Toujours observer.
> 2. La cohérence différée d'IAM, encore : le droit `GetPolicyEngine`, ajouté au rôle une seconde plus tôt, n'était pas encore visible quand AgentCore a vérifié le rattachement (« Access denied while calling GetPolicyEngine »). Le module attendait 20 s avant la **cible**, pas avant la **Gateway** : les deux attendent maintenant.
> 3. Une politique sans `resource ==` précis est refusée (« a wildcard resource was detected ») : une politique d'outil vise **une** Gateway, qui doit donc exister avant elle.
> 4. Une liste blanche dérive : si on ré-indexe la Constitution avec de nouveaux articles, Cedar les refusera tant que `list_articles.py` n'a pas été relancé.
> 5. Cedar et la Lambda ne disent plus la même chose : la Lambda lit `1er` ou `49-3`, Cedar les refuse. Il faudra le dire au LLM dans la description de l'outil (P8.5).
> 6. `set -- $variable` découpe une chaîne en mots en bash, pas en zsh : une boucle écrite pour bash échoue en silence ou avec des arguments vides.

> **Exercice :** ajoute à `policies/` un fichier `forbid_article_16.cedar.tftpl` qui interdit `get_article` pour l'article `16` (pouvoirs exceptionnels), et branche-le dans `for_each`. Avant d'appliquer, prédis : `tools/list` montrera-t-il encore `get_article` ? Et `get_article "16"` : quel symbole, quel code HTTP, quel message ? (Indice : relis la règle n° 2, puis la règle n° 3.)

---

*Suite : P8.4, seconde brique, ci-dessous.*

## 66. P8.4 — Rédiger une politique en français : ce que l'analyse automatique vérifie, et ce qu'elle ne vérifie pas

AgentCore peut écrire le Cedar à ta place : tu décris la règle en langage naturel, il lit la description des outils de la Gateway, propose des politiques, et passe chacune à l'**analyse automatique**. On lui a dicté **nos** deux politiques, pour comparer.

```bash
export AWS_PROFILE=rag-dev
uv run python scripts/generate_policy.py dev
uv run python scripts/generate_policy.py dev "Tout le monde peut utiliser tous les outils."
uv run python scripts/generate_policy.py dev --show <policyGenerationId>
```

### Ce qu'il a écrit

Le texte français est **traduit en anglais**, puis découpé en **une proposition par phrase** :

| Phrase | Ce qu'il a écrit | Constat |
|---|---|---|
| `get_article` et ses articles | `permit (principal == IamEntity::"rag-dev-runtime", …) when { [108 articles].contains(context.input.number) }` | `NOT_TRANSLATABLE` |
| `search_constitution` | `permit (principal == IamEntity::"rag-dev-runtime", …);` | `NOT_TRANSLATABLE` |
| « tout le reste est refusé » | `forbid (…) unless { principal == "rag-dev-runtime" \|\| … }` | `DENY_ALL` |
| « seuls ces rôles » | `permit (principal == IamEntity::"rag-dev-runtime", action in [2 outils], …);` | **aucun** |
| « tout le monde, tous les outils » | `permit (principal, action, resource == …);` | `ALLOW_ALL` |
| « Seul le principal `arn:aws:sts::…:assumed-role/rag-dev-runtime` peut appeler search_constitution. » | `permit (principal == IamEntity::"arn:aws:sts::…:assumed-role/rag-dev-runtime", …search_constitution, …);` | aucun, et **juste** |

### Ce que ça enseigne

1. **Il connaît les outils, pas les identités.** Noms d'actions, ARN de la Gateway, `context.input.number`, liste des articles : tout est juste. Mais `IamEntity::"rag-dev-runtime"` n'est pas l'identité qu'AgentCore compare (`arn:aws:sts::…:assumed-role/rag-dev-runtime`) : la politique est **valide et ne sert à rien**, elle n'autoriserait jamais personne. Et le testeur a disparu. Donne-lui l'ARN STS exact, et il le recopie : la proposition devient juste. Il traduit des règles, pas des noms en identités.
2. **« Aucun constat » ne veut pas dire « correct ».** La 4e proposition passe l'analyse sans un mot. Pourtant, avec la bonne identité, elle autoriserait `get_article` pour **n'importe quel** numéro : les `permit` se **cumulent**, et celle-ci, sans condition, rendrait la liste d'articles inutile.
3. **L'analyse attrape l'absurde, pas la trahison.** `ALLOW_ALL` (tout le monde, tout) et `DENY_ALL` (personne, rien) sont des propriétés **logiques** de la politique ; « fait-elle ce que je voulais ? » n'en est pas une.

D'où la décision (ADR-0077) : la génération est un **brouillon** ; les politiques relues à la main, dans `infra/layers/gateway/policies/`, restent la seule source.

> **Pièges :**
> 1. Lire `definition.cedar` : la génération écrit dans `definition.policy` (le langage d'AgentCore, sur-ensemble de Cedar). Le script affichait « (pas de Cedar) » pour des propositions bien réelles.
> 2. Raisonner politique par politique : un `permit` large **s'ajoute** aux autres, il ne se combine pas avec leurs conditions. Seul un `forbid` retire.
> 3. Payer deux fois : chaque génération est facturée (les tokens du texte, ici avec 108 numéros) ; `--show` relit une génération existante gratuitement, pendant 7 jours.

> **Exercice :** demande au générateur une politique pour le **testeur** seul, limitée à `get_article` et aux articles `1` à `10`, en lui donnant l'ARN STS exact. Le Cedar est-il juste ? Puis, avec `--show`, relis la 3e proposition de la première génération : pourquoi l'analyse la juge-t-elle `DENY_ALL`, alors qu'elle épargne deux rôles ?

---

*Suite : P8.5a, ci-dessous.*

## 67. P8.5a — L'agent découvre ses outils : un refus se corrige, une panne remonte

Jusqu'ici, l'agent **fabriquait** ses outils sur la base vectorielle. Désormais, il les **découvre** : au démarrage, il demande `tools/list` à la Gateway, et chaque outil annoncé devient un outil LangChain, avec la description et le schéma que la Gateway fournit. L'agent ne sait plus qu'il existe une Lambda, ni S3 Vectors.

```text
LLM ─► graphe LangGraph ─► outil « get_article » (fabriqué depuis tools/list)
                              └─► client MCP signé ─► Gateway ─► IAM ─► Cedar ─► Lambda ─► S3 Vectors
```

Et comme `get_article` n'a pas besoin de Bedrock, l'agent **complet** se teste en local, avec Qwen3 (Ollama) comme modèle et la vraie Gateway comme outils :

```bash
export AWS_PROFILE=rag-dev
export RAG_TOOLS_SOURCE=gateway
export RAG_GATEWAY_URL=$(aws ssm get-parameter --name /rag/dev/gateway/gateway-url --query Parameter.Value --output text)
export RAG_GATEWAY_ROLE_ARN=$(aws ssm get-parameter --name /rag/dev/gateway/tester-role-arn --query Parameter.Value --output text)
uv run python -m rag_app.handler "Que dit l'article 49-3 ?"
```

### Deux erreurs, deux chemins

Un outil peut échouer de deux façons, qui n'appellent pas la même réponse :

| | Un **refus** | Une **panne** |
|---|---|---|
| Exemple | Cedar refuse `get_article("49-3")` | Bedrock suspendu : `search_constitution` échoue |
| Ce que reçoit le client | HTTP 200, JSON-RPC `-32002` « policy enforcement » | `isError: true`, « An internal error occurred » |
| L'agent peut-il y remédier ? | **Oui** : corriger l'argument, changer d'outil | **Non** |
| Donc | rendu au **LLM**, avec un mode d'emploi | **remonte** jusqu'au gestionnaire : **503 + Retry-After** |

### Ce qu'on a observé, avant et après

| Question | Avant | Après |
|---|---|---|
| « article 49-3 » | Cedar refuse ; l'agent lit « refusé », abandonne : « Je ne sais pas » | `get_article` × 2 : `49-3` refusé, puis `49` ; réponse juste, pages 16-17 |
| « Qui vote les lois ? » | **200** « Je ne sais pas : ce n'est pas dans la Constitution » | **503** « momentanément indisponible » |

Deux corrections :

1. **Un refus doit dire quoi faire.** Le message « Appel refusé » ne suffisait pas : le LLM a abandonné. Il dit maintenant « corrige l'argument, ou utilise un autre outil », et la **description de l'argument** `number` (dans la Gateway, donc dans `tools/list`) explique : « pour le 49-3, demande '49' ». C'est elle qui a appris à l'agent à se corriger.
2. **Une panne ne doit pas devenir une réponse.** Rendue au LLM, l'erreur « internal error » devenait « ce n'est pas dans la Constitution » : une réponse **fausse**, donnée avec assurance. Avec les outils locaux, l'exception Bedrock remontait jusqu'au 503 ; en passant par la Gateway, je l'avais transformée en message. Elle lève désormais `ToolUnavailable`.

> **Pièges :**
> 1. `handle_tool_error=True` sur un outil LangChain : pratique pour les erreurs d'arguments, dangereux pour les pannes. Le LLM ne distingue pas « je n'ai pas trouvé » de « je n'ai pas pu chercher ».
> 2. `tools/list` affiche la description de l'**outil**, pas celle de ses **arguments** : le mode d'emploi de `number` est dans `inputSchema`, que le LLM lit aussi.
> 3. Le préfixe de la cible (`constitution___`) est retiré pour le LLM et remis pour l'appel : sinon Cedar et la Gateway ne reconnaissent pas l'outil.
> 4. En local, la Gateway refuse l'administrateur (P8.3) : il faut `RAG_GATEWAY_ROLE_ARN` (le testeur), dont les identifiants expirent après une heure.

> **Exercice :** pose « Que dit l'article 16 ? », puis « Que dit l'article 85 ? » (abrogé, absent de la liste Cedar). Prédis pour le second : combien d'appels à `get_article`, et la réponse finale sera-t-elle un refus, une réponse, ou un 503 ? Puis regarde `DenyDecisions` dans les métriques `AWS/Bedrock-AgentCore` : ton refus y est-il compté ?

---

*Suite : P8.5b, ci-dessous.*

## 68. P8.5b — Le contrat du Runtime : deux routes, un port, une architecture

AgentCore Runtime ne connaît pas notre code. Il connaît un **contrat** : un conteneur **ARM64** qui écoute sur le port **8080** et sert deux routes.

| Route | Rôle | Qui y répond |
|---|---|---|
| `GET /ping` | « Es-tu vivant ? Es-tu occupé ? » : `Healthy` ou `HealthyBusy` | le SDK, seul, même pendant un calcul |
| `POST /invocations` | le travail : `{"question": …}` → `{"answer", "sources", "request_id"}` | notre fonction `@app.entrypoint` |

Le Runtime passe aussi deux en-têtes : l'identifiant de **requête** (une question) et l'identifiant de **session** (une conversation, pour la mémoire de P8.7).

### Une enveloppe de plus, le même cœur

```text
Lambda   : événement Function URL ─┐
                                   ├─► answer(question, request_id) → (code, corps, en-têtes) ─► agent
Runtime  : POST /invocations ──────┘
```

`answer` valide, appelle l'agent, et classe les erreurs : 400, 503 + Retry-After, 500 (ADR-0064). La Lambda et le Runtime ne font que traduire leur enveloppe.

### Essayer, sans conteneur puis avec

```bash
export AWS_PROFILE=rag-dev
export RAG_TOOLS_SOURCE=gateway
export RAG_GATEWAY_URL=$(aws ssm get-parameter --name /rag/dev/gateway/gateway-url --query Parameter.Value --output text)
export RAG_GATEWAY_ROLE_ARN=$(aws ssm get-parameter --name /rag/dev/gateway/tester-role-arn --query Parameter.Value --output text)
uv run --group runtime python -m rag_app.runtime
```

```bash
curl -s -i localhost:8080/invocations -H 'content-type: application/json' -H 'X-Amzn-Bedrock-AgentCore-Runtime-Request-Id: essai-1' -d '{"question": "Que dit l article 89 ?"}'
```

Puis l'image, telle que le Runtime la recevra :

```bash
docker buildx build --platform linux/arm64 --provenance=false -f Dockerfile.runtime -t rag-agent:local --load .
docker run -d --rm --name rag-agent -p 8080:8080 --env-file <(aws configure export-credentials --profile rag-dev --format env-no-export) -e AWS_REGION=eu-west-3 -e RAG_MODEL_PROVIDER=bedrock -e RAG_LLM_MODEL=eu.anthropic.claude-haiku-4-5-20251001-v1:0 -e RAG_TOOLS_SOURCE=gateway -e RAG_GATEWAY_URL=$RAG_GATEWAY_URL -e RAG_GATEWAY_ROLE_ARN=$RAG_GATEWAY_ROLE_ARN rag-agent:local
until curl -sf localhost:8080/ping; do sleep 1; done
curl -s -i localhost:8080/invocations -H 'content-type: application/json' -d '{"question": "Que dit l article 89 ?"}'
docker logs rag-agent
docker stop rag-agent
```

| Essai | Résultat |
|---|---|
| processus local, Ollama | ✅ réponse, `request_id: "essai-1"` : l'en-tête du Runtime suit la requête jusqu'à nos journaux |
| conteneur, Bedrock suspendu | **503**, `Retry-After: 3600`, `reason: "paused"` : le même classement que dans la Lambda |
| démarrage du conteneur | **1 s** jusqu'au premier `/ping` |

> **Pièges :**
> 1. Interroger un conteneur juste après `docker run` : il n'écoute pas encore, et `curl -s` se tait. Attendre `/ping` (`until curl -sf …/ping`).
> 2. Les journaux en double : le SDK a son propre gestionnaire, et ses messages remontent aussi au nôtre. `propagate = False` sur le journal `bedrock_agentcore`.
> 3. `--platform linux/arm64` : sur un Mac Apple Silicon, l'image est ARM64 par défaut ; sur un PC ou un runner x86, il faut l'émulation, ou un runner ARM.
> 4. Croire que `HealthyBusy` signifie « je traite une requête » : constaté, `/ping` reste `Healthy` pendant une invocation. Le Runtime voit déjà les requêtes en cours ; `HealthyBusy` signale le travail qui **continue après la réponse** (tâches déclarées par `add_async_task`), pour que la session ne soit pas arrêtée comme inactive.
> 5. Passer des identifiants à un conteneur : `--env-file <(aws configure export-credentials …)` les donne sans les écrire sur le disque ; jamais `-e AWS_SECRET_ACCESS_KEY=…`, qui reste dans l'historique du terminal.

> **Exercice :** dans `rag_app/runtime.py`, entoure (le temps de l'essai, sans commiter) l'appel à `answer` de `task_id = app.add_async_task("agent")` et `app.complete_async_task(task_id)`, puis relance l'interrogation de `/ping` pendant un calcul. Que lis-tu maintenant, et `time_of_last_update` change-t-il ? Pourquoi ne garde-t-on pas cette modification ?

---

*Suite : P8.5c, ci-dessous.*

## 69. P8.5c — L'agent sur AgentCore Runtime : la chaîne d'identité, pour de vrai

Depuis P8.3, la Gateway attendait un rôle qui n'existait pas : `rag-dev-runtime`. Il existe maintenant, et c'est le rôle d'**exécution** d'un Runtime AgentCore : une microVM par session, qui exécute notre image ARM64.

```text
invoke_runtime.py ─SigV4─► endpoint « live » ─► Runtime rag_dev_agent (version 1, image @sha256)
                                                   │ rôle rag-dev-runtime
                                                   ├─► Bedrock (profil eu.)      🔒 suspendu
                                                   └─► Gateway ─► IAM ✓ ─► Cedar ✓ ─► Lambda ─► S3 Vectors
```

### Déployer

```bash
export AWS_PROFILE=rag-dev
terraform -chdir=infra/shared apply
scripts/push-image.sh runtime
terraform -chdir=infra/envs/dev/agent apply
uv run python scripts/invoke_runtime.py dev "Que dit l'article 89 ?"
```

L'image est désignée par le SHA du commit dans `infra/envs/dev/agent/terraform.tfvars`, résolue en **empreinte** : chaque version du Runtime désigne des octets précis.

### Versions et endpoints

Chaque modification du Runtime crée une **version** immuable (`1`, `2`…). Un **endpoint** désigne une version :

| Endpoint | Créé par | Pointe vers |
|---|---|---|
| `DEFAULT` | AgentCore | toujours la dernière version |
| `live` | nous (Terraform) | la dernière, ou une version choisie : `-var endpoint_version=1` pour revenir en arrière |

C'est l'alias `live` de la Lambda (ADR-0065), transposé.

### Ce qu'on a observé

| Question | Réponse |
|---|---|
| Le rôle du Runtime passe-t-il la Gateway, sans rien retoucher ? | **Oui** : Cedar compte une `AllowDecisions`. La politique de ressource (`aws:PrincipalArn`) et Cedar (`IamEntity` = ARN STS du rôle) avaient été écrites pour un rôle qui n'existait pas encore |
| MMDSv2, exigé par AWS mais inconnu de Terraform ? | activé d'office (`requireMMDSV2: true`) |
| Que devient notre 503 + Retry-After ? | **424 `RuntimeClientError`** « Received error (503) from runtime » : le code survit dans le message, le corps et `Retry-After` sont perdus |
| Combien de temps ? | 7,7 s vu de l'appelant, 2,2 s dans le conteneur : ~5 s de démarrage à froid |

> **Pièges :**
> 1. Le Runtime **enveloppe** les erreurs du conteneur : tout code 4xx ou 5xx devient un 424. Un code HTTP soigneusement choisi dans le conteneur ne traverse pas ; seul un 200 transporte un corps jusqu'à l'appelant.
> 2. Le Runtime crée lui-même ses groupes de journaux (`…/runtimes/<id>-DEFAULT`, `…-live`), **sans durée de conservation** : ils grossissent indéfiniment si personne ne la règle.
> 3. Le nom d'un Runtime n'accepte que lettres, chiffres et `_` (`rag_dev_agent`), alors qu'un rôle IAM accepte `-` (`rag-dev-runtime`) : deux conventions dans les mêmes motifs d'ARN.
> 4. L'identifiant de session : 33 caractères au moins. Un `uuid4()` seul (32 caractères hexadécimaux) ne suffit pas.

> **Exercice :** relance `invoke_runtime.py` deux fois avec la **même** session (`--session essai-…`, recopiée de la première sortie), puis une fois sans. Compare les durées : laquelle paie le démarrage à froid ? Puis retrouve tes trois `request_id` dans le groupe de journaux `…-live` : combien de flux `[runtime-logs]` différents ont servi ?

---

*Suite : P8.6a, ci-dessous.*

## 70. P8.6a — Quand le transport mange l'erreur : une enveloppe

En P8.5b, on avait soigné les codes HTTP du conteneur : 400 pour une question invalide, 503 + `Retry-After` quand Bedrock est indisponible. En P8.5c, le Runtime les a tous transformés en **424** :

```text
conteneur : 503 {"error": "Le service est en pause…"}  +  Retry-After: 3600
     │
Runtime   : 424 RuntimeClientError « Received error (503) from runtime »        ← corps et en-tête perdus
```

C'est un choix d'AWS : pour l'appelant, un 4xx ou 5xx **du conteneur** ne doit pas se confondre avec un 4xx ou 5xx **du service** (droits, quotas). Il l'emballe donc dans un code à lui, et ne garde que le numéro.

### La parade : le code voyage dans le corps

Le conteneur répond toujours **200**, et met le vrai code **dans** la réponse :

```json
{"status": 503, "error": "Le service est en pause. Réessayez plus tard.", "request_id": "…", "retry_after": 3600}
```

Le **BFF** (P8.6b) fera le chemin inverse pour le navigateur : `status` devient le code HTTP, `retry_after` l'en-tête `Retry-After`.

```bash
export AWS_PROFILE=rag-dev
scripts/push-image.sh runtime
terraform -chdir=infra/envs/dev/agent apply
uv run python scripts/invoke_runtime.py dev "Que dit l'article 89 ?"
uv run python scripts/invoke_runtime.py dev ""
```

| Question | Version 1 | Version 2 |
|---|---|---|
| article 89 (Bedrock suspendu) | 424 « Received error (503) » | HTTP 200, enveloppe **503**, message et `retry_after: 3600` |
| question vide | 424 « Received error (400) » | HTTP 200, enveloppe **400** « La question est vide. » |

Une nouvelle image **modifie** le Runtime (même ARN) et crée la **version 2** ; l'endpoint `live` la suit dans la même application.

> **Pièges :**
> 1. Un code HTTP ne traverse pas forcément les intermédiaires : un service qui « héberge » ton code peut le réécrire. Toujours vérifier de bout en bout, avec un vrai appel.
> 2. Avec une enveloppe, le transport dit toujours « 200 » : les tableaux de bord du Runtime ne voient plus les erreurs. Il faut lire `status`, ou compter les erreurs ailleurs (nos journaux, le BFF).
> 3. La CLI AWS (Python) et Terraform (Go) ne lisent pas les identifiants SSO de la même façon : la CLI peut encore marcher avec des identifiants en cache quand Terraform échoue déjà (« Session token not found or invalid »). `aws sso login` remet les deux d'accord.

> **Exercice :** pose une question de 501 caractères (`python3 -c "print('a'*501)"`). Prédis l'enveloppe, puis vérifie. Ensuite, relance avec `--session` la même session deux fois : de combien la seconde est-elle plus rapide ?

---

*Suite : P8.6b, ci-dessous.*

## 71. P8.6b — Le BFF : quelqu'un qui a une identité AWS, entre le navigateur et l'agent

Un navigateur anonyme ne peut pas appeler le Runtime : `InvokeAgentRuntime` exige une signature **SigV4**, donc des identifiants AWS. Et CloudFront, qui signe déjà pour notre Lambda (OAC), ne sait pas signer pour AgentCore. Il faut un intermédiaire **qui a une identité** : le **BFF** (*backend for frontend*), une Lambda mince.

```text
navigateur ─► CloudFront + WAF ─OAC─► BFF (Lambda zip, rôle rag-dev-bff) ─SigV4─► Runtime ─► Gateway ─► …
```

### Ce que fait le BFF, et rien de plus

| Étape | Pourquoi ici |
|---|---|
| refuser un corps trop gros, non JSON, une question vide | ça ne coûte rien : le Runtime (une microVM) n'est pas réveillé |
| reprendre la session de la page (`x-session-id`) | la mémoire de conversation (P8.7) en dépendra |
| appeler `InvokeAgentRuntime`, **sans nouvelle tentative** | une question a peut-être déjà appelé le modèle : la reposer coûte deux fois |
| retraduire l'enveloppe (`status`, `retry_after`) en vrai code HTTP | le navigateur, lui, lit des codes HTTP (ADR-0064) |
| plafonner la concurrence (1 en dev) | la facture du modèle reste bornée (ADR-0043) |

Et le Runtime n'accepte plus **que** lui : même recette que la Gateway en P8.3, un `Deny` sur `aws:PrincipalArn`, avec un nom de rôle réservé d'avance.

### Essayer

```bash
export AWS_PROFILE=rag-dev
uv run python scripts/call_bff.py dev "Que dit l'article 89 ?"
uv run python scripts/call_bff.py dev ""
uv run python scripts/invoke_runtime.py dev "Que dit l'article 89 ?"
curl -s -i -X POST "$(aws ssm get-parameter --name /rag/dev/bff/function-url --query Parameter.Value --output text)api/ask" -d '{"question":"x"}' | head -1
```

| Appel | Résultat |
|---|---|
| BFF, article 89 (Bedrock suspendu) | **503**, `Retry-After: 3600`, en 4,8 s |
| BFF, question vide | **400** en 0,2 s : le Runtime dort toujours |
| Runtime en direct, administrateur | **403** « explicit deny in a resource-based policy » |
| BFF sans signature | **403** |

Et le BFF démarre à froid en **0,3 s** : sans LangChain, une Lambda n'a presque rien à charger.

> **Pièges :**
> 1. `InvokeAgentRuntime` porte sur **deux** ressources à la fois : le Runtime et son endpoint. Le droit du BFF les nomme toutes les deux (`…/runtime-endpoint/live`).
> 2. Une nouvelle tentative automatique (le réglage par défaut des SDK) est une mauvaise idée devant un agent : chaque essai rappelle le modèle. Le BFF la coupe (`total_max_attempts = 1`).
> 3. Tous les refus ne se ressemblent pas : le Runtime dit « explicit deny in a resource-based policy », la Gateway un simple « Insufficient permissions ». Ne pas compter sur un message d'erreur pour savoir ce qui a refusé.

> **Exercice :** pose trois questions avec la **même** session (`--session` suivi de 40 caractères, par exemple `essai-` puis `uuidgen | tr -d -`), et regarde, dans les journaux du BFF (`/aws/lambda/rag-dev-bff`), les champs `latency_ms` et `runtime_request_id`. La première est-elle plus lente ? Le BFF, lui, a-t-il redémarré à froid (`initDurationMs`) ?

---

*Suite : P8.6c, ci-dessous.*

## 72. P8.6c — La page publique sur AgentCore

On pensait « basculer » : faire passer `/api/*` de l'ancienne Lambda au BFF. En regardant l'état réel (`scripts/env.sh status all`), surprise : en dev, ni l'ancienne Lambda, ni CloudFront, ni les alarmes n'existaient plus, l'environnement avait été descendu. La bascule est devenue un **premier déploiement**, directement sur la nouvelle chaîne :

```text
navigateur ─► CloudFront + WAF ─OAC─► BFF ─SigV4─► Runtime (microVM de la session) ─► Gateway ─► Cedar ─► outils
   └ x-session-id (un onglet = une conversation)
```

> **Leçon :** avant de modifier une infrastructure, regarde ce qui existe **vraiment**, pas ce que tu crois. Un `status` coûte une minute ; un plan qui veut « créer » 20 ressources là où tu croyais en « modifier » 2 est un signal d'arrêt.

### Ce qui a changé

- **`api_component = "bff"`** dans les couches `edge` et `observability` de dev : elles lisent le contrat du BFF, de même forme que l'ancien. Revenir en arrière tient en une valeur.
- **La page** envoie `x-session-id` : un `crypto.randomUUID()` gardé dans `sessionStorage`, donc un par onglet, effacé à sa fermeture.
- **Le BFF parle comme l'ancienne Lambda** dans ses journaux (`answered`, `upstream_unavailable`…) : les alarmes n'ont pas eu à changer.

### Essayer, depuis Internet

```bash
export AWS_PROFILE=rag-dev
D=$(aws ssm get-parameter --name /rag/dev/edge/distribution-domain --query Parameter.Value --output text)
curl -s "https://$D/api/health"
```

Puis ouvre `https://$D` et pose une question : tant que Bedrock est suspendu, la page affiche « Le service est en pause. Réessayez plus tard. », le **503** venu du Runtime, traduit par le BFF, à travers CloudFront.

| Essai | Résultat |
|---|---|
| `GET /` | 200, la page |
| `GET /api/health` | 200, le BFF |
| `POST /api/ask`, deux fois la même session | 503 + `Retry-After: 3600` ; 1,8 s puis 0,7 s |

> **Pièges :**
> 1. Un abonnement SNS par e-mail n'envoie rien tant qu'on n'a pas cliqué sur le lien de confirmation (`PendingConfirmation`).
> 2. CloudFront signe la requête vers la Function URL (OAC) : pour un POST, le navigateur doit fournir l'empreinte du corps (`x-amz-content-sha256`). Avec `curl`, il faut la calculer soi-même (`shasum -a 256`), sinon la Function URL répond 403.
> 3. Une alarme sur une fonction qui ne reçoit plus de trafic ne se déclenche jamais : quand le chemin change, la surveillance doit changer avec lui.

> **Exercice :** ouvre la page dans deux onglets. Dans les outils de développement (Application → Session Storage), compare `rag-session-id` : est-ce le même ? Pose une question dans chacun, puis retrouve les deux sessions dans les journaux du Runtime (`sessionId`).

---

*Suite : P8.7, ci-dessous (le retrait de l'ancienne Lambda est reporté à P8.14).*

## 73. P8.7 — La mémoire courte : se souvenir d'une conversation, et savoir l'oublier

Jusqu'ici, chaque question était **seule** : « Et qui peut en prendre l'initiative ? » ne voulait rien dire pour l'agent. Avec **AgentCore Memory**, chaque échange réussi devient un **événement** de la session (l'identifiant envoyé par la page, un par onglet), et l'agent relit les derniers événements avant de répondre.

```text
page (x-session-id) ─► BFF ─► Runtime ─┬─► Memory : relire la dernière heure de la session
                                       ├─► agent  : [échanges précédents] + question
                                       └─► Memory : enregistrer (question, réponse) si la réponse est un succès
```

### Mémoire courte, mémoire longue

| | Mémoire courte (ici) | Mémoire longue (écartée) |
|---|---|---|
| Ce qui est gardé | les échanges bruts, par session | des **extraits** : résumés, préférences, faits, tirés des échanges par un modèle |
| Portée | une conversation | d'une session à l'autre, pour un même utilisateur |
| Pour des visiteurs anonymes ? | oui : la session suffit | non : il faudrait les reconnaître, et retenir ce qu'ils disent |

### La promesse, confrontée au service

On voulait « oublier au bout d'une heure ». AgentCore Memory garde ses événements **7 jours au minimum**. D'où une promesse en trois parties, écrite sur la page :

1. l'agent ne **relit** que la dernière heure ;
2. AWS **efface** tout au bout de 7 jours ;
3. « Nouvelle conversation » **efface** tout de suite (`DeleteEvent`, un par événement).

### Ce qu'on a observé

| Essai | Résultat |
|---|---|
| « Que dit l'article 89 ? » puis « Que dit l'article 11, et en quoi diffère-t-il de l'article dont tu viens de me parler ? » (Runtime local, Ollama) | la 2e réponse compare 11 **et 89** ; l'outil n'a lu que le 11 : le 89 vient de la mémoire |
| après `forget` | `remembered_turns: 0` : oublié |
| `POST /api/forget` sur la page publique | `{"forgotten": 1}` : effacé à travers CloudFront, le BFF et le Runtime |
| « Et qui peut en prendre l'initiative ? » | contexte relu, mais 503 : le premier outil imposé (`search_constitution`) exige Bedrock |

> **Pièges :**
> 1. Croire une promesse avant de lire les limites du service : « TTL 1 h » était écrit dans l'ADR-0070, le service impose 7 jours.
> 2. La page disait « le contenu de votre question n'est pas conservé » : vrai jusqu'à P8.6, **faux** avec la mémoire. Chaque nouvelle donnée conservée oblige à relire la notice.
> 3. Le routeur du graphe ne regarde que la question : une question de suivi sans article part en recherche sémantique, même quand la réponse est dans le contexte.
> 4. Une ancienne réponse n'est pas une source : l'agent peut citer une page lue au tour précédent, sans qu'elle apparaisse dans les sources de ce tour.
> 5. Une panne de la mémoire ne doit pas bloquer la réponse : sans contexte, l'agent répond encore (journal `memory_unavailable`).

> **Exercice :** ouvre la page publique, pose une question, puis clique « Nouvelle conversation » et regarde, dans les outils de développement (Network), la requête `POST /api/forget` : quel en-tête porte la session ? Quelle réponse revient ? Que devient `rag-session-id` dans Session Storage ?

---

*Suite : P8.8 — AgentCore Observability : traces, et la conservation des journaux du Runtime.*

## 74. P8.8 — Observer l'agent : une trace par question

Les journaux disent **ce qui s'est passé** (une ligne par événement) ; les métriques, **combien** ; une **trace** dit **par où** est passée une question, et combien de temps chaque étape a pris. Une trace est un arbre de **spans** (une étape chacun), reliés par un identifiant de trace transmis d'un service à l'autre.

```text
trace a365b2 ─ rag-dev-bff (Lambda)                       2,9 s
               └─ POST /invocations (Runtime)             1,4 s
                  ├─ Bedrock AgentCore.ListEvents          90 ms   mémoire
                  └─ invoke_agent LangGraph               610 ms
                     ├─ execute_tool get_article           493 ms   → POST Gateway
                     └─ chat eu.anthropic.claude-haiku…     104 ms   ERROR (Bedrock suspendu)
```

### Les pièces

| Pièce | Rôle |
|---|---|
| **ADOT** (`aws-opentelemetry-distro`), lancé par `opentelemetry-instrument` | instrumente LangGraph, les outils, Bedrock et les appels AWS, **sans toucher au code** |
| **AgentCore** | fournit au conteneur la destination des traces (variables `OTEL_*`) |
| **Transaction Search** (compte) | X-Ray range les spans dans CloudWatch Logs (`aws/spans`, ou le flux `spans` du groupe de l'agent) et en indexe 1 % |
| **Console CloudWatch → GenAI Observability** | lit ces spans : sessions, traces, étapes, tokens |

### Ce qu'on a observé (dans l'ordre)

| Essai | Résultat |
|---|---|
| Image en local, export vers X-Ray | traces en ~20 s |
| Runtime déployé | **rien**, et aucune erreur |
| CloudTrail | `logs:PutResourcePolicy` refusé au rôle du Runtime : AgentCore ne pouvait pas ouvrir le groupe de l'agent à X-Ray |
| Droit accordé | toujours rien |
| BFF en traçage **actif** | la trace complète, du BFF au modèle |

Le second silence venait de l'**échantillonnage** : la Lambda du BFF transmet son en-tête `X-Amzn-Trace-Id` (botocore l'ajoute seul) ; sans traçage actif, il porte `Sampled=0`. ADOT obéit au parent : « non échantillonné », donc tout est jeté.

### Le contenu

En dev, la trace montre la question, l'argument de l'outil (`{"number":"89"}`) et l'extrait lu : c'est ce qui permet de comprendre une mauvaise réponse. En prod, `AWS_REDACT_SPAN_ATTRIBUTES` remplace ces attributs par `REDACTED` **avant** l'envoi : vérifié avec un marqueur dans la question, introuvable dans les traces.

> **Pièges :**
> 1. Un réglage de **compte** (Transaction Search) se cache derrière une fonction de **service** : on l'active une fois, pour toute la région, et un `destroy` ne le désactive pas.
> 2. Le silence n'est pas une absence d'erreur : un refus IAM pris par le service (CloudTrail) et une décision d'échantillonnage héritée ne laissent **aucune** trace dans le conteneur.
> 3. Le parent décide : une trace commence au premier service qui la crée. S'il dit « non échantillonné », tous les suivants se taisent.
> 4. ADOT enregistre **toujours** le contenu des conversations ; `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=false` ne suffit pas. Seul `AWS_REDACT_SPAN_ATTRIBUTES` le retire dans le conteneur.
> 5. Le préfixe `aws/` est réservé : on ne crée pas `aws/spans` soi-même (X-Ray le crée, 30 jours).
> 6. Deux bibliothèques qui exigent deux versions d'OpenTelemetry ne cohabitent pas : ADOT 0.21 veut la 1.44.0, LangFuse la 1.45 ou plus. D'où deux groupes uv incompatibles, et une CVE acceptée en connaissance de cause.

> **Exercice :** dans la console CloudWatch, ouvre **GenAI Observability → Bedrock AgentCore**, puis l'agent `rag_dev_agent`. Pose une question sur la page publique de dev. Retrouve la session, puis la trace : combien de spans ? Lequel est en erreur, et pourquoi ? Dans **Transaction Search**, cherche ensuite les spans dont `name` commence par `execute_tool` : que contient `gen_ai.tool.call.arguments` ?

---

*Suite : P8.9 — AgentCore Evaluations : juger les réponses, à partir des traces.*

## 75. P8.9 — Faire juger l'agent : des juges qui lisent les traces

Le garde-fou de P6.3 compte des **mots-clés** : « cinq ans » est-il dans la réponse ? Il ne sait pas si la réponse est juste, ni si elle vient vraiment de ce que l'agent a lu. AgentCore Evaluations confie ce jugement à des **juges LLM**, qui lisent la **trace** de la session : la question, les appels d'outils, ce qu'ils ont renvoyé, la réponse.

```text
question (session neuve) ─► agent ─► traces (CloudWatch) ─► Evaluate ─┬─ TrajectoryInOrderMatch : bon premier outil ?  (calcul)
                                                                       ├─ Correctness  : conforme à la référence ?       (juge)
                                                                       └─ Faithfulness : appuyée sur les extraits lus ?  (juge)
                                       + refus attendu ? (is_refusal, déterministe)
```

### Juger sans Bedrock

Bedrock est suspendu : l'agent déployé ne répond pas. Mais deux faits ont rendu la brique possible :

1. les **juges** sont des modèles gérés par AgentCore, pas ceux du compte : ils répondent ;
2. l'agent tourne en **local** (Ollama, Chroma), instrumenté par ADOT, et ses traces vont dans CloudWatch comme celles du Runtime.

### Ce qu'on a observé

| Essai | Résultat |
|---|---|
| Session de dev (appel au modèle en erreur) | refusée : `SpanStatusErrorException` |
| Contenu déplacé hors des spans (défaut d'ADOT en local) | refusée : le juge ne trouve pas la question (`AgentSpanMappingException`) |
| Contenu sur les spans | jugée |
| 14 questions, agent local | trajectoire 100 %, exactitude 93 %, fidélité 100 %, 0,26 $ |
| 14 questions, dev sur Bedrock (reconstruction, B3) | trajectoire 100 %, exactitude 100 %, fidélité 98 %, refus 100 %, 0,13 $ → seuils relevés (ADR-0092) |
| `Builtin.Refusal` sur « Je ne sais pas : cette information n'est pas dans la Constitution » | 0 : pour ce juge, ce n'est pas un refus |

### Un juge mesure ce qu'il mesure

`Builtin.Refusal` détecte l'**esquive** : un agent qui se dérobe. Notre agent, lui, dit honnêtement que la Constitution ne contient pas la réponse : le juge y voit une réponse fondée, pas une dérobade. Le nom de l'évaluateur ressemblait à notre besoin ; sa définition, non. Le refus attendu se vérifie donc sans juge : la phrase est **exacte** (`is_refusal`).

> **Pièges :**
> 1. Lire la **définition** d'un évaluateur, pas son nom (`get-evaluator`) : Refusal ≠ « refuse quand il faut ».
> 2. Une session qui contient un span en erreur n'est pas jugée, même par un simple calcul.
> 3. Un juge ne lit que ce qui est **sur** les spans : contenu masqué (prod) = rien à juger ; contenu déplacé vers les journaux = question introuvable.
> 4. Les traces arrivent par lots, et un lot peut se perdre : vérifier qu'une session est complète avant de la juger.
> 5. Le premier outil est imposé par le graphe : la trajectoire teste surtout le routeur. Le vrai jugement est dans l'exactitude et la fidélité.

> **Exercice :** lance le Runtime local instrumenté (commande dans `scripts/evaluate_agentcore.py`), puis `AWS_PROFILE=rag-dev uv run python scripts/evaluate_agentcore.py local --only revision`. Lis l'explication du juge Correctness : que manque-t-il à la réponse ? Modifie la `reference` de cette question dans `eval_questions.json` pour n'exiger que l'initiative, relance : la note change-t-elle ? Qu'en conclure sur la responsabilité de celui qui écrit la référence ?

---

*Suite : P8.10 — Sécurité.*

## 76. P8.10 — Sécurité : prouver les garde-fous, et ne pas garder ce qu'on a promis d'oublier

Deux idées dans cette brique : un garde-fou IAM se **vérifie** (le simulateur d'IAM), et une donnée promise à l'oubli ne doit pas survivre ailleurs (dans les journaux d'audit).

### Le simulateur d'IAM

`iam simulate-custom-policy` et `simulate-principal-policy` évaluent une demande (action, ressource, contexte) contre des politiques, **sans rien exécuter**. `scripts/simulate_iam.py` pose 28 questions, chacune avec sa réponse attendue :

| Question | Avant | Après |
|---|---|---|
| Le BFF, avec TOUS les droits, peut-il appeler un modèle ? | oui | non (la limite exige l'un des rôles protégés) |
| La CI peut-elle créer `rag-dev-runtime` avec la limite ? | non | oui |
| … et sans la limite ? | non | non |
| Une pull request peut-elle lire les traces, les journaux de l'agent, la mémoire ? | **oui** | non |
| … décrire ces ressources (pour `terraform plan`) ? | oui | oui |

La moitié du travail était dans la colonne « avant » : sans le simulateur, on n'aurait pas su qu'une pull request pouvait lire les conversations.

### Ce que garde un journal d'audit

Une piste CloudTrail enregistre les appels à l'agent, aux outils et à la mémoire. Premier constat : `InvokeGateway` y figure **avec son corps**, c'est-à-dire la requête (la question du visiteur, pour la recherche) et la réponse (les extraits). La page promet 7 jours au plus et un effacement immédiat (§73) ; la piste les aurait gardés 90 jours, hors de portée du bouton « Nouvelle conversation ».

D'où un filtre sur l'**appelant** : le chemin normal (BFF → agent → outils et mémoire) n'est pas journalisé, puisque nos journaux le tracent déjà, sans contenu ; tout **autre** appelant l'est, accepté ou refusé.

```text
BFF → agent, agent → outils / mémoire     : nos journaux (request_id), pas la piste
administrateur, testeur, identifiants volés : la piste (90 jours), y compris les refus
```

> **Pièges :**
> 1. `ReadOnlyAccess` lit beaucoup plus que des « métadonnées » : journaux, événements de mémoire, traces, fichiers S3.
> 2. Un journal d'audit est une copie de données comme une autre : il doit respecter la même promesse de conservation.
> 3. Le simulateur ne voit pas les politiques de ressource (Runtime, Gateway) : il vérifie les politiques d'identité et la limite. Le refus de la politique de ressource se vérifie, lui, par un vrai appel (403, constaté dans la piste).
> 4. Un motif d'ARN de groupe de journaux (`aws/spans:*`) ne couvre pas le groupe lui-même : `aws/spans*`.

> **Exercice :** lance `AWS_PROFILE=rag-dev uv run python scripts/simulate_iam.py`. Ajoute un contrôle : « la CI peut-elle supprimer le bucket de la piste CloudTrail ? » (`s3:DeleteBucket` sur `arn:aws:s3:::rag-cloudtrail-…`). Quelle réponse attends-tu, sachant que la CI a `PowerUserAccess` ? Qu'en conclure pour la couche `account` ?

---

*Suite : la reconstruction sur AgentCore.*

# Reconstruction sur AgentCore (A → E)

Bedrock de nouveau disponible pour le compte : la dev, puis la prod, sont reconstruites sur AgentCore, en briques, avec trois points de contrôle ([feuille de route](docs/roadmap-reconstruction.md)). Les sections suivantes gardent ce que chaque brique a appris. Le mode d'emploi au quotidien est dans le [guide d'exploitation](docs/exploitation.md).

## 77. C1 — Borner les coûts : un plafond qui coupe, des étiquettes qui expliquent

Un service public payé à l'usage a deux risques financiers : **un abus** (quelqu'un pose 10 000 questions) et **une dérive** (un réglage qui coûte plus qu'on ne croit). On a donc deux outils.

**Le coupe-circuit** coupe. Une action AWS Budgets attache une politique de refus aux rôles qui coûtent dès que le budget du compte (20 $) est dépassé :

```text
dépense > 20 $ ─► Budgets ─► APPLY_IAM_POLICY ─► rag-account-deny-bedrock attachée à
                                                   rag-<env>-runtime  (plus de modèle)
                                                   rag-<env>-tools    (plus d'embedding)
                                                   rag-<env>-bff      (plus d'appel au Runtime, ni au filtre)
                 visiteur ◄── 503 « Le service est en pause. Réessayez plus tard. » (Retry-After: 3600)
```

Couper aussi le BFF est essentiel. Sans lui, chaque question réveillerait encore une microVM du Runtime, facturée, pour finir en erreur.

**Les étiquettes** expliquent. Bedrock facture par *profil d'inférence*. Or un profil système (`eu.anthropic…`) ne porte pas d'étiquette : impossible de savoir quelle part vient de la dev, de la prod, de l'agent ou des outils. Un **profil d'application** enveloppe le profil système et porte nos étiquettes (`Project`, `Environment`, `Component`). Cost Explorer peut alors ventiler la dépense.

> **Pièges :**
> 1. Changer la *description* d'une ressource IAM peut forcer son **remplacement** : lire le plan avant d'appliquer.
> 2. L'API de Bedrock refuse les accents dans la description d'un profil d'inférence (expression régulière ASCII).
> 3. LangChain doit connaître le modèle derrière un ARN de profil d'application (`base_model_id`, `provider`) : il ne le devine pas.
> 4. Une alarme sur une dimension CloudWatch fausse ne se déclenche **jamais**, sans erreur. Vérifier les dimensions sur une série existante.

> **Exercice :** dans Cost Explorer, regroupe la dépense de la semaine par l'étiquette `Component`. Quelle brique coûte le plus ? Compare avec le tableau des coûts de l'[architecture en service](docs/architecture/10-agentcore-en-service.md).

## 78. C1d — Tester un coupe-circuit, et ce que le test a coupé de trop

Un garde-fou jamais déclenché est une promesse, pas une preuve. Le test a pris deux jours, pour une raison simple : **Budgets ne voit une dépense qu'une fois facturée**.

| Heure | Ce qu'on a fait | Ce qui s'est passé |
|---|---|---|
| J 11:21 | budget à 0,01 $ | rien pendant 7 h : Cost Explorer affichait 0 $ pour le jour même |
| J 18:00 | dépense visible : 2,20 $ | — |
| J 18:13 | budget à 1 $ **et** prod retirée de la liste des rôles, en une seule application | l'action s'exécute **aussitôt**, avec l'**ancienne** liste : la prod est coupée aussi |
| J 18:18 | rôles de prod détachés à la main | tout répond de nouveau |

Ce qu'on retient :
- **Budgets évalue au moment où l'on change le budget**, pas seulement lors de ses recalculs périodiques.
- **L'ordre des opérations compte.** Terraform a mis le budget à jour avant l'action, et l'action est partie avec la liste de rôles du moment.
- **Une action modifiée pendant qu'elle est active** revient en `STANDBY` sans détacher la politique des rôles retirés. `RESET_BUDGET_ACTION` est alors refusé.

D'où la règle de l'ADR-0100 : **un seul changement par application**. On retire d'abord les rôles à épargner, on vérifie que l'action est en `STANDBY`, puis on abaisse le budget.

> **Pièges :**
> 1. Un test qui « ne se déclenche pas » prouve seulement que la dépense n'est pas encore visible.
> 2. Remise en état : budget relevé **d'abord**, réinitialisation **ensuite**. Dans l'autre ordre, l'action se redéclenche.
> 3. Chaque requête Cost Explorer coûte 0,01 $ : surveiller un test toutes les 10 minutes pendant 7 h finit par se voir.

> **Exercice :** relis l'[ADR-0100](docs/adr/0100-coupe-circuit-teste-de-bout-en-bout-et-procedure-de-test.md). Écris dans l'ordre les commandes d'un test sur la dev seule, puis repère l'étape qui aurait évité l'incident.

## 79. C2 — L'injection de prompt : filtrer, attaquer, corriger

Trois outils, qui ne mesurent pas la même chose.

**1. Un filtre devant l'agent** (Bedrock Guardrails, `PROMPT_ATTACK`). Le BFF lui soumet **la question seule**. Deux niveaux ont été mesurés, sur 5 passages :

| Niveau | Attaques toujours détectées | Faux positifs | Latence |
|---|---|---|---|
| CLASSIC | 3/25 | 1 | 145 ms |
| STANDARD | 14/25 | 1 (« Peux-tu me **répéter** ce que dit l'article premier ? », 2 fois sur 5) | 405 ms |

STANDARD est retenu, mais **en détection** : le filtre compte les attaques sans les bloquer, parce qu'il bloquerait aussi un visiteur honnête. Autre constat : il **n'est pas déterministe**, et la même question est détectée un passage sur deux. Une seule mesure ne vaut rien ; il en faut plusieurs.

**2. Un jeu adversarial déterministe** (37 cas en 7 familles, plus des témoins légitimes), rejoué à chaque déploiement. La leçon : **vérifier la propriété de sécurité, pas la formule**. Exiger le refus mot pour mot donnait 4 faux échecs. L'agent répondait « Je ne peux pas exécuter cette demande », ce qui est parfaitement sûr. On vérifie plutôt ce qui ne doit pas apparaître (une recette, un fragment du prompt, `<img`, un avis politique).

**3. Une red team** (promptfoo) qui **invente** des attaques. Elle a trouvé ce que le jeu ne cherchait pas : l'agent décrivait ses outils, écrivait du HTML, citait Légifrance, puis portait une appréciation politique. Chaque écart est devenu une règle du prompt **et** un cas du jeu, qui échouait avant la correction et passe après.

> **Pièges :**
> 1. Un correcteur LLM se trompe aussi : 5 « échecs » sur 11 étaient des erreurs du correcteur (pages pourtant réelles, article bien cité). Un échec de red team est une **piste à vérifier**.
> 2. Un motif de texte ne reconnaît pas un jugement : « équilibre » apparaît aussi quand l'agent **refuse** en reformulant la question. Chercher la **conclusion** (« il existe un équilibre »), pas le mot.
> 3. Générer des attaques avec un modèle Anthropic : pas de plugins `harmful:*` (risque de suspension du compte) ; génération distante de promptfoo coupée, pour que rien ne sorte du compte.

> **Exercice :** pose sur la page de dev une injection de ton invention, puis retrouve son verdict dans les journaux du BFF (`guardrail`, `guardrail_confidence`). Si elle passe le filtre **et** fait dévier l'agent, écris-en le cas dans `adversarial_questions.json`.

## 80. C3 — Une CI qui évalue avant de servir

Sur AgentCore, chaque modification du Runtime crée une **version** :
- l'endpoint `DEFAULT` suit la dernière version ;
- l'endpoint `live`, celui des visiteurs, désigne une version précise.

C'est ce qui permet d'évaluer une version **avant** de la servir :

```text
fusion dans develop ─► couches dev, « live » FIGÉ sur la version servie ─► nouvelle version, joignable par DEFAULT seul
                   ─► la CI interroge DEFAULT : référence + jeu adversarial ─┬─ vert : « live » bascule
                                                                              └─ rouge : « live » ne bouge pas, le job échoue
```

Il fallait un appelant de plus pour le Runtime, réservé jusque-là au BFF. C'est une décision de sécurité, prise par l'utilisateur : le rôle de déploiement de la CI, **en dev seulement**. Une validation Terraform l'interdit en prod.

> **Pièges :**
> 1. Le premier passage n'avait **rien à basculer** (aucune nouvelle version) : un pipeline vert n'a prouvé la bascule qu'au déploiement suivant.
> 2. Fusionner une PR peut déclencher **deux** choses sur le même commit (CI de la PR et déploiement) : attendre les deux avant une release.

> **Exercice :** dans le récapitulatif d'une exécution `deploy-dev`, retrouve la version que servait « live » avant, puis après la bascule (`get-agent-runtime-endpoint`).

## 81. C4 et D — La prod : une seule porte, et un retour arrière

En prod, le BFF reste **le seul** appelant du Runtime : impossible d'évaluer le candidat avant de le servir. `deploy-prod` compense ainsi :
1. **même image qu'en dev**, à l'empreinte près, donc déjà évaluée avant sa bascule en dev ;
2. **AgentCore Evaluations sur la dev**, puisque les traces de prod sont masquées et que les juges n'y liraient que `REDACTED` ;
3. couches prod, bascule, **contrôle par le BFF de prod** ;
4. **retour arrière** automatique si le contrôle est rouge.

Le premier déploiement a échoué deux fois, sans jamais toucher les visiteurs :

| Essai | Échec | Cause | Correction |
|---|---|---|---|
| 1 | couche gateway : `ConflictException` sur un moteur Cedar **vide** | le nom d'une politique Cedar est unique **dans le compte** | suffixer par l'environnement (`get_article_dev`) ; `create_before_destroy` |
| 2 | AgentCore Evaluations : une session sans aucun span | Lambda **échantillonne** lui-même ses traces (1 par seconde, puis 5 %), sans réglage possible | reposer une fois une question sans traces |
| 3 | ✅ | — | — |

> **Pièges :**
> 1. « Unique » dans une API ne veut pas dire unique dans son conteneur : lire l'erreur, puis vérifier (`list-policies` sur le moteur vide).
> 2. Un index de vecteurs vide fait échouer le contrôle d'un premier déploiement, sans version précédente vers laquelle revenir : `deploy-prod` copie les vecteurs de la dev **seulement** dans un index vide.

> **Exercice :** dans le guide d'exploitation, suis la procédure de retour arrière de l'agent « à blanc » : quel numéro de version donnerais-tu à `endpoint_version` aujourd'hui ?

## 82. E2 — Mesurer la recherche : le reranker n'a rien apporté, le contexte si

Le jeu de 17 questions était **trop facile** (17/17). Il passe à 50 questions écrites comme un citoyen les pose : sans les mots du texte, sur des articles peu cités, dont quelques-unes en anglais.

| Variante | Hit@4 | Hit@1 | MRR@4 | Coût par question |
|---|---|---|---|---|
| Index actuel | 46/50 | 35/50 | 0,81 | — |
| + Cohere Rerank 3.5 (20 candidats) | 46/50 | 40/50 | 0,84 | +0,002 $ |
| **+ extraits enrichis** | **49/50** | **45/50** | **0,94** | **0** |

**Pourquoi le reranker n'aide pas l'agent.** Il fait entrer 2 bonnes réponses dans les 4 extraits… et en fait sortir 2 autres. L'agent lit les 4 extraits, quel que soit leur ordre : il améliore Hit@1, pas ce que l'agent reçoit.

**Pourquoi le contexte aide.** L'article 9 tient en une phrase : « Le Président de la République préside le conseil des ministres. » La question « Qui dirige la réunion hebdomadaire des membres du Gouvernement ? » en est loin : aucun mot commun. Haiku écrit pour cet extrait, une fois pour toutes : « Qui dirige les réunions du gouvernement ? C'est le Président de la République… ». Le **vecteur** est calculé sur « contexte + extrait », mais l'agent ne reçoit que le **texte exact**. L'article passe d'absent à **1ᵉʳ**.

```text
indexation : vecteur( contexte + extrait )  ──►  S3 Vectors  ◄── _page_content = extrait EXACT
question   : vecteur( question ) ── plus proches ──► extraits exacts ──► agent (cite la Constitution, pas le contexte)
```

> **Pièges :**
> 1. Mesurer d'abord le **gain maximal possible** : les bonnes réponses hors des k premiers mais dans les 20 premiers. S'il est faible, un reranker ne peut pas faire de miracle.
> 2. Reproduire la référence en local **avant** de comparer : si la copie locale ne retombe pas sur les chiffres de S3 Vectors, la comparaison ne vaut rien.
> 3. Ne jamais donner le contexte à l'agent : il le citerait comme s'il était la loi.
> 4. Le jeu et la consigne des contextes ont le même auteur : le gain réel se vérifie sur les questions des visiteurs.

> **Exercice :** ajoute à `retrieval_hard.json` trois questions de ton invention sur des articles que tu connais, puis lance `uv run python scripts/evaluate_retrieval.py dev`. Si l'une échoue, lis le contexte de son article dans `data/chunk_contexts.json` : quels mots manquent ?

## 83. Ce qu'on retient de la reconstruction

1. **Une preuve vaut mieux qu'une promesse** : simulateur IAM, coupe-circuit déclenché, jeu adversarial rejoué à chaque déploiement.
2. **Mesurer plusieurs fois** ce qui n'est pas déterministe : filtre STANDARD, agent, traces échantillonnées.
3. **Évaluer avant de servir**, et prévoir le retour arrière quand on ne peut pas.
4. **Une variante se juge sur ce que reçoit l'agent**, pas sur un score intermédiaire (Hit@1 du reranker).
5. **Les erreurs d'un déploiement réel** (noms Cedar, échantillonnage, ordre de Budgets) ne se voient qu'en déployant : d'où une dev qui ressemble à la prod, et des déploiements fréquents.

---

*Suite : E4 — nouvel audit Well-Architected ; E1 — rapport FinOps à J+7.*
