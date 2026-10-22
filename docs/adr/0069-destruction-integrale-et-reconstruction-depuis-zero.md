# ADR-0069 — Destruction intégrale et reconstruction depuis zéro (`scripts/everything.sh`)

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0068) | 2026-10-22 | Production (P7) |

## Contexte

`scripts/env.sh down` (ADR-0068) retire les démos, mais conserve les données, les images, l'OIDC de la CI, le budget et l'état. L'objectif est ici de **ne laisser aucun coût**. Trois obstacles :

- `prevent_destroy` protège l'index de vecteurs, le dépôt ECR et le bucket d'état : Terraform **refuse** de les détruire, et c'est voulu ;
- les **vecteurs ne se recalculent qu'avec Bedrock**, suspendu depuis le 2026-10-19. Les détruire sans sauvegarde rendrait la démo impossible à reconstruire ;
- le premier poste de coût au repos (~1,94 $/mois) n'est **pas dans le projet** : ce sont les deux clés KMS gérées par le client d'IAM Identity Center.

## Décision

`scripts/everything.sh inventory|down|up`, lancé avec une identité administrateur.

**`down`** (confirmation : taper `TOUT DÉTRUIRE`) :
1. **sauvegarde des vecteurs** dans `backups/` (`copy_vectors.py export`, fichier hors dépôt, ~5 Mio). Si elle échoue, le script s'arrête ;
2. couche `account`, détruite **pendant que les contrats des environnements existent encore**, puisqu'elle les lit ;
3. `env.sh down all` : prod puis dev ;
4. couches `data` : index et bucket de vecteurs supprimés **par l'API**, retirés de l'état, puis le reste de la couche par Terraform ;
5. couche `shared` : dépôt ECR (avec ses images) supprimé par l'API et retiré de l'état, puis OIDC, rôles et limite de permissions par Terraform ;
6. bucket d'état vidé (toutes les versions et tous les marqueurs) puis supprimé, **en dernier** ;
7. inventaire de ce qui reste, et procédure pour les clés KMS d'IAM Identity Center.

**`up <sauvegarde>`** :
1. amorçage du bucket d'état (état local, puis migration dans le bucket) ;
2. `shared` ;
3. **images reconstruites depuis le commit qu'elles désignent** (`git worktree`), comme le fait `deploy-dev` ;
4. `env.sh up dev`, avec les vecteurs **restaurés depuis la sauvegarde** ;
5. `env.sh up prod`, avec les vecteurs copiés depuis dev ;
6. `account`.

**Conservés par défaut** : les paramètres SSM créés hors Terraform (e-mail d'alerte, clés LangFuse). Ils sont **gratuits** (paramètres standard) et nécessaires à la reconstruction ; `--purge-parameters` les supprime.

**Clés KMS d'IAM Identity Center** : ce n'est pas le projet, mais la configuration du compte, donc **jamais automatisée**. La procédure est documentée : repasser IAM Identity Center sur une clé détenue par AWS, ce qui ne coupe pas les sessions ; vérifier une connexion SSO ; puis programmer la suppression des deux clés (principale et réplique). Une clé en attente de suppression **n'est plus facturée**, et l'annulation reste possible pendant le délai.

## Options écartées

| Option | Raison |
|---|---|
| Retirer `prevent_destroy` du code pour détruire | Affaiblit la protection en permanence ; la suppression par l'API, explicite et confirmée, la contourne une seule fois |
| Détruire sans sauvegarde des vecteurs | Reconstruction impossible tant que Bedrock est suspendu |
| Supprimer les clés KMS d'IAM Identity Center dans le script | Couperait l'accès SSO si l'ordre n'est pas respecté ; décision de compte, pas de projet |
| Supprimer les paramètres SSM par défaut | Aucun gain (gratuits) ; ils seraient à recréer à la main |

## Conséquences

- + Coût du projet ramené à **zéro**. Le seul reste au repos, ~1,94 $/mois de clés KMS d'IAM Identity Center, se retire par la procédure documentée.
- + Reconstruction possible **sans Bedrock**, grâce à la sauvegarde (testée : 146 vecteurs exportés puis réimportés à l'identique).
- + Testé à blanc : inventaire en lecture seule ; `down` s'arrête sur refus de confirmation, avant toute action.
- + **Testé pour de vrai (2026-10-22)** : `down` a tout détruit (il ne restait que les 5 paramètres SSM gratuits et les clés KMS d'IAM Identity Center). `up` a recréé le bucket d'état (amorçage et migration), `shared`, l'image `5aebb2f0027e` (construite depuis son commit) et **dev en entier**, avec les 146 vecteurs restaurés depuis la sauvegarde (https://dzs7pq3g6qx64.cloudfront.net).
- - **Défaut trouvé par ce test et corrigé** : `up` s'est arrêté juste après dev, avant prod et `account`. `lambda-release.sh status | head -1` : `head` ferme le tuyau, `lambda-release.sh` reçoit SIGPIPE, et avec `set -o pipefail` le script s'arrête (code 141, reproduit). Toutes les constructions `| head` et `| grep -q` ont été remplacées par des formes qui lisent leur entrée jusqu'au bout (`awk`, `grep -m1`, comparaison de chaîne).
- - **Second défaut, corrigé** : détruire une couche **absente** (état vide) échouait au plan, faute des contrats à lire. Elle est désormais passée (« absente, rien à détruire »), ce qui rend `down` rejouable après un arrêt partiel. Vérifié sur prod.
- - Tant que tout est détruit, **les workflows GitHub échouent** (plus d'état ni de rôles OIDC), et les PR de Dependabot aussi.
- - Après `up` : nouvelles adresses CloudFront, 3 abonnements e-mail à confirmer (alertes dev, alertes prod, budget), nouvelles versions de Lambda (l'historique des retours arrière est perdu).
- - La sauvegarde est **le seul exemplaire** des vecteurs tant que Bedrock est suspendu : à garder en lieu sûr.

## Références

- APPRENTISSAGE.md §60 ; ADR-0041 (amorçage), ADR-0066, ADR-0068 ; [tarifs KMS](https://aws.amazon.com/kms/pricing/) ; [clés d'IAM Identity Center](https://docs.aws.amazon.com/singlesignon/latest/userguide/identity-center-customer-managed-keys.html)
