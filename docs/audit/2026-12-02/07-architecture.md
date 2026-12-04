# Architecture — Audit

**Score précédent (2026-10-23) :** 78/100 → **actuel :** 87/100

**Score :** 87/100  **Maturité :** 4 (Managed)  **Couverture :** 90 %  **Confiance :** high
**Applicable :** oui

## Charte et périmètre

Cette dimension juge la conception d'ensemble : adéquation du style architectural au problème, frontières et responsabilités des composants, flux et propriété des données, modes d'intégration, cohérence entre frontières, placement de l'état, préoccupations transverses, documentation (C4/ADR) et sa fidélité au code, sobriété, domaines de défaillance, cohérence technologique et extensibilité.

Hors périmètre (renvois) : granularité interne des modules → **Modularité (09)** ; mécanique de couplage → **Découplage (10)** ; tenue en charge → **Scalabilité (11)** ; détails sécurité / fiabilité → **02 / 03** ; conventions Terraform → **08** ; pipeline et exploitation → **01**.

Ré-audit différentiel au commit `3e78d33d5f74` (`develop` + documentation E3), après la reconstruction A → E. Cible : la décomposition AgentCore désormais seule servie, en dev et en prod (BFF, Runtime, Gateway + Cedar, Lambda d'outils, Memory), le cœur `rag_app.service`, les chaînes `deploy-dev` / `deploy-prod`, les ADR-0089 à ADR-0101, `CLAUDE.md`, `docs/architecture/10-agentcore-en-service.md`, et la cohérence de cette documentation avec le code, l'IaC et le déployé.

Mode : statique + AWS en lecture seule (profil `rag-dev`, eu-west-3 ; appels `describe*`/`list*`/`get*` faits le 2026-12-02, complétés par l'instantané `contexte/aws/`).

Contexte respecté (non compté comme oubli) : démo publique, compte unique voulu, budget 20 $/mois, un seul mainteneur, région unique (ADR-0030), filtre d'attaques en détection (ADR-0096), second appelant du Runtime en dev seulement (ADR-0098), `account`/`shared`/`bootstrap` appliqués à la main (ADR-0097).

Référentiels : AWS Architecture Center et Serverless Lens (API synchrone, origine privée derrière CDN, BFF), modèle C4, ADR (Nygard/MADR), architecture évolutive, déploiement bleu/vert et « candidat avant bascule », 12-factor, MCP.

## Différentiel avec le 2026-10-23

| id | sévérité | titre | statut | preuve actuelle |
|----|----------|-------|--------|-----------------|
| ARC-F8 | Medium | Transition : l'architecture servie sans chaîne de livraison, P8.14 en *big bang* | **Corrigé** | `deploy-dev` sur la chaîne servie, image `Dockerfile.runtime`, `live` figé, candidat évalué par `DEFAULT`, puis bascule : `.github/workflows/deploy-dev.yml:4-9`, `:135-169`, `:171-241` (ADR-0098). `deploy-prod` promeut l'image servie en dev, contrôle et retour arrière : `.github/workflows/deploy-prod.yml:53-75`, `:137-152` (ADR-0099). Ancienne Lambda et LangFuse retirés (ADR-0089) : plus de couche `app` (`infra/layers/`, `infra/envs/*/`), `env.sh` dans l'ordre servi (`CLAUDE.md`, « Terraform ») |
| ARC-F1 | Medium → Low | La documentation d'architecture ne décrit plus le système livré | **Partiellement corrigé** | Vue en service exacte et vérifiée contre AWS : `docs/architecture/10-agentcore-en-service.md:1-89` ; statuts 07 et 09 remis à jour (`docs/architecture/README.md:13`, `:15`) ; `README.md:16-30`. Reste : `docs/architecture/08-application-rag-app.md:3`, `:19`, `:61` (toujours le gestionnaire Lambda, statut « Réalisé (P1) », `README.md:14` de `docs/architecture`) ; index des ADR : ADR-0024 et ADR-0055 « Accepté » (`docs/adr/README.md:32`, `:63`) alors qu'ADR-0089 les remplace (`docs/adr/0089-…md:5`), ADR-0039 « Accepté » (`:47`) ; `src/rag_app/__init__.py:6-11` omet `service`, `runtime`, `gateway`, `memory`, `errors`, `contexts` |
| ARC-F2 | Medium → Low | Un seul compte, domaine de défaillance commun | **Partiellement corrigé** | Coupe-circuit appliqué aux 6 rôles des deux environnements, BFF compris : `budgets describe-budget-actions-for-budget rag-account-monthly` → `APPLY_IAM_POLICY`, `STANDBY`, rôles `rag-{dev,prod}-{runtime,tools,bff}` ; `infra/account/main.tf:11-29`, `infra/account/variables.tf:30-40`. Reste : compte unique (choix assumé) ; la protection d'un environnement neuf dépend d'une réapplication manuelle d'`account` (`.github/workflows/deploy-prod.yml:13-14`, `:170-173`) et le contrôle n'est qu'un `check` non bloquant (`infra/account/main.tf:33-41`) |
| ARC-F3 | Low | Contenu de l'index hors pipeline, sans version | **Partiellement corrigé (inchangé)** | Copie dev → prod codifiée, sans Bedrock, si l'index est vide : `.github/workflows/deploy-prod.yml:100-114`. Reste : nom d'index littéral (`infra/layers/data/main.tf:12`) ; l'ingestion prend le modèle dans l'environnement de l'opérateur et ne contrôle que la dimension (`src/rag_app/ingest.py:5-6`, `:52-56`), alors que le contrat publie `embedding-model` (`infra/layers/data/main.tf:32`) |
| ARC-F4 | Low | Le garde-fou déterministe reste dans le laboratoire | **Toujours ouvert** (désormais exécuté) | La porte de dev et le contrôle de prod passent par `evaluate.py deployed --gate` (`.github/workflows/deploy-dev.yml:196`, `deploy-prod.yml:146`), qui importe `config` du laboratoire (`evaluate.py:26`) et `call_api.py` (racine, `evaluate.py:127`) ; la CI installe tous les groupes, `lab` compris (`uv sync --frozen`, `deploy-dev.yml:189`, `pyproject.toml:43`) |
| ARC-F5 | Low | La porte valide l'origine et non le chemin public | **Toujours ouvert** | Portes par la Function URL signée (`scripts/evaluate_adversarial.py:72-77`, `evaluate.py:118-129`) ou par `DEFAULT` ; `scripts/env.sh:173` affiche le domaine CloudFront sans le sonder ; aucun appel `/api/health` par CloudFront dans `.github/workflows/` |
| ARC-F6 | Low | LangFuse sur le chemin critique | **Sans objet** (corrigé le 2026-10-23, LangFuse retiré) | `infra/layers/agent/main.tf:126` ; `infra/shared/main.tf:165` ; `pyproject.toml:22-30` (groupe `lab` seulement) |
| ARC-F7 | Info | Autorisations d'invocation du BFF gérées par la couche edge | **Toujours ouvert** | `infra/modules/frontend/main.tf:219-236` ; aucune mention dans `infra/layers/bff/README.md` ni `infra/layers/edge/README.md` |
| ARC-F9 | Low | Le cœur partagé vit dans le module de la Lambda promise au retrait | **Corrigé** | `src/rag_app/service.py:1-8` (cœur sorti avant le retrait, ADR-0089), `src/rag_app/runtime.py:32` importe `rag_app.service` ; plus de `handler.py` ni de traçage LangFuse dans `src/rag_app/` |
| ARC-F10 | Low | Format de l'index : contrat implicite entre `rag_app` et `rag_tools` | **Toujours ouvert** | `src/rag_tools/tools.py:16-24`, `:31-34` (préfixe, normalisation et sur-échantillonnage recopiés) ; `tests/test_store.py:24-28` teste `vector_id` seul ; aucun test ne relie `vector_id` au préfixe lu par `rag_tools`. Le champ `_page_content` écrit par `src/rag_app/ingest.py:82-83` s'ajoute au contrat implicite |
| ARC-F11 | Low | Pas d'échéance de bout en bout ; le Runtime mémorise après l'abandon du BFF | **Toujours ouvert** | `src/rag_bff/handler.py:58` (lecture 25 s, `infra/modules/bff/main.tf:125`) ; `src/rag_app/config.py:73` (10 étapes) ; `src/rag_app/runtime.py:75-80` (`remember` sans échéance) ; aucune `deadline` dans `src/` |
| ARC-F12 | Info | Noms de rôles réservés recopiés dans plusieurs couches | **Partiellement corrigé** | `account` lit désormais les rôles dans les contrats (`infra/account/main.tf:16-29`). Reste : `infra/layers/gateway/main.tf:10`, `infra/layers/agent/main.tf:107`, `:122`, `infra/layers/bff/main.tf:45` |

Bilan : 2 corrigés, 4 partiellement corrigés, 5 toujours ouverts, 1 sans objet. Nouveaux constats : ARC-F13 et ARC-F14.

## Ce que la reconstruction apporte à l'architecture

- **Une seule architecture, en dev et en prod** : l'étrangleur est allé au bout. L'ancienne Lambda, la couche `app`, le contrat `api` et LangFuse ont quitté l'IaC et le code servi (ADR-0089). La période à deux architectures, principal reproche du 2026-10-23 (ARC-F8, ARC-09), est close.
- **Livraison codifiée de bout en bout** : le patron « évaluer avant de servir » (ADR-0065) a son équivalent AgentCore. En dev, `live` est figé et le candidat est jugé sur `DEFAULT` (ADR-0098). En prod, on promeut l'image servie en dev, contrôlée par empreinte, puis contrôle et retour arrière (ADR-0099). Vérifié en direct : les deux `live` servent la même image `rag-agent@sha256:fae4e091…`.
- **Cœur indépendant de l'hôte** : `rag_app.service` porte validation, appel de l'agent et classement des erreurs ; `rag_app.runtime` n'est plus qu'un adaptateur (ARC-F9 corrigé).
- **Garde-fous transverses étendus sans brouiller les frontières** : le filtre d'attaques est placé dans le BFF, sur la seule question, avant de réveiller le Runtime, et dégradable (ADR-0096). Le coupe-circuit couvre aussi l'appelant du Runtime (ADR-0093).
- **Traçabilité** : 13 ADR pour la reconstruction (0089-0101), chacun relié par « précise / remplace » ; `CLAUDE.md` résume les invariants avec leur ADR et les tests qui les gardent.

## Points forts

- **Style AgentCore justifié et désormais seul servi** : décomposition BFF / Runtime / Gateway + Cedar / outils / Memory, avec un rôle unique par composant ; dev et prod issus des mêmes modules de couche, seules l'identité et les valeurs changent. — _preuve : `docs/adr/0070-migration-vers-amazon-bedrock-agentcore-cadrage.md:26-52`, `docs/adr/0099-prod-agentcore-racines-et-promotion.md:20-27`, `infra/envs/prod/` (7 racines), `agentcore list-agent-runtimes` (`rag_dev_agent` v4, `rag_prod_agent` v1, `READY`)_
- **Promotion d'artefact immuable** : la prod ne construit jamais d'image ; elle vérifie que l'image désignée est celle que `live` sert en dev, par empreinte, avant tout déploiement. — _preuve : `.github/workflows/deploy-prod.yml:53-71` ; `get-agent-runtime` dev v4 et prod v1 → même `containerUri` `…/rag-agent@sha256:fae4e091…`_
- **Version candidate évaluée avant bascule en dev** : `live` figé (`TF_VAR_endpoint_version`), portes de référence et adversariales sur `DEFAULT`, bascule seulement si les deux sont vertes. — _preuve : `.github/workflows/deploy-dev.yml:135-159`, `:191-221`, `:223-241` ; `list-agent-runtime-endpoints` (`live` et `DEFAULT`)_
- **Cœur séparé de ses hôtes** : un seul `answer` pour le Runtime et l'usage local, adaptateur mince, enveloppe toujours 200 retraduite par le BFF. — _preuve : `src/rag_app/service.py:85-113`, `src/rag_app/runtime.py:60-84`, `src/rag_bff/handler.py:175-194`_
- **Chaîne d'identités fermée et documentée comme invariant** : un saut = une identité = un contrôle ; l'exception de dev est bornée par validation. — _preuve : `CLAUDE.md` (invariant 3), `infra/layers/agent/main.tf:122`, `infra/layers/gateway/main.tf:47`, `:101-129`, `docs/adr/0098-ci-dev-agentcore-evaluation-du-candidat-avant-bascule.md:23`_
- **Filtre d'attaques placé à la bonne frontière** : dans le BFF, sur la question seule, avant le Runtime, sans bloquer en cas de panne (une couche parmi d'autres). — _preuve : `src/rag_bff/guardrail.py:1-15`, `:71-90`, `src/rag_bff/handler.py:141-149`_
- **État de conversation délibéré, vérifié en direct** : événements 7 jours, relecture d'une heure et 5 échanges au plus, sans stratégie de mémoire longue ; une panne de la mémoire n'empêche pas de répondre. — _preuve : `src/rag_app/memory.py:1-11`, `:25-30`, `src/rag_app/runtime.py:68-80` ; `get-memory` dev/prod → `eventExpiryDuration: 7`, `strategies: []` ; `get-agent-runtime` → `idleRuntimeSessionTimeout: 300`_
- **Garde-fous de compte qui couvrent les deux environnements** : budget, coupe-circuit (Bedrock, Runtime, filtre), anomalies de coût dans la couche `account`, rôles lus dans les contrats. — _preuve : `infra/account/main.tf:11-29` ; action de budget `APPLY_IAM_POLICY` sur 6 rôles `rag-{dev,prod}-*` ; ADR-0093, ADR-0100_
- **Vue d'architecture en service exacte** : trajet d'une question, identités, garde-fous, dev contre prod, coûts et couches, conformes au code et au déployé (concurrences, mémoire, image, guardrails). — _preuve : `docs/architecture/10-agentcore-en-service.md:24-89`, `contexte/aws/lambda-concurrence.txt`, `contexte/aws/guardrails.json`_
- **Extensibilité outillée** : nouvel outil = cible + schéma + politique Cedar, avec une compétence dédiée ; l'agent découvre ses outils par MCP. — _preuve : `.claude/skills/ajouter-un-outil/`, `infra/layers/gateway/main.tf:101-129`, `src/rag_app/service.py:36-39`_

## Faiblesses / constats

### [LOW] ARC-F1 — Vues secondaires et index des ADR en retard sur la vue en service (partiellement corrigé)

- **Preuves :** la vue principale est exacte (`docs/architecture/10-agentcore-en-service.md`), 07 et 09 sont marqués « remplacé par 10 » / « réalisé dans 10 » (`docs/architecture/README.md:13`, `:15`). Reste : `docs/architecture/08-application-rag-app.md:3` cite ADR-0039 (point d'entrée Lambda), `:19` et `:61` dessinent `handler` comme point d'entrée ; aucune mention de `service`, `runtime`, `gateway`, `memory`, `rag_bff`, `rag_tools`. `docs/adr/README.md:32` (ADR-0024) et `:63` (ADR-0055) restent « Accepté » alors que `docs/adr/0089-…md:5` les remplace ; ADR-0039 (`:47`) aussi. `src/rag_app/__init__.py:6-11` ne liste pas les modules du Runtime.
- **Impact :** faible. Un lecteur qui part de l'index des ADR ou de la vue 08 voit encore une Lambda d'agent et LangFuse en production.
- **Recommandation :** passer 08 au statut « historique (P1) » ou le réécrire autour de `service` + `runtime` + `rag_bff` + `rag_tools` ; mettre à jour les statuts d'ADR-0024, 0039 et 0055 (« remplacé par ADR-0089 ») ; compléter la docstring du paquet.
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F13 — La porte « candidat » et le retour arrière ne couvrent que le Runtime

- **Preuves :**
  - Dev : `tools`, `gateway` et `bff` sont appliqués avant l'évaluation et servent aussitôt (`.github/workflows/deploy-dev.yml:150-164`) ; seul l'agent a `live` figé (`:154-159`). Assumé dans `docs/adr/0098-…md:54` (« Seul le Runtime est évalué avant d'être servi »).
  - Prod : le retour arrière ne réapplique que `envs/prod/agent` avec l'ancienne version (`.github/workflows/deploy-prod.yml:148-152`). Les changements des couches `tools`, `gateway`, `bff`, `edge` d'une release (`:115-134`) restent en service si le contrôle est rouge. Premier déploiement : pas de retour arrière du tout (`:149`, `:168`). `docs/adr/0099-…md:55-56` ne mentionne que `live`.
- **Impact :** une régression de la politique Cedar, du schéma d'outil, de la Lambda d'outils ou du BFF (délais, mode du filtre) passe en service sans étape candidate ; en prod, le job rouge laisse un état mixte (ancien Runtime, nouveaux outils / BFF), jamais évalué ensemble. Le risque reste borné : ces couches changent rarement, le contrôle de prod les exerce, et le job échoue visiblement.
- **Recommandation :** écrire dans ADR-0099 que le retour arrière ne concerne que `live`, et ajouter au récapitulatif rouge la liste des couches modifiées par la release (sortie `changed` de `apply-layer.sh`) avec la procédure de retour (réappliquer le commit précédent de `main`). À terme, versionner aussi la Lambda d'outils (alias `live` comme le BFF) pour pouvoir la ramener.
- **Solution alternative :** aucune nécessaire. Le compromis est documenté pour la dev et proportionné au contexte.

### [LOW] ARC-F2 — Compte unique : protection d'un environnement neuf encore manuelle (partiellement corrigé)

- **Preuves :** la prod est protégée en direct (action de budget sur `rag-prod-runtime`, `rag-prod-tools`, `rag-prod-bff`). Mais le premier déploiement d'un environnement demande une réapplication manuelle d'`account` (`.github/workflows/deploy-prod.yml:13-14`, `:170-173`), et le contrôle est un `check` qui n'avertit que (`infra/account/main.tf:33-41`). Compte unique : choix assumé (contexte).
- **Impact :** faible aujourd'hui (les deux environnements sont protégés). Un environnement recréé (par `env.sh`) reste hors du coupe-circuit jusqu'à la réapplication d'`account`.
- **Recommandation :** faire échouer `deploy-prod` (ou `env.sh up`) si `rag-<env>-runtime` n'est pas dans l'action de budget (`budgets describe-budget-actions-for-budget`, lecture seule, compatible avec « la CI ne désarme pas ce qui la surveille »).
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F4 — La porte de qualité servie dépend du laboratoire (toujours ouvert)

- **Preuves :** `evaluate.py:26` (`from config import …`, laboratoire), `evaluate.py:127` (`call_api` à la racine) ; utilisé comme porte en dev (`.github/workflows/deploy-dev.yml:196`) et comme contrôle en prod (`deploy-prod.yml:146`) ; groupes par défaut `dev, local, lab, runtime` installés en CI (`pyproject.toml:43`, `deploy-dev.yml:189`).
- **Impact :** désormais réel : la bascule de `live` dépend d'un script du laboratoire et de ses dépendances (LangFuse, pypdf…). Une évolution pédagogique du laboratoire peut casser la porte de production.
- **Recommandation :** déplacer le mode `deployed` et les seuils dans `scripts/` (à côté d'`evaluate_adversarial.py`, déjà autonome) et lancer la CI avec `--no-default-groups --group dev --group runtime`.
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F10 — Format de l'index : contrat implicite entre l'indexeur et les outils (toujours ouvert)

- **Preuves :** `src/rag_app/store.py:79` (`vector_id`) / `src/rag_tools/tools.py:16-24`, `:31-34` (préfixe, normalisation, sur-échantillonnage recopiés) ; `_page_content` écrit par `src/rag_app/ingest.py:82-83`, lu par la Lambda d'outils ; aucun test croisé (`tests/test_store.py:24-28`, `tests/test_tools.py`).
- **Impact :** un changement de format de clé ou de métadonnée côté ingestion dégraderait `get_article` ou la recherche, en silence. Les extraits enrichis (ADR-0101) ont ajouté un champ à ce contrat sans le formaliser.
- **Recommandation :** un test de contrat qui fabrique une clé par `vector_id` et la retrouve par la logique de `rag_tools`, et qui vérifie la présence de `_page_content`. Renvois : MOD (09), DEC (10).
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F3 — Ingestion hors contrat et nom d'index figé (partiellement corrigé, inchangé)

- **Preuves :** `infra/layers/data/main.tf:12` (nom littéral), `:32` (modèle publié au contrat) ; `src/rag_app/ingest.py:5-6`, `:52-56` (modèle pris dans l'environnement, contrôle de dimension seulement). Amélioration : copie dev → prod codifiée (`.github/workflows/deploy-prod.yml:100-114`).
- **Impact :** une ingestion avec un autre modèle de même dimension produirait des résultats faux sans erreur ; pas de chemin bleu/vert pour changer de modèle.
- **Recommandation :** l'ingestion lit `/rag/<env>/vector-store/embedding-model` (ou le profil d'application) et refuse un autre modèle ; `index_name` en variable.
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F5 — Les portes valident l'origine, pas le chemin public (toujours ouvert)

- **Preuves :** `scripts/evaluate_adversarial.py:72-77` et `evaluate.py:118-129` (Function URL signée) ; `scripts/env.sh:173` (domaine affiché, non sondé) ; pas d'appel CloudFront dans les workflows.
- **Impact :** une régression de la façade (OAC, WAF, transmission de `x-session-id`, CSP) passerait les portes ; la perte de l'en-tête de session dégraderait la mémoire en silence (`src/rag_bff/handler.py:99-102`).
- **Recommandation :** test de fumée par `/rag/<env>/edge/distribution-domain` après `edge` : `GET /api/health` = 200, `POST /api/ask` = 200 ou 503 « en pause », deux questions de même session (`remembered_turns`).
- **Solution alternative :** aucune nécessaire.

### [LOW] ARC-F11 — Pas d'échéance de bout en bout (toujours ouvert)

- **Preuves :** `src/rag_bff/handler.py:58` et `infra/modules/bff/main.tf:125` (lecture bornée sous le délai de la Lambda) ; `src/rag_app/config.py:73` (10 étapes) ; `src/rag_app/runtime.py:75-80` (échange mémorisé quel que soit l'état du BFF).
- **Impact :** sur une question longue, le visiteur reçoit un 503 alors que l'agent finit, dépense et mémorise une réponse jamais montrée, reprise comme contexte par la question suivante.
- **Recommandation :** échéance posée par le BFF dans la charge utile, vérifiée entre les étapes et avant `remember`. Renvois : REL (03), PERF (04).
- **Solution alternative :** aucune nécessaire.

### [INFO] ARC-F14 — Vestiges de l'ancienne architecture dans les commentaires et noms

- **Preuves :** `scripts/apply-layer.sh:5` (exemple `envs/dev/app`) ; `infra/layers/edge/variables.tf:35-36` (`api_function_alias`, « module rag-api ») ; `infra/layers/data/main.tf:19` (« La couche app lit ces paramètres ») ; `src/rag_app/config.py:7-8` (exemple Titan) ; `src/rag_app/memory.py:73` (« Lambda, tests ») ; mode `dev` d'`evaluate_adversarial.py` utilisé pour contrôler la prod (`.github/workflows/deploy-prod.yml:147`, l'environnement vient de `RAG_ENV`, `scripts/evaluate_adversarial.py:43`).
- **Impact :** aucun défaut fonctionnel ; lecture trompeuse pour un nouvel arrivant ou un agent de code.
- **Recommandation :** nettoyage en une PR ; renommer le mode `dev` en `bff`.
- **Solution alternative :** aucune.

### [INFO] ARC-F7 — Autorisations d'invocation du BFF gérées par la couche edge (toujours ouvert)

- **Preuves :** `infra/modules/frontend/main.tf:219-236` ; rien dans `infra/layers/bff/README.md` ni `infra/layers/edge/README.md`.
- **Impact :** cohérent, mais recréer le BFF retire ses autorisations jusqu'à la réapplication d'edge (l'ordre de la CI le respecte).
- **Recommandation :** une ligne dans les deux README.
- **Solution alternative :** aucune. L'approche actuelle est appropriée.

### [INFO] ARC-F12 — Noms de rôles réservés recopiés dans trois couches (partiellement corrigé)

- **Preuves :** `infra/layers/gateway/main.tf:10`, `infra/layers/agent/main.tf:107`, `:122`, `infra/layers/bff/main.tf:45` ; `account` lit désormais les contrats (`infra/account/main.tf:16-29`).
- **Impact :** choix voulu pour casser les dépendances circulaires (ADR-0075, ADR-0082) ; un renommage échoue de façon sûre mais touche trois couches.
- **Recommandation :** convention centralisée (petit module `naming`). Renvoi : DEC (10).
- **Solution alternative :** aucune nécessaire.

## Grille des critères

| id | critère | verdict | preuves |
|----|---------|---------|---------|
| ARC-01 | Style architectural adapté au problème et justifié (poids 1,5) | Met | `docs/adr/0070-…md:26-52` ; `docs/adr/0089-…md:5` ; `docs/architecture/10-agentcore-en-service.md:5-22` ; runtimes dev/prod `READY` (`list-agent-runtimes`) |
| ARC-02 | Frontières de composants nettes, responsabilités uniques (1,5) | Met | `src/rag_bff/handler.py:1-18`, `src/rag_app/service.py:1-8`, `src/rag_app/runtime.py:1-18`, `src/rag_tools/tools.py:1-8` ; cœur sorti de l'adaptateur (ARC-F9 corrigé) ; `CLAUDE.md` (« trois mondes »). La dépendance de la porte au laboratoire (ARC-F4) relève de la chaîne de livraison, pas des composants servis |
| ARC-03 | Flux et propriété des données explicites, sans état partagé ambigu (1,5) | Partial | Contrats SSM (`infra/layers/data/main.tf:20-34`), mémoire par session (`src/rag_app/memory.py:1-11`) ; format d'index implicite (`src/rag_tools/tools.py:16-24`, `src/rag_app/ingest.py:82-83`), ARC-F10 ; ingestion hors contrat (`src/rag_app/ingest.py:52-56`), ARC-F3 |
| ARC-04 | Modes d'intégration appropriés (1,0) | Met | Synchrone justifié ; MCP par la Gateway ; enveloppe 200 (`src/rag_app/runtime.py:12-14`, ADR-0081) ; contrats SSM entre couches ; `CLAUDE.md` (invariants 2 et 6) |
| ARC-05 | Cohérence et idempotence entre frontières (1,0) | Met | Ingestion idempotente (`src/rag_app/ingest.py:46-72`) ; BFF sans nouvelle tentative (`src/rag_bff/handler.py:53-61`) ; codes conservés (`:175-194`) ; promotion par empreinte (`deploy-prod.yml:53-71`). Remarque : ARC-F11 |
| ARC-06 | Placement de l'état délibéré (1,0) | Met | `src/rag_app/memory.py:25-30`, `src/rag_app/runtime.py:68-80` ; `get-memory` → expiration 7 j, sans stratégie ; `idleRuntimeSessionTimeout: 300` |
| ARC-07 | Préoccupations transverses homogènes (1,0) | Met | Identité SigV4 à chaque saut (`docs/architecture/10-…md:34-44`) ; mêmes événements de journal (`src/rag_bff/handler.py:179-192`, `src/rag_app/service.py:108-112`) ; configuration `RAG_*` (`get-agent-runtime` → `environmentVariables`) ; masquage en prod (`AWS_REDACT_SPAN_ATTRIBUTES` sur `rag_prod_agent`) ; coupe-circuit commun (6 rôles) |
| ARC-08 | Conception documentée et conforme au code (1,0) | Partial | Vue 10 exacte et vérifiée en direct ; 101 ADR reliés (`docs/adr/README.md:97-109`) ; `CLAUDE.md` ; mais 08 périmé et statuts d'ADR-0024/0039/0055 incohérents avec ADR-0089 (`docs/adr/README.md:32`, `:47`, `:63`), ARC-F1 |
| ARC-09 | Pas de sur-ingénierie ni de complexité accidentelle (1,0) | Met | Une seule architecture servie (`infra/layers/` : 7 couches, plus de `app`) ; AgentCore limité à ce qui sert (`docs/adr/0070-…md:38-52`) ; reranker écarté sur mesure (ADR-0101). Vestiges cosmétiques : ARC-F14 (Info) |
| ARC-10 | Domaines de défaillance intentionnels (1,0) | Partial | Pannes isolées : mémoire et filtre non bloquants (`src/rag_app/runtime.py:68-80`, `src/rag_bff/guardrail.py:12-14`), `live` figé / retour arrière (`deploy-dev.yml:154-159`, `deploy-prod.yml:148-152`) ; retour arrière limité au Runtime (ARC-F13) ; compte unique et protection manuelle des environnements neufs (ARC-F2) |
| ARC-11 | Choix technologiques cohérents et justifiés (1,0) | Met | Python 3.13 et uv (`pyproject.toml:5`, `:43`) ; BFF et outils en zip sur boto3 (ADR-0072, ADR-0082) ; Terraform seul outil d'IaC ; profils d'application (ADR-0094, `RAG_LLM_MODEL` = ARN de profil sur les deux runtimes) |
| ARC-12 | Extensibilité sans refonte (1,0) | Met | Nouvel outil = cible + schéma + Cedar (`infra/layers/gateway/main.tf:101-129`), compétence `.claude/skills/ajouter-un-outil/` ; prod créée par les mêmes modules de couche (`docs/adr/0099-…md:20`) |

Calcul : Σ(crédit × poids) = 1,5 + 1,5 + 0,75 + 1 + 1 + 1 + 1 + 0,5 + 1 + 0,5 + 1 + 1 = 11,75 ; Σ poids = 13,5 ; score = 100 × 11,75 / 13,5 = **87** → maturité **4 (Managed)**.

Évolution : ARC-02 passe de Partial à Met (cœur extrait, ARC-F9) ; ARC-09 de Partial à Met (fin de la période à deux architectures, ARC-F8). Les autres verdicts sont inchangés : ARC-03 (contrat d'index implicite), ARC-08 (vues secondaires) et ARC-10 (compte unique, retour arrière limité au Runtime) restent partiels.

## Améliorations prioritaires

| priorité | action | effort |
|----------|--------|--------|
| P2 | Porte de qualité sortie du laboratoire (mode `deployed` dans `scripts/`), CI sans le groupe `lab` (ARC-F4) | S |
| P2 | Test de contrat d'index `vector_id` ↔ `rag_tools` et `_page_content` (ARC-F10) ; ingestion qui lit le modèle dans le contrat, `index_name` variable (ARC-F3) | S |
| P2 | Documenter la portée du retour arrière (Runtime seulement) et lister les couches changées dans le récapitulatif rouge de `deploy-prod` (ARC-F13) | S |
| P3 | Test de fumée par CloudFront après `edge`, avec contrôle de session (ARC-F5) | S |
| P3 | Échec explicite si un rôle `rag-<env>-runtime` manque à l'action de budget (ARC-F2) | S |
| P3 | Échéance de bout en bout du BFF au Runtime, vérifiée avant `remember` (ARC-F11) | S |
| P4 | Mettre à jour 08, les statuts d'ADR-0024/0039/0055 et la docstring du paquet (ARC-F1) ; nettoyer les vestiges (ARC-F14) ; README bff/edge (ARC-F7) ; convention de noms (ARC-F12) | S |

## Notes et hypothèses

- AWS en lecture seule (2026-12-02, profil `rag-dev`) : `sts get-caller-identity`, `bedrock-agentcore-control list-agent-runtimes`, `list-agent-runtime-endpoints`, `get-agent-runtime-endpoint`, `get-agent-runtime`, `get-memory`, `budgets describe-budget-actions-for-budget`. Complété par l'instantané `contexte/aws/` (Lambda, guardrails, Gateways, alarmes). Aucun verbe d'écriture. Le mode de Cedar (ENFORCE) est pris de l'inventaire et de la configuration (`infra/layers/gateway/main.tf:47`), non relu en direct.
- Lu intégralement : `src/rag_app/{service,runtime,memory,config,ingest}.py`, `src/rag_bff/{handler,guardrail}.py`, `.github/workflows/{deploy-dev,deploy-prod}.yml`, `CLAUDE.md`, `docs/architecture/{README,10-agentcore-en-service}.md`, `infra/layers/data/main.tf`, en-tête d'`infra/account/main.tf`. Ciblés : ADR-0089, 0098, 0099 ; index des ADR ; `src/rag_tools/tools.py` (en-tête), `evaluate.py`, `scripts/evaluate_adversarial.py`, `pyproject.toml`, `infra/layers/{agent,gateway,bff,edge}`. Non relus en détail : ADR-0090 à 0097, 0100, 0101 (hors décisions citées), `infra/modules/*`, `web/`.
- Coûts cités par la vue 10 : le chiffre définitif du 1ᵉʳ décembre est 8,88 $ (`contexte/aws/couts-decembre.json`), corrigé dans `docs/architecture/10-agentcore-en-service.md:79` ; il ne pèse pas sur la note.
- Analyseurs (checkov 0 échec, tflint 0, ruff 0, pytest 239, pip-audit 0) : ils ne mesurent pas l'architecture et ne sont pas comptés ici.
- Doublons évités : l'absence de candidat pour les outils / BFF et le retour arrière partiel (ARC-F13) recoupent 01 et 03 ; l'échéance (ARC-F11) est renvoyée à 03/04 ; le contrat d'index (ARC-F10) recoupe 09 ; les noms réservés (ARC-F12) relèvent de 10 ; le filtre en détection relève de 02 et n'est pas compté ici (contexte).
