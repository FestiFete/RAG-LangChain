# ADR-0084 — La mémoire courte de la conversation : AgentCore Memory, une heure relue, 7 jours au plus

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0083) | 2026-10-23 | Migration AgentCore (P8.7) |

## Contexte

ADR-0070 prévoyait une mémoire **courte** (« TTL ~1 h »), sans mémoire longue, avec un avertissement sur la page. Constaté dans le fournisseur : une AgentCore Memory garde ses événements **7 jours au moins** (`event_expiry_duration` de 7 à 365). Une expiration d'une heure est impossible au niveau du stockage. Décision du 2026-10-23 : stockage 7 jours, l'agent ne relit que la dernière heure, effacement immédiat à la demande.

## Décision

- **Une Memory par environnement** (`rag_<env>_memory`, couche `agent`), événements expirés au bout de **7 jours**, **sans stratégie** d'extraction (pas de mémoire longue), clé AWS. Contrat : `memory-id`.
- **`rag_app/memory.py`** : un échange réussi (question, réponse) = un événement de la session (`actorId = "visitor"`, `sessionId` = l'identifiant de la page). Avant de répondre, l'agent relit les événements de la session des **60 dernières minutes**, 5 échanges au plus. `forget` efface tous les événements de la session.
- **Runtime** : relit avant de répondre, enregistre seulement une réponse 200, action `{"action": "forget"}` ; **une panne de la mémoire n'empêche jamais de répondre** (journal `memory_unavailable`, réponse sans contexte). Rôle : `CreateEvent`, `ListEvents`, `DeleteEvent` sur **cette** mémoire ; limite : `UseProjectMemories` (`memory/rag_*`).
- **BFF** : `POST /api/forget`, qui exige l'identifiant de session de la page (400 sinon).
- **Page** : une ligne sous le formulaire (« L'assistant se souvient de cette conversation (une heure). Elle est conservée 7 jours au plus. »), le bouton « Nouvelle conversation » (efface, puis nouvelle session), et la notice de confidentialité **corrigée** : elle promettait que le contenu n'était pas conservé et citait LangFuse, qui n'est plus sur ce chemin.

## Constaté

| Essai | Résultat |
|---|---|
| `apply` `agent` | Memory créée ; Runtime **version 3** (`RAG_MEMORY_ID`, droits) |
| Chaîne publique : un échange déposé dans une session, puis `POST /api/forget` sur la page publique avec cette session | `{"forgotten": 1}` ; plus aucun événement : page → CloudFront → BFF → Runtime → Memory |
| `POST /api/forget` sans session | 400 |
| Runtime local (Ollama, Gateway, Memory), « Que dit l'article 89 ? » puis « Que dit l'article 11, et en quoi diffère-t-il de l'article dont tu viens de me parler ? » | 2e réponse : compare 11 **et 89**, alors que l'outil n'a lu que l'article 11 (`remembered_turns: 1`) |
| Même session après `forget` | `remembered_turns: 0` |
| Question de suivi sans article (« Et qui peut en prendre l'initiative ? ») | contexte relu (1 échange), mais 503 : le premier outil imposé est `search_constitution`, qui exige Bedrock |

## Options écartées

| Option | Raison |
|---|---|
| Expiration à 1 h | Impossible : 7 jours au minimum dans AgentCore Memory |
| Effacer par une tâche planifiée toutes les heures | Une Lambda, un planificateur et des droits de suppression de plus, pour un effet que la lecture limitée à une heure obtient déjà côté agent |
| Mémoire longue (stratégies : résumés, préférences) | Retiendrait des informations d'une session à l'autre pour des visiteurs anonymes (ADR-0070) |
| Mémoire dans la microVM (variable du processus) | Perdue à l'arrêt de la session (300 s d'inactivité) et non effaçable à la demande |
| Échouer si la mémoire est indisponible | La mémoire est un confort : sans elle, l'agent répond encore |

## Conséquences

- + L'agent suit une conversation : une question de suivi peut s'appuyer sur la réponse précédente.
- + Le visiteur sait ce qui est gardé, combien de temps, et peut l'effacer.
- + Coût : 1 $ par Go ingéré (12 Kio minimum par événement), soit quelques centimes.
- − Le contenu des questions est désormais **conservé** (7 jours au plus) : c'est la première donnée de visiteur stockée par le projet. La notice le dit.
- − Le premier outil reste imposé d'après la **seule** question : une question de suivi sans article part en recherche, même quand la réponse est dans le contexte.
- − Une réponse précédente sert de contexte sans être une **source** : la seconde réponse a cité une page lue au tour d'avant. Le prompt (« uniquement les résultats des outils ») et la liste des sources sont à revoir avec les évaluations (P8.9).
- − Un échange qui échoue (503) n'est pas enregistré : la conversation reprend au dernier échange réussi.
