# ADR-0064 — Robustesse de l'API : délais bornés, 503 classés, index protégé

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0039, ADR-0055) | 2026-10-21 | Production (P7.3) |

## Contexte

L'audit (P7.0) a relevé les mêmes défauts dans quatre dimensions (thèmes A, B et I, constats MNT-F3 et REL-F3) :

- les appels à Bedrock et S3 Vectors gardaient les **valeurs par défaut de botocore** : 60 s de lecture et des nouvelles tentatives en mode « legacy ». C'est plus que les 30 s de la Lambda, avec **une seule exécution réservée** en dev ;
- toute panne d'un service amont donnait un **500 générique**. Le visiteur ne pouvait pas savoir s'il devait réessayer, et l'exploitant ne distinguait pas une limitation de Bedrock d'un défaut du code ;
- `ValueError` servait **à la fois** aux erreurs du visiteur et aux erreurs de configuration. Une variable manquante (`RAG_S3_VECTOR_BUCKET…`) sortait en **400, avec son message interne** ;
- l'envoi des traces LangFuse (`flush()`) n'était **pas protégé** : une exception aurait transformé une réponse réussie en erreur ;
- changer de modèle ou de dimension **remplaçait l'index** S3 Vectors, qui renaissait vide.

## Décision

- **Délais et nouvelles tentatives explicites** pour tous les clients AWS (`providers.aws_client_config`) : connexion 3 s, lecture 10 s, mode `standard` (attente exponentielle avec gigue), 2 tentatives au plus. Les valeurs sont réglables (`RAG_AWS_*`).
- **Classement des erreurs** (`rag_app/errors.py`) :

  | Erreur | Réponse |
  |---|---|
  | `BadRequest` (requête du visiteur) | 400, avec son message |
  | Limitation (`Throttling…`) | 503, `Retry-After: 60` |
  | Service indisponible (`ServiceUnavailable`, `ModelTimeout`…) | 503, `Retry-After: 30` |
  | Accès refusé (coupe-circuit, suspension « Error 002 ») | 503, « en pause », `Retry-After: 3600` |
  | Délai dépassé | 503, `Retry-After: 10` |
  | Tout le reste, configuration comprise | 500, détail dans les journaux seulement |

  La cause est retrouvée même si LangChain enveloppe l'erreur du SDK.
- **Journal `upstream_unavailable`** (champs `reason`, `errorCode`), avec sa métrique et son alarme dédiées : un 503 ne passe plus par `internal_error`, et **l'alerte n'est pas perdue**.
- **`flush()` protégé** (`tracing_flush_failed` en avertissement) et délai du client LangFuse à 2 s.
- **`prevent_destroy`** sur l'index S3 Vectors et sur le dépôt ECR. Une migration d'index se fera par un nouvel index, alimenté puis désigné dans le contrat.
- La page affiche le message du serveur pour un 503, comme pour un 400.

## Options écartées

| Option | Raison |
|---|---|
| Disjoncteur en mémoire (après N échecs, 503 immédiat) | Utile surtout à fort trafic ; avec 1 exécution réservée et des délais bornés, le gain est faible. À revoir avec la prod |
| Budget de temps global par requête (`get_remaining_time_in_millis`) | LangGraph ne propage pas d'échéance par appel ; les délais par appel bornent déjà le pire cas |
| Mode dégradé (article exact sans LLM, réponses pré-calculées) | Une fonctionnalité de plus ; reporté (constat REL-F1, alternative) |
| 429 pour la limitation de Bedrock | Le 429 est déjà celui du WAF et de la réservation (côté visiteur) ; 503 désigne un service amont |

## Conséquences

- + 63 tests (13 nouveaux) : chaque cause → la bonne réponse ; configuration invalide → 500 sans fuite ; `flush()` en échec → réponse 200 quand même. Contre-épreuve : avec l'ancien `except ValueError`, le test de configuration échoue.
- + `plan -destroy` de la couche data : `Error: Instance cannot be destroyed`.
- + Pire cas d'un appel amont : (3 + 10) s × 2 tentatives, au lieu de 60 s × plusieurs.
- - Plusieurs appels lents successifs peuvent encore dépasser les 30 s de la Lambda : le délai par appel borne chaque appel, pas leur somme.
- - Une nouvelle alarme (`upstream-unavailable`), à relier au runbook (P7.6).

## Références

- docs/audit/2026-10-21 (REL-F1, REL-F2, REL-F3, REL-F8, PERF-F1, DEC-F1, DEC-F2, MNT-F3, TF-F5) ; APPRENTISSAGE.md §55 ; [modes de nouvelles tentatives](https://docs.aws.amazon.com/boto3/latest/guide/retries.html)
