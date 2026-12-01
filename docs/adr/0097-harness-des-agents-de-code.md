# ADR-0097 — Harness des agents de code : consignes versionnées, garde-fou des commandes, lint, mesure de la recherche

| Statut | Date | Phase |
|---|---|---|
| Accepté (précise ADR-0040, ADR-0057, ADR-0068, ADR-0069) | 2026-12-01 | Reconstruction (hors phase) |

## Contexte

Le projet est écrit en grande partie par un agent de code : 125 des 204 commits de `develop` sont co-signés par Claude
(mesure du 2026-12-01). Un agent de code, c'est un modèle plus un **harness** : tout ce qui l'entoure. Le harness
se range en deux familles (Martin Fowler, *Harness engineering for coding agent users*) :
- les **guides**, qui orientent l'agent avant qu'il agisse : consignes, conventions, ADR ;
- les **capteurs**, qui vérifient après : lint, tests, CI, mesures.

Les capteurs existaient déjà : pre-commit et ses 18 hooks, `check_layer_identity.py`, des tests qui encodent des
règles d'architecture (`test_service.py` : pas de contenu dans les journaux), des garde-fous de qualité. Le
contrôle du 2026-12-01 a trouvé quatre trous :

1. **Les guides vivaient hors du dépôt.** Les règles qui comptent étaient dans la mémoire personnelle de l'agent
   et dans les conversations : le périmètre d'autonomie (dev oui, prod non), l'ordre des couches, l'enveloppe du
   Runtime, « pas de contenu dans les journaux ». Elles n'étaient ni versionnées, ni relues en PR, ni partagées.
   Le dépôt n'avait ni `CLAUDE.md` ni `AGENTS.md`, et `.claude/settings.json` contenait une seule règle.
2. **Rien ne bloquait techniquement un geste irréversible.** La règle « demander avant la prod ou une destruction »
   ne tenait que par la mémoire de l'agent, en pleine reconstruction (C1d : budget du compte volontairement à
   0,01 $).
3. **Le Python n'avait pas de lint.** Seul pytest le contrôlait. Un premier passage de ruff a trouvé 15 points, dont
   un vrai défaut : une ligne morte dans `call_api.py` qui utilisait trois noms indéfinis.
4. **La recherche n'avait pas de mesure à la demande sur le code servi.** `compare_embeddings.py` mesure Hit@k,
   mais sur Chroma, en local. La question « un reranker aiderait-il ? » (Q22) n'avait pas de chiffre.

## Décision

**Guides.**
- `CLAUDE.md` à la racine. Il contient ce qui ne se lit pas dans le code : les trois mondes du dépôt, les
  commandes, six invariants avec leur ADR, l'ordre des couches, le périmètre d'autonomie et la façon de travailler.
  Il renvoie aux ADR au lieu de les recopier.
- Deux compétences de projet dans `.claude/skills/` :
  - `ajouter-un-outil` : la liste de contrôle des quatre mondes qu'un outil traverse (Lambda, IAM,
    Gateway + Cedar, agent) et des contrôles en dev ;
  - `nouvel-adr` : quand en écrire un, et comment le numéroter, l'indexer et le citer.

**Capteurs.**
- `.claude/hooks/guard_bash.py`, un hook `PreToolUse` sur Bash déclaré dans `.claude/settings.json`. Il répond
  `ask` (confirmation humaine, quel que soit le mode de permission) dans ces cas :
  - `apply` hors de la dev (`envs/prod`, `account`, `shared`, `bootstrap`), par `-chdir`, par `cd`, par le
    répertoire courant ou par `apply-layer.sh` ;
  - toute destruction : `destroy`, `apply -destroy`, `env.sh down`, `everything.sh up|down` ;
  - les manipulations d'état : `state rm|mv|push`, `force-unlock` ;
  - les suppressions AWS : `aws … delete-*`, `s3 rm|rb` ;
  - un `git push --force` vers `develop` ou `main`.

  Il ne refuse jamais : la décision reste humaine. Il n'utilise que la bibliothèque standard, et il est testé
  (`tests/test_guard_bash.py`, 34 cas, dont le format de réponse attendu par Claude Code).
- **ruff** dans le groupe `dev`, avec sa version figée par `uv.lock`, comme hook pre-commit, donc aussi en CI
  (`--all-files`). Les règles retenues sont `E4, E7, E9, F, B, UP, I`. Les 15 points existants sont corrigés :
  - les `zip` deviennent `strict=True`, puisque leurs listes ont toujours la même longueur ;
  - deux imports inutiles sont retirés (`config.py`, `list_articles.py`) ;
  - les imports sont triés.
- `scripts/evaluate_retrieval.py <env>` mesure Hit@1, Hit@k et MRR@k avec le code de la Lambda d'outils
  (`rag_tools.tools`) et la configuration de la Lambda déployée (index, profil d'embedding, k). Il compte aussi les
  questions « rattrapables », c'est-à-dire hors des k premiers mais dans les `--depth` premiers : c'est le gain
  maximal qu'un reranker pourrait apporter. Il se lance à la demande, et `--min-hit-k` en fait un garde-fou.

## Mesure (dev, 2026-12-01, `retrieval_hard.json`, 17 questions dont 5 en anglais)

| Hit@1 | Hit@4 | MRR@4 | Rattrapables (rang 5 à 20) | Absents des 20 premiers |
|---|---|---|---|---|
| 14/17 | **17/17** | 0,91 | **0** | 0 |

Sur ce jeu, un reranker ne changerait pas ce que reçoit l'agent : le bon article est déjà dans les 4 passages. Il
pourrait au mieux faire passer trois réponses du rang 2 au rang 1 (`dissolution`, `rip`, `en-revision`). Le bench E2
(Q22) garde sa place, avec un jeu plus grand et plus dur. Il partira de ce chiffre et de cette commande.

## Options écartées

| Option | Raison |
|---|---|
| « Usine » d'agents (ticket → PR → merge → déploiement sans humain) | Projet mené seul et à but d'apprentissage : une usine sortirait le propriétaire de la boucle. Peu de volume à automatiser, et le risque est élevé (IAM, infra facturée, prod). |
| Hook qui **refuse** (`deny`) au lieu de demander | Les gestes visés sont parfois voulus (C1d, reconstruction). Le hook doit forcer une décision humaine, pas l'empêcher. |
| Vérificateur de types (mypy) dans la même PR | 11 erreurs dans `src/` au 2026-12-01 (`agent.py`, `memory.py`, `providers.py`, `errors.py`, `service.py`, `guardrail.py`). Les corriger touche le code servi, donc une nouvelle image et les garde-fous. C'est une dette mesurée, pour une brique dédiée. |
| `ruff format` sur tout le dépôt | Le style du dépôt est dense et aligné à la main. Un reformatage massif noierait l'historique (`git blame`) sans rien corriger. |
| Mesure de la recherche dans la CI à chaque PR | Elle appelle Bedrock (coût, identité de la CI en lecture seule) et dépend d'un environnement déployé. Elle se lance donc à la demande, ou dans le déploiement (C3). |
| `AGENTS.md` en plus de `CLAUDE.md` | Un seul agent est utilisé. Deux fichiers divergeraient. À reconsidérer si un autre outil arrive. |

## Conséquences

- \+ Les règles du projet sont versionnées, relues en PR et lues par tout agent qui ouvre le dépôt.
- \+ Un geste irréversible demande toujours une confirmation humaine, même en mode automatique.
- \+ Un capteur de plus (ruff), un vrai défaut corrigé, et une mesure de la recherche reproductible sur le code
  servi.
- \- `CLAUDE.md` peut dériver du code : il cite des fichiers et des ADR plutôt que de recopier des valeurs, et toute
  PR qui change un invariant doit le mettre à jour.
- \- Le hook repose sur des expressions régulières. Une commande construite autrement (variable, script tiers)
  peut lui échapper. Il complète les protections réelles (`prevent_destroy`, limites IAM, coupe-circuit), il ne
  les remplace pas.
- \- Le hook ne prend effet qu'au démarrage d'une session Claude Code ouverte sur un dépôt qui le contient, ou
  après un passage par le menu `/hooks`.

## Références

- [Martin Fowler — Harness engineering for coding agent users](https://martinfowler.com/articles/harness-engineering.html)
- [Addy Osmani — Agent Harness Engineering](https://addyosmani.com/blog/agent-harness-engineering/)
- ADR-0040 (outillage pre-commit), ADR-0057 (CI des PR), ADR-0068 et ADR-0069 (cycle de vie), ADR-0086 et ADR-0092
  (garde-fou de qualité).
