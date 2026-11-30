# ADR-0093 — Coupe-circuit étendu au BFF, et anomalies de coût du projet

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0054, ADR-0082, ADR-0087) | 2026-11-30 | Reconstruction (C1a) |

## Contexte

Le coupe-circuit budgétaire (ADR-0054) attache, à 100 % du budget de 20 $, une politique qui interdit Bedrock aux rôles qui appellent un modèle : l'agent (`rag-dev-runtime`) et les outils (`rag-dev-tools`). Deux postes de dépense lui échappaient pourtant :

- **le Runtime AgentCore** : chaque question réveille une microVM, facturée en vCPU et en mémoire (mesuré le 2026-11-30 : environ 0,0014 à 0,0024 $ par session, à 80 % de la mémoire facturée pendant les 300 s d'inactivité), et écrit dans la mémoire de conversation. Avec Bedrock coupé, l'agent répond « en pause », mais il est toujours invoqué ;
- **les coûts du projet hors Bedrock** n'étaient surveillés que par le moniteur d'anomalies AWS par défaut (par service, tout le compte), et les étiquettes posées par les couches (`Project`, `Environment`, `Component`) n'étaient pas actives pour la facturation.

Par ailleurs, le BFF traitait un refus d'accès sur `InvokeAgentRuntime` comme un défaut interne (500), alors que l'agent traite déjà le refus du coupe-circuit comme un service en pause (503).

## Décision

1. **Le coupe-circuit coupe aussi l'appel du Runtime** (décision Q13) : la politique de refus interdit en plus `bedrock-agentcore:InvokeAgentRuntime`, et le rôle du BFF rejoint les rôles protégés. La couche `account` le lit dans le contrat `/<projet>/<env>/bff/role-name` (nouvelle variable `runtime_caller_components`). En dev : `rag-dev-bff`, `rag-dev-runtime`, `rag-dev-tools`.
2. **Le BFF répond 503 « en pause »** sur `AccessDeniedException`, avec `Retry-After: 3600` et l'événement `upstream_unavailable` (raison `paused`), comme l'agent (`rag_app/errors.py`). L'alarme « amont indisponible » se déclenche toujours ; le visiteur ne voit plus d'« erreur interne ».
3. **Étiquettes de répartition des coûts actives** : `Project`, `Environment`, `Component` (`aws_ce_cost_allocation_tag`). Elles ne s'appliquent qu'à partir de leur activation.
4. **Moniteur d'anomalies du projet** (décision Q21) : un moniteur `CUSTOM` sur `Project = rag`, et un abonnement immédiat sur le sujet SNS du budget, à partir d'un impact de **2 $** (10 % du budget mensuel). Le moniteur AWS par défaut reste en place.
5. **Pas d'alias us-east-1** (décision Q15) : Cost Explorer est un service global, et le fournisseur Terraform s'adresse lui-même à son API ; tout est déclaré dans la couche `account`, configurée sur `eu-west-3`.

Le coût de Bedrock ne porte une étiquette qu'à travers des **profils d'inférence d'application** : avec les profils système `eu.*`, le moniteur ne le verrait pas. Ces profils sont l'objet de la brique suivante (C1b, décision Q32).

## Options écartées

| Option | Raison |
|---|---|
| Couper le BFF par une politique distincte, ou par la concurrence réservée à 0 | Une seule politique, une seule action de budget et une seule remise en état restent plus simples. La concurrence réservée à 0 demanderait une Lambda de plus pour l'appliquer |
| Laisser le BFF répondre 500 sur un refus d'accès | Le visiteur verrait « erreur interne » pendant une pause voulue, et l'alarme des erreurs internes se déclencherait à tort |
| Un moniteur par service seulement (celui d'AWS) | Il ne distingue pas le projet du reste du compte, et ne sait rien des environnements |
| Seuil d'anomalie en pourcentage | Sur une dépense de quelques centimes par jour, le moindre écart dépasse 100 % : trop de bruit |

## Conséquences

- + À 100 % du budget, plus rien ne coûte : ni modèle, ni embeddings, ni microVM, ni mémoire de conversation
- + Une dérive des coûts du projet est signalée par e-mail dès 2 $, avant les alertes du budget (50 %, 80 %)
- + Le coût par environnement et par composant devient lisible dans Cost Explorer (hors Bedrock jusqu'à C1b)
- - Un vrai défaut de configuration des droits du BFF apparaîtra comme une pause (503), et non comme une erreur interne : le diagnostic passe par `errorCode` dans les journaux du BFF
- - Le moniteur d'anomalies a besoin de quelques jours d'historique avant de signaler quoi que ce soit

## Références

- ADR-0054 (coupe-circuit), ADR-0082 (BFF), ADR-0087 (rôles protégés), ADR-0090 (couche `account` réappliquée en dernier)
- `infra/modules/budget-guard/main.tf`, `infra/account/main.tf`, `src/rag_bff/handler.py`
