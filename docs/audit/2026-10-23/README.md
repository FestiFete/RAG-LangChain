# Audit Well-Architected et architecture — RAG-LangChain — 2026-10-23

**Score global :** 76/100 (75,7) **Maturité globale :** 4 (Managed) — audit précédent (2026-10-21) : 77/100, maturité 4
**Plafonnement :** aucun : aucun constat Critical
**Mode :** statique (code, IaC, CI, documentation ; pas d'appel AWS par les auditeurs). Commit audité : `3bddbf1d603f` (develop, après P8.10).

Ré-audit **différentiel** après la migration vers Amazon Bedrock AgentCore (P8.1 à P8.10, ADR-0070 à ADR-0087). Chaque pilier indique, pour chacun des constats du 2026-10-21, s'il est corrigé, partiellement corrigé, toujours ouvert ou sans objet, puis ajoute les constats nouveaux.

Contexte pris en compte, sans compter ces choix comme des oublis :
- démo pédagogique sur un seul compte, et Bedrock suspendu ;
- prod sans couches pendant la migration ;
- retrait de l'ancienne Lambda et de LangFuse prévu à P8.14 ;
- test d'intrusion reporté au retour de Bedrock.

## Scores par dimension

| # | Dimension | 2026-10-21 | 2026-10-23 | Maturité | Plus haute sévérité | Constats précédents (corrigés / partiels / ouverts / sans objet) |
|---|---|---|---|---|---|---|
| 1 | Excellence opérationnelle | 68 | **71** | 3 | Medium | 0 / 3 / 5 / 0 |
| 2 | Sécurité (×1,5) | 75¹ | **71** | 3 | Medium | 0 / 3 / 8 / 0 |
| 3 | Fiabilité (×1,3) | 65 | **69** | 3 | Medium | 2 / 5 / 2 / 0 |
| 4 | Efficacité des performances | 76 | **66** | 3 | Medium | 0 / 2 / 3 / 1 |
| 5 | Optimisation des coûts | 89 | **87** | 4 | Medium | 0 / 1 / 4 / 1 |
| 6 | Durabilité | 86 | **81** | 4 | Medium | 1 / 0 / 4 / 1 |
| 7 | Architecture | 81 | **78** | 4 | Medium | 1 / 3 / 3 / 0 |
| 8 | Terraform | 85 | **87** | 4 | High² | 5 / 0 / 4 / 0 |
| 9 | Modularité | 65 | **63** | 3 | Medium | 3 / 2 / 5 / 0 |
| 10 | Découplage | 73¹ | **82** | 4 | Medium | 1 / 5 / 1 / 0 |
| 11 | Scalabilité | 91 | **88** | 4 | Medium | 0 / 2 / 3 / 0 |
| 12 | Maintenabilité | 70 | **70** | 3 | Medium | 1 / 1 / 8 / 0 |

¹ Erreurs de calcul relevées dans l'audit précédent :
- **sécurité** : le score était divisé par 19 au lieu de 20, la somme des poids applicables. Recalculé, il valait 71. Le score est donc stable, et non en recul.
- **découplage** : la division se faisait par 13 au lieu de 12,5. Recalculé, il valait 76. Le progrès réel est de 76 à 82.

Le score global précédent, recalculé, valait environ 76,4 : **le niveau global est stable**. La migration a ajouté beaucoup de composants sans le faire baisser.

² Le seul constat High (TF-F10) est **corrigé** depuis l'audit : PR #41, voir plus bas.

## Constat High

| id | pilier | titre | preuve | état |
|---|---|---|---|---|
| TF-F10 | Terraform | Secrets LangFuse déchiffrés et écrits dans l'état de la couche account | `infra/account/main.tf:14-17` (au commit audité) | **Corrigé (PR #41)** : contrats lus couche par couche, `with_decryption = false` ; appliqué, l'état courant ne mentionne plus LangFuse. Constaté : les 4 clés (dev et prod) figuraient en clair dans l'état ; **6 versions anciennes** de l'état, dans le bucket versionné, les contiennent encore. Par décision du 2026-10-23, ni purge ni révocation : à traiter avec le retrait de LangFuse (P8.14). |

## Ce que la migration a apporté (points forts relevés)

- **Chaque saut est fermé à une identité** :
  - le Runtime n'accepte que le BFF, la Gateway que le Runtime (et le testeur en dev) ;
  - Cedar est en ENFORCE ;
  - chaque rôle est limité à son besoin ;
  - la limite de permissions réserve Bedrock aux rôles protégés par le coupe-circuit (02, 07).
- **Traces de bout en bout**, du BFF au modèle, avec le contenu masqué hors dev (01) ; **évaluations** par les juges AgentCore avec un garde-fou (01, 12).
- **Outils découplés par MCP**, contrat public de l'API conservé, enveloppe du Runtime traduite par le BFF (10).
- **Modules de couche et contrats SSM** factorisés : MOD-F1, MOD-F2 et MOD-F7 sont corrigés (09). TF-F1 à TF-F5 sont corrigés (08).
- Les nouveaux paquets (`rag_tools`, `rag_bff`, `runtime`, `memory`, `gateway`) sont couverts à 82-100 % par les tests, en mesure approchée (12). Les ADR 0070 à 0087 sont fidèles au code (07).

## Constats transverses (dédupliqués)

Plusieurs piliers relèvent la même cause. Chacune est comptée dans un seul pilier, et citée dans les autres.

| Cause | Constats | Proposition |
|---|---|---|
| **Les scripts de cycle de vie n'ont pas suivi AgentCore** : `everything.sh down` bloqué par `prevent_destroy` sur `rag-agent`, et `up` qui ne reconstruit pas l'image de l'agent | REL-F10 (compté), SUS-F8, TF-F14, DEC-F12 | Correctif rapide, avant toute destruction intégrale |
| **Noms de rôles réservés recopiés** dans 5 couches et des scripts : un renommage casserait, sans erreur au plan, les politiques de ressource et les sélecteurs CloudTrail (90 jours de conversations) | DEC-F8 (compté), MOD-F11, TF-F13, ARC-F12 | Une source unique (contrat SSM ou variable partagée), et un contrôle |
| **Rien ne borne le nombre de sessions** : le client choisit la session, et chaque session neuve fait une microVM facturée au moins 300 s, que le coupe-circuit ne coupe pas | SCAL-F6 (compté), COST-F7, PERF-F7 | P8.11 FinOps : surveillance, alarme et plafond des sessions |
| **Pas d'échéance de bout en bout** : le Runtime continue après l'abandon du BFF (25 s) et mémorise une réponse jamais vue | PERF-F1 (compté), ARC-F11, DEC-F1 | Une échéance transmise du BFF au Runtime ; ne pas mémoriser au-delà |
| **Le coupe-circuit ne voit que les rôles présents au dernier `apply`** de la couche account, et le motif de la limite est plus large que sa liste | TF-F11 (compté), COST-F8, SEC-F12 | Restreindre le motif aux rôles existants ou rafraîchir la liste à chaque couche ; condition sur la confiance des rôles |
| **Plafond de 2 exécutions des outils contre des appels parallèles** | PERF-F9 (compté), SCAL-F7 | Aligner le plafond sur le parallélisme du graphe, ou sérialiser |
| **La chaîne servie n'a pas de livraison codifiée** : BFF et Runtime basculent dès l'`apply` ; CI et `env.sh up` visent encore l'ancienne Lambda | ARC-F8 (compté), OPS-F2, OPS-F3, OPS-F9, REL-F4 | P8.14 (réécriture de la CI), en étapes séparées |
| **Contenu des conversations gardé 14 jours dans les traces de dev**, alors que la page promet 7 jours et un effacement | SEC-F13 | Décision : masquer en dev, ou réduire la conservation et corriger l'avis |
| **Documentation d'entrée périmée** (README, `docs/README.md`, vues d'architecture 07-09) | ARC-F1 (compté), MNT-F7 | Mise à jour documentaire |
| **Cœur `answer` logé dans l'adaptateur Lambda** promis au retrait | MOD-F12 (compté), ARC-F9 | L'extraire avant P8.14 |
| **Format de l'index implicite** entre `rag_app` et `rag_tools` | MOD-F13 (compté), MOD-F4, ARC-F10, DEC-F9 | Un module partagé ou un test de contrat |
| **Surveillance limitée au BFF** : rien sur le Runtime, la Gateway, Cedar, les outils ni la mémoire | OPS-F10, REL-F11, OPS-F1 | P8.11 ou P8.14 : alarmes sur les métriques AgentCore |

## Feuille de route

### Gains rapides (effort faible)
1. **Scripts de cycle de vie** (`everything.sh`, `env.sh`) adaptés à AgentCore : dépôt `rag-agent`, image de l'agent, couches (REL-F10).
2. **Plafond des outils** aligné sur le parallélisme (PERF-F9).
3. **Contenu des traces de dev** : trancher entre masquage et conservation de 7 jours ; mettre l'avis de la page en accord (SEC-F13).
4. **Motif de la limite** restreint, et **confiance des rôles** conditionnée (SEC-F12, TF-F11).
5. **Documentation d'entrée** à jour (ARC-F1, MNT-F7) ; Dependabot étendu à la racine `account` (TF-F15).
6. **Date de revue** de la CVE acceptée (02).

### Travail de fond
- **P8.11 FinOps** :
  - borne et surveillance des sessions du Runtime (SCAL-F6, COST-F7) ;
  - attribution des coûts par étiquettes (COST-F1) ;
  - alarmes AgentCore (OPS-F10) ;
  - inventaire des quotas (SCAL-F1).
- **Avant P8.14** : une source unique pour les noms de rôles (DEC-F8), extraction du cœur `answer` (MOD-F12), contrat de l'index (MOD-F13), échéance de bout en bout (PERF-F1).
- **P8.14** :
  - chaîne de livraison du chemin servi, avec une étape candidate avant service (ARC-F8, REL-F4) ;
  - détection de dérive (OPS-F3) ;
  - garde-fou dans la CI ;
  - retrait de l'ancienne Lambda et de LangFuse, avec la purge des versions de l'état qui contiennent les clés (TF-F10).
- **Toujours ouverts depuis le 21 octobre** : analyse statique Python (MNT-F1), compte unique (ARC-F2, SEC-F4), PowerUserAccess du rôle de déploiement (SEC-F1), détection (GuardDuty, Access Analyzer : SEC-F3), objectif de latence (PERF-F2).

## Méthode et limites

- **Organisation :** 12 auditeurs, un par dimension, en parallèle, sur un paquet de contexte commun (`contexte/`) : inventaire, constats précédents, résultats des analyseurs. Chacun suit la grille de son pilier et les règles de notation de l'audit.
- **Analyseurs** (`contexte/`) :
  - checkov : 527 réussis, 0 échec, 108 exceptions justifiées ;
  - tflint : aucun constat ;
  - pip-audit : une CVE, acceptée (ADR-0085) ;
  - pytest : 136 réussis, 1 ignoré.
- **Sans AWS en direct :** le serveur de documentation AWS (MCP) n'était pas disponible. Les critères s'appuient sur les URL de l'audit précédent et sur les ADR. Les faits constatés en direct pendant la migration (ADR, `APPRENTISSAGE.md`) servent de preuves documentaires. TF-F10 a été **vérifié** par l'orchestrateur sur l'état réel, sans afficher aucune valeur.
- **Couverture** de 85 à 95 % selon le pilier ; confiance moyenne, haute pour Terraform et la modularité.
- **Score global** : moyenne pondérée (sécurité ×1,5, fiabilité ×1,3, autres ×1,0) des 12 scores = 75,7. Détail : `summary.json` ; JSON de chaque pilier : `contexte/json/NN.json`.
