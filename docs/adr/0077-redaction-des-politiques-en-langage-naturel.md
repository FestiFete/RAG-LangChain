# ADR-0077 — La rédaction des politiques en langage naturel : un brouillon, pas une source

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0076) | 2026-10-23 | Migration AgentCore (P8.4) |

## Contexte

AgentCore Policy peut rédiger des politiques à partir d'un texte (`start-policy-generation`) : il lit la description des outils de la Gateway, traduit le texte en Cedar et soumet chaque proposition à l'analyse automatique (`VALID`, `INVALID`, `NOT_TRANSLATABLE`, `ALLOW_ALL`, `ALLOW_NONE`, `DENY_ALL`, `DENY_NONE`). ADR-0070 prévoyait de comparer ces propositions aux politiques écrites à la main (ADR-0076).

## Décision

- **Les politiques écrites à la main restent la seule source** (`infra/layers/gateway/policies/`) : la génération n'entre ni dans Terraform, ni dans le moteur.
- **`scripts/generate_policy.py`** sert d'atelier : il décrit nos deux règles en français (ou un texte libre), attend la génération, affiche chaque proposition (fragment, Cedar, constats) ; `--show <id>` réaffiche une génération sans la refacturer. Les propositions sont effacées par AgentCore après 7 jours.

## Constaté

Texte : nos deux politiques en français (appelants, `search_constitution` libre, `get_article` limité aux 108 articles, refus du reste). Générée en 20 s, **traduite en anglais** puis découpée en **4 propositions** :

| Fragment | Proposition | Constat |
|---|---|---|
| `get_article` et ses articles | `permit (principal == AgentCore::IamEntity::"rag-dev-runtime", …get_article…) when { [108 articles].contains(context.input.number) }` | `NOT_TRANSLATABLE` (« NotSupported ») |
| `search_constitution` | `permit (principal == AgentCore::IamEntity::"rag-dev-runtime", …search_constitution…);` | `NOT_TRANSLATABLE` |
| « tout autre appel est refusé » | `forbid (principal, action in [2 outils], …) unless { principal == …"rag-dev-runtime" \|\| principal == …"rag-dev-gateway-tester" }` | `DENY_ALL` |
| « seuls ces rôles » | `permit (principal == AgentCore::IamEntity::"rag-dev-runtime", action in [2 outils], …);` | **aucun** |

Texte « Tout le monde peut utiliser tous les outils. » : `permit (principal, action, resource == …gateway…);`, constat `ALLOW_ALL`.

Texte « Seul le principal `arn:aws:sts::<compte>:assumed-role/rag-dev-runtime` peut appeler search_constitution. » : `permit (principal == AgentCore::IamEntity::"arn:aws:sts::<compte>:assumed-role/rag-dev-runtime", action == …search_constitution, resource == …gateway…);`, **aucun constat**, et cette fois **juste** : équivalente à notre politique pour le Runtime. Donnée telle quelle, l'identité est recopiée ; c'est la traduction d'un nom de rôle en identité Cedar qu'il ne sait pas faire (hypothèse : l'origine des `NOT_TRANSLATABLE`, que AWS ne détaille pas).

Ce que la génération fait bien : les noms d'actions (`constitution___…`), l'ARN de la Gateway, `context.input.number`, la liste des articles (identique à la nôtre), et le repérage d'une règle trop large.

Ce qu'elle fait mal :

- **L'identité** : `IamEntity::"rag-dev-runtime"` (le nom du rôle), alors qu'AgentCore compare l'ARN STS `arn:aws:sts::<compte>:assumed-role/rag-dev-runtime`. Valide pour Cedar, cette politique n'autoriserait **jamais** personne.
- **Le testeur disparaît** des trois `permit`.
- **La proposition sans constat est la plus dangereuse** : appliquée avec la bonne identité, elle autoriserait `get_article` pour **n'importe quel** numéro (les `permit` se cumulent) et annulerait la liste d'articles.
- Le `forbid` est redondant avec le refus par défaut.
- Les définitions sont rendues en `policy` (le langage d'AgentCore, sur-ensemble de Cedar), pas en `cedar` : le script lisait le mauvais champ et affichait « pas de Cedar ».

## Options écartées

| Option | Raison |
|---|---|
| Créer les politiques depuis la génération (`definition.policyGeneration`) | Identités fausses, testeur perdu, liste d'articles contournable : rien ne serait vérifié par un humain |
| Rédiger en anglais pour aider la traduction | Le texte est traduit en anglais de toute façon ; l'erreur d'identité n'est pas linguistique |
| Ne pas essayer la génération | La comparaison est l'objet de la brique : elle montre ce que l'analyse automatique vérifie, et ce qu'elle ne vérifie pas |

## Conséquences

- + On sait ce que vaut l'outil : un **brouillon** utile pour la structure Cedar (actions, ressource, `context.input`), relu ligne à ligne pour les identités et pour l'effet cumulé des `permit`. Il est fiable si on lui donne les identités exactes (ARN STS) : l'expertise reste chez celui qui rédige.
- + L'analyse automatique attrape l'absurde (`ALLOW_ALL`, `DENY_ALL`), pas la trahison d'une intention : « aucun constat » ne veut pas dire « correct ».
- − Facturé à la rédaction (tokens du texte, avec la liste des 108 articles), quelques centimes par appel ; `--show` évite de refacturer.
- − La génération dépend du schéma des outils de la Gateway : elle exige un moteur et une Gateway déployés.
