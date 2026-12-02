# ADR-0101 — Recherche : extraits enrichis adoptés, reranker écarté

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0023, ADR-0037, ADR-0097 ; tranche Q22) | 2026-12-02 | Reconstruction (E2) |

## Contexte

La décision Q22 prévoyait un banc de la recherche après la mise en prod. Il devait comparer l'index actuel, l'ajout de contexte aux extraits, un découpage plus fin et un reranker à Francfort ; l'adoption d'un reranker demandait l'accord de l'utilisateur. Le jeu de 17 questions du harness (ADR-0097) était trop facile : Hit@4 17/17, et aucune question qu'un reranker pourrait rattraper.

**Le banc** (`retrieval_hard.json`, porté à 50 questions) contient des paraphrases sans les mots du texte, des articles peu cités et des questions en anglais. Les mesures du 2026-12-02 portent sur la dev, avec Cohere Embed v4 et k = 4 :

| Variante | Hit@4 | Hit@1 | MRR@4 | Coût par question |
|---|---|---|---|---|
| Index actuel | 46/50 | 35/50 | 0,81 | — |
| + Cohere Rerank 3.5 sur 20 (Francfort) | 46/50 | 40/50 | 0,84 | +0,002 $, un appel inter-régions |
| **+ extraits enrichis** | **49/50** | **45/50** | **0,94** | **0** (payé à l'indexation) |

Ce que révèlent ces mesures :
- **Le reranker** fait entrer 2 questions dans les 4 extraits (`pouvoir-reglementaire`, `domaine-loi`) et en fait sortir 2 autres (`politique-nation`, `lois-organiques`). L'agent lit les 4 extraits : son gain réel est nul.
- **Les extraits enrichis** gagnent 3 questions et n'en perdent aucune. Le cas typique est l'article 9, une phrase (« Le Président de la République préside le conseil des ministres »), absent des 20 premiers pour « Qui dirige la réunion hebdomadaire des membres du Gouvernement ? ». Avec le contexte écrit par Haiku (« Qui dirige les réunions du gouvernement ? C'est le Président de la République… »), il passe 1ᵉʳ.
- **Le découpage plus fin** n'a pas été mesuré. Les échecs viennent d'extraits **trop courts** ou d'un vocabulaire éloigné, pas d'extraits trop longs.

## Décision

**Extraits enrichis** (contextual retrieval), adoptés par l'utilisateur le 2026-12-02 :
1. **`python -m rag_app.contexts`** fait écrire par le LLM (Haiku, température 0) une ou deux phrases par extrait, « avec les mots courants qu'un citoyen emploierait », sans numéro d'article. Les contextes sont **versionnés** dans `data/chunk_contexts.json`, triés par identifiant de vecteur. On les relit en PR, et seuls les contextes manquants sont générés.
2. **`rag_app.ingest`**, avec `RAG_CHUNK_CONTEXTS`, calcule le vecteur de **« contexte + extrait »** et stocke le **texte exact** dans `_page_content`. La Lambda d'outils ne renvoie que ce champ : **l'agent ne lit jamais le contexte**, et ses citations restent celles de la Constitution.
3. **Un contexte manquant arrête l'ingestion** avant toute écriture, pour ne jamais mélanger des vecteurs enrichis et non enrichis. Chroma (local) refuse l'option, parce qu'il stockerait le texte enrichi.
4. **Réindexation** :
   - la dev a été réindexée le 2026-12-02 (146 vecteurs, mêmes clés, mise à jour en place) ;
   - la prod le sera par `scripts/copy_vectors.py dev prod`, à la release, avec l'accord de l'utilisateur. `deploy-prod` ne recopie que dans un index vide.

**Reranker écarté** : aucun gain sur ce que reçoit l'agent, pour un coût et une latence de plus à chaque question. `evaluate_retrieval.py --rerank` permet de le remesurer si le corpus change.

## Options écartées

| Option | Raison |
|---|---|
| Cohere Rerank 3.5 (Francfort) | Hit@4 inchangé (2 gagnées, 2 perdues) ; +0,002 $ et un appel inter-régions par question |
| Amazon Rerank 1.0 | Non mesuré : le meilleur reranker disponible n'apporte déjà rien sur Hit@4 |
| Découpage plus fin | Les échecs viennent d'extraits trop courts, pas trop longs |
| Contexte généré à chaque réindexation | Non reproductible et non relu ; les contextes versionnés rendent l'index déterministe |
| Donner le contexte à l'agent | Il le lirait comme du texte de loi ; le contexte n'est qu'une aide à la recherche |
| Plus d'extraits (k = 6 ou 8) | Le bon article des échecs était 7ᵉ, 11ᵉ, 18ᵉ ou absent : k = 8 n'en rattrapait qu'un, pour plus de tokens à chaque question |

## Conséquences

- \+ Hit@4 de 92 % à **98 %** et Hit@1 de 70 % à **90 %** sur le jeu difficile, **sans aucun coût par question**.
- \+ Les portes de qualité restent vertes après réindexation : référence, jeu adversarial, AgentCore Evaluations.
- \- Un extrait nouveau ou modifié exige son contexte avant l'ingestion (`python -m rag_app.contexts`, environ 0,001 $ par extrait).
- \- Le jeu de 50 questions a été écrit par l'agent de code, qui a aussi écrit la consigne des contextes. La consigne est générique, mais le gain réel sur les questions des visiteurs reste à observer dans les traces.
- \- `etat-siege` reste hors des 4 premiers : la question décrit ce que le texte ne définit pas. Aucune variante ne la rattrape sans connaissance extérieure.

## Références

- ADR-0023 (S3 Vectors), ADR-0037 (Cohere Embed v4), ADR-0066 et ADR-0069 (copie des vecteurs), ADR-0097 (`evaluate_retrieval.py`)
- `retrieval_hard.json`, `scripts/evaluate_retrieval.py --rerank`, `scripts/bench_contextual.py`, `src/rag_app/contexts.py`, `data/chunk_contexts.json`
- [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval) (Anthropic, 2024)
