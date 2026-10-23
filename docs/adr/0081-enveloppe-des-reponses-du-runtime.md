# ADR-0081 — Le Runtime répond toujours 200 : le vrai code dans une enveloppe

| Statut | Date | Phase |
|---|---|---|
| Accepté (remplace en partie ADR-0079 ; précise ADR-0064, ADR-0080) | 2026-10-23 | Migration AgentCore (P8.6a) |

## Contexte

ADR-0079 faisait renvoyer au conteneur le vrai code HTTP (400, 503 + Retry-After, 500), pour que le BFF n'ait qu'à le relayer. Constaté en P8.5c (ADR-0080) : le Runtime transforme **toute** réponse 4xx ou 5xx du conteneur en **`424 RuntimeClientError`** « Received error (NNN) from runtime ». Le code survit dans le texte du message ; le corps (le message destiné au visiteur) et `Retry-After` sont perdus. Confirmé pour un 503 (Bedrock suspendu) et un 400 (question vide).

## Décision

- `rag_app.runtime.invoke` renvoie **toujours HTTP 200**, avec une **enveloppe** : `{"status": <code>, …corps de handler.answer…, "retry_after": <s>}` (`retry_after` seulement pour un 503).
- Le **BFF** (P8.6b) retraduit l'enveloppe en vrai code HTTP et en en-tête `Retry-After` pour le navigateur. Un 424 restant signifierait une panne du conteneur lui-même (exception hors de `answer`, démarrage raté) : le BFF le traitera comme une erreur interne.
- `scripts/invoke_runtime.py` affiche le code de transport et celui de l'enveloppe.
- La Lambda actuelle ne change pas : `handler.answer` reste le cœur commun, seule l'enveloppe du Runtime change.

## Constaté (version 2 du Runtime)

| Question | Avant (version 1) | Après (version 2) |
|---|---|---|
| « Que dit l'article 89 ? » (Bedrock suspendu) | 424 « Received error (503) » | **HTTP 200, enveloppe 503** « Le service est en pause », `retry_after: 3600` |
| question vide | 424 « Received error (400) » | **HTTP 200, enveloppe 400** « La question est vide. » |

Changer d'image a **modifié** le Runtime sur place (même ARN), créé la version 2, et l'endpoint `live` l'a suivie dans la même application.

## Options écartées

| Option | Raison |
|---|---|
| Retrouver le code dans le message du 424 (« Received error (NNN) ») | Dépend du texte d'un message d'AWS, qui peut changer ; perd quand même le message et `Retry-After` |
| Garder le vrai code dans le conteneur, et un message générique par code dans le BFF | Le message adapté (« la question dépasse 500 caractères ») serait perdu |
| Réponse en flux (SSE) avec un événement d'erreur | Plus complexe, sans besoin : la réponse tient en un bloc |

## Conséquences

- + L'erreur arrive entière jusqu'à l'appelant : code, message pour le visiteur, `Retry-After`, `request_id`.
- + Un 424 ne signifie plus qu'une chose : le conteneur lui-même a échoué.
- − Le code HTTP du transport (200) ne dit plus rien : tout appelant du Runtime doit lire `status`. Le seul appelant prévu est le BFF.
- − Les métriques du Runtime compteront ces erreurs comme des succès : le suivi des erreurs passe par nos journaux (`upstream_unavailable`, `bad_request`) et, après la bascule, par les codes du BFF.
