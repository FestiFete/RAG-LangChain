# ADR-0075 — L'entrée de la Gateway réservée au Runtime (politique de ressource)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0070, ADR-0074) | 2026-10-23 | Migration AgentCore (P8.3) |

## Contexte

Depuis P8.2 (ADR-0074), la Gateway `rag-<env>-gateway` est en entrée `AWS_IAM` : toute requête signée par un principal du compte qui a `bedrock-agentcore:InvokeGateway` passe. Dans un même compte, **une seule** autorisation suffit (celle de l'appelant **ou** celle de la ressource) : l'administrateur SSO (`AdministratorAccess`) appelait donc la Gateway sans qu'on lui ait rien donné. ADR-0070 veut que la Gateway n'accepte **que** le rôle du Runtime, qui n'existera qu'en P8.5.

## Décision

- **Une politique de ressource sur la Gateway** (`aws_bedrockagentcore_resource_policy`), qui ne contient **qu'un `Deny`** : `bedrock-agentcore:InvokeGateway` est refusé à tout principal dont `aws:PrincipalArn` n'est **aucun** de `allowed_invoker_arns` (`ArnNotEquals`). Un `Deny` explicite l'emporte sur tout, `AdministratorAccess` compris. L'autorisation reste portée par la politique d'identité de chaque appelant : **l'identité ouvre la porte, la ressource pose la clôture**.
- **Une condition plutôt qu'un principal nommé** : `Principal` n'accepte pas un rôle qui n'existe pas encore, alors qu'une condition sur `aws:PrincipalArn` n'est qu'une chaîne. Le nom `rag-<env>-runtime` est **réservé** dans la couche `gateway` ; le Runtime de P8.5 devra porter ce rôle.
- **Un rôle testeur en dev seulement**, `rag-dev-gateway-tester`, pour vérifier l'appel autorisé avant P8.5 :
  - confiance : le compte, **limité** aux sessions du jeu de permissions IAM Identity Center choisi (`tester_permission_set = "AdministratorAccess"`, motif `aws-reserved/sso.amazonaws.com/*/AWSReservedSSO_<jeu>_*`) ;
  - droits : `InvokeGateway` sur **cette** Gateway, rien d'autre ; sessions d'une heure au plus ; limite de permissions de la CI ;
  - absent si `tester_permission_set` est `null` (prod) : le contrat publie alors `tester-role-arn = "-"`.
- **La limite de permissions** (`shared`) gagne `InvokeProjectGateways` (`gateway/rag-*`) : le testeur aujourd'hui, le Runtime demain, ne peuvent rien appeler d'autre.
- **`scripts/call_gateway.py`** gagne `--as tester` (endosse le rôle publié dans le contrat) et `--as anonymous` (requête non signée), et affiche le code HTTP d'un refus.

## Constaté

| Appelant | Réponse | Ce que ça montre |
|---|---|---|
| administrateur SSO, en direct | **403** · JSON-RPC `-32002` « Authorization error - Insufficient permissions » | signature valide (on sait qui il est), refusé par le `Deny` |
| sans signature | **401** · JSON-RPC `-32001` « Authentication error - Invalid credentials » | personne n'est identifié : la question des droits ne se pose même pas |
| `rag-dev-gateway-tester` | ✅ `constitution___get_article` → article 49 | la chaîne autorisée fonctionne de bout en bout |

Le 403 ne dit **pas** quelle politique a refusé : rien n'aide un appelant à deviner la liste des rôles autorisés.

## Options écartées

| Option | Raison |
|---|---|
| Pas de politique de ressource (IAM seule) | L'administrateur et tout rôle trop large du compte passeraient : « seul le Runtime » serait faux |
| `Allow` nommant le rôle du Runtime dans la politique de ressource | Le rôle n'existe pas encore (IAM refuse le principal) ; et un `Allow` ne retire rien aux autres appelants |
| Créer dès maintenant le rôle du Runtime | Il doit être confié au service AgentCore (`iam:PassRole`) avec un `SourceArn` sur un Runtime qui n'existe pas : c'est le travail de P8.5 |
| Attendre P8.5 pour tester l'appel autorisé | On n'aurait vérifié que le refus, et `call_gateway.py` n'aurait plus servi jusque-là |
| Rôle testeur endossable par tout le compte | Tout rôle du compte autorisé à `sts:AssumeRole` pourrait contourner la clôture |
| Entrée JWT (Cognito) | Déjà écartée en ADR-0074 : l'appelant est un rôle AWS |

## Conséquences

- + La Gateway n'a plus que deux appelants possibles en dev (le Runtime, le testeur) et un seul en prod (le Runtime).
- + La clôture vaut aussi contre l'administrateur : une erreur de manipulation ou une session SSO détournée ne suffit pas à appeler les outils sans passer, visiblement, par `sts:AssumeRole` (événement de gestion, dans l'historique CloudTrail : constaté).
- − Les appels eux-mêmes (`InvokeGateway`, acceptés ou refusés) sont des **événements de données** : absents de l'historique CloudTrail, ils ne seraient journalisés que par un *trail* qui les sélectionne, et le compte n'en a pas. À trancher avec l'observabilité (P8.8) et la sécurité (P8.10).
- + Aucun coût : Identity est gratuit via la Gateway ; un rôle IAM ne coûte rien.
- − Le nom `rag-<env>-runtime` est désormais un **contrat implicite** : si P8.5 nomme le rôle autrement, la Gateway le refusera (403). La couche du Runtime devra lire ce nom plutôt que le réécrire.
- − Un rôle supprimé puis recréé sous le même nom est de nouveau accepté (la condition compare des chaînes, pas un identifiant unique) : acceptable, seule la couche `gateway` crée le testeur, et seul l'administrateur peut créer des rôles hors de `rag-*-api`.
- − Le rôle testeur et la politique de ressource ne sont pas encore gérés par la CI, qui ne gère que les rôles `rag-*-api` (P8.11).
