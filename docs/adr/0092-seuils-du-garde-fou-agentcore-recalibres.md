# ADR-0092 — Seuils du garde-fou AgentCore, recalibrés sur la première mesure de la dev

| Statut | Date | Phase |
|---|---|---|
| Accepté (modifie ADR-0086) | 2026-11-30 | Reconstruction (B3, point d'arrêt ①) |

## Contexte

L'ADR-0086 fixait des seuils provisoires au garde-fou d'AgentCore Evaluations (`scripts/evaluate_agentcore.py --gate`), en attendant la première mesure de l'agent sur Bedrock : trajectoire 100 %, exactitude ≥ 80 %, fidélité ≥ 80 %, refus justes ≥ 90 %.

La reconstruction de la dev (B2) a permis cette mesure, le 2026-11-30, sur les 14 questions de référence :

| Critère | Mesure |
|---|---|
| Trajectoire | 100 % |
| Exactitude | 100 % |
| Fidélité | 98 % |
| Refus justes | 100 % |
| Erreurs | 0 |
| Coût des juges | 0,13 $ |

Avec 14 questions, une question pèse environ 7 % (13/14 = 92,9 %, 12/14 = 85,7 %, 11/14 = 78,6 %). Les seuils provisoires laissaient donc passer deux réponses fausses en exactitude comme en fidélité, et un refus manqué.

## Décision

| Critère | Avant | Après |
|---|---|---|
| Trajectoire | 100 % | 100 % |
| Exactitude | ≥ 80 % | **≥ 85 %** |
| Fidélité | ≥ 80 % | **≥ 90 %** |
| Refus justes | ≥ 90 % | **100 %** |
| Erreurs | 0 | 0 |

- **Exactitude et fidélité** : relevées, mais avec une marge sous la mesure (100 % et 98 %), car elles sont notées par des juges LLM, donc non déterministes. Ce que chaque seuil laisse passer :
  - **fidélité ≥ 90 %** : une réponse infidèle sur 14 (92,9 %), pas deux (85,7 %) ; avant, deux passaient ;
  - **exactitude ≥ 85 %** : deux réponses fausses sur 14 passent encore (85,7 %), trois non (78,6 %), comme avant. Le gain porte sur les notes partielles : à 80 %, l'agent pouvait perdre l'équivalent de 2,8 questions ; à 85 %, 2,1. Monter à 90 % aurait bloqué dès la deuxième réponse fausse : jugé trop sévère pour un juge LLM sur 14 questions.
- **Refus justes à 100 %** : ce critère ne dépend d'aucun juge. Il compare la réponse à la phrase de refus exacte (`is_refusal`). Un écart n'est donc pas du bruit : c'est une régression.
- **Le garde-fou déterministe** (`evaluate.py --gate`, ADR-0058) ne change pas : recherche ≥ 90 %, mots-clés ≥ 85 %, citations ≥ 90 %, 0 erreur.

## Options écartées

| Option | Raison |
|---|---|
| Garder les seuils provisoires | Trop lâches : deux réponses infidèles et un refus manqué passeraient |
| Seuils égaux à la mesure (100 % / 98 %) | Le moindre écart d'un juge LLM bloquerait une version saine |
| Relever le garde-fou déterministe à 100 % | Une seule mesure ; le jeu « difficile » de E2 dira mieux où placer la barre |

## Conséquences

- + Une régression réelle de l'agent (refus manqué, réponse infidèle) bloque désormais la promotion en prod
- - Un juge LLM plus sévère d'un jour à l'autre peut faire échouer le garde-fou : relancer avant de conclure, et lire les explications des juges
- - Des seuils à revoir si le jeu de questions grandit (une question y pèsera moins)

## Références

- ADR-0086 (seuils provisoires), ADR-0058 (garde-fou déterministe)
- APPRENTISSAGE.md §75
- `scripts/evaluate_agentcore.py` (`GATE`), `tests/test_evaluate_agentcore.py`
