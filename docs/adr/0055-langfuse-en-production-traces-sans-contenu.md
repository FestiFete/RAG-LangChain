# ADR-0055 — LangFuse en production : traces sans contenu

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0031) | 2026-10-19 | Production (P5.4) |

## Contexte

LangFuse (V4, ADR-0015/0016) trace chaque exécution de l'agent : utile en production pour comprendre la latence, les outils appelés, les erreurs et les tokens. Mais par défaut, une trace contient **le contenu** : question, extraits, réponse. La page promet que le contenu des questions n'est pas conservé (ADR-0049, ADR-0052). Choix de l'utilisateur : **option A**, des traces **sans contenu**.

## Décision

- `rag_app.tracing` : client `Langfuse(..., environment=<env>, mask=redact)` ; `redact` remplace **toute** entrée, sortie et métadonnée par `[masqué]` avant l'envoi. Restent : structure du graphe (étapes, outils), durées, niveaux d'erreur, modèle, tokens.
- Clés en **SSM SecureString** (`/rag/<env>/langfuse/{public,secret}-key`, clé gérée `aws/ssm`), écrites par `scripts/put_langfuse_keys.py` depuis le `.env` local (ni affichage, ni argument de commande, ni fichier temporaire). Terraform ne connaît que leurs **noms** et ARN : rien dans l'état. Lambda : `ssm:GetParameter` sur ces deux paramètres seulement ; lecture au démarrage à froid.
- Traçage **non bloquant** : toute erreur de configuration le désactive (`tracing_disabled`, niveau WARNING) ; envoi (`flush`) avant la réponse, car l'environnement Lambda est gelé ensuite.
- Test **hors ligne** de confidentialité : vrai client LangFuse, exportateur OpenTelemetry **en mémoire**, marqueur dans la question, les extraits et la réponse → absent de tout ce qui serait envoyé ; contre-épreuve sans masquage : le test échoue.
- `langfuse` passe en dépendance de **production** (62 paquets) ; région **UE** (`cloud.langfuse.com`) ; mention de confidentialité mise à jour.
- Avec ce changement d'image : règle « question hors sujet → phrase de refus exacte » dans le prompt, et question hors sujet ajoutée au jeu d'évaluation (défaut constaté en P5.1).

## Options écartées

| Option | Raison |
|---|---|
| Option B : traces avec contenu | Contredit la promesse de la page ; imposerait une politique de conservation et une mention détaillée |
| Clés en variables d'environnement via Terraform | Secret dans l'état Terraform (règle du projet) |
| Clés dans Secrets Manager | 0,40 $/secret/mois ; rotation inutile ici ; SSM SecureString suffit |
| Échantillonnage des traces (`sample_rate`) | Trafic faible : tout tracer reste gratuit (offre LangFuse) |

## Conséquences

- + Vérifié en production : trace `dev` reçue depuis la Lambda (`rag-api` → `force_search` → `tools` → `search_constitution`, niveaux `ERROR` pendant la suspension de Bedrock), entrées et sorties `[masqué]`, aucun texte de question dans les données reçues
- + La règle hors sujet fonctionne en local (qwen3:8b) : phrase exacte, aucune source ; évaluation locale 11/11, 13/14, 11/11
- - On ne peut pas relire les vraies questions pour enrichir le jeu d'évaluation
- - `flush` ajoute un aller-retour réseau vers LangFuse à chaque requête (quelques centaines de ms)
- - **En attente** (Bedrock suspendu) : trace complète d'une réponse réussie (tokens, modèle) et évaluation de la règle hors sujet sur Haiku

## Références

- APPRENTISSAGE.md §43 ; [Masquage LangFuse](https://langfuse.com/docs/observability/features/masking)
