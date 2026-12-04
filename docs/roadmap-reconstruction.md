# Feuille de route : reconstruction sur AgentCore (A → E)

Plan validé le 2026-11-30, après une séance de questions (décisions Q1 à Q32). Le but : reconstruire la dev **puis** la prod sur Amazon Bedrock AgentCore, maintenant que Bedrock est de nouveau disponible pour le compte, avec des coûts bornés, des garde-fous prouvés et une CI qui évalue avant de servir. Trois points de contrôle (①, ②, ③) attendent la validation de l'utilisateur.

## État

| Phase | Brique | Statut | PR / ADR |
|---|---|---|---|
| **A** | A1 Dépendances à jour ; A2 retrait de l'ancienne Lambda et de LangFuse en prod ; A3 scripts de cycle de vie pour AgentCore | ✅ | #57, #59, #60 ; ADR-0089 |
| **B** | B1 bootstrap, shared, account ; B2 dev complète ; B3 mesures réelles | ✅ | #61 |
| ① | Point de contrôle : seuils du garde-fou (Q28), rapport FinOps de référence (Q29), rendu de la page (Q30), annonce du démarrage (Q31) | ✅ validé | #69, #70 ; ADR-0092 |
| **C1** | Coûts bornés : coupe-circuit étendu au BFF, étiquettes de coût, anomalies (C1a) ; profils d'inférence d'application (C1b) ; alarmes AgentCore (C1c) ; test du coupe-circuit de bout en bout (C1d) | ✅ | #71–#75, #89 ; ADR-0093, 0094, 0095, 0100 |
| **C2** | Filtre d'attaques de prompt (détection), jeu adversarial, red team promptfoo ; C2b prompt durci ; C2c aucune appréciation | ✅ | #76, #78, #81, #82 ; ADR-0096 |
| Harness | CLAUDE.md, garde-fou des commandes, ruff, mesure de la recherche | ✅ | #77 ; ADR-0097 |
| **C3** | CI dev : candidat évalué avant la bascule de « live » | ✅ | #79 ; ADR-0098 |
| **C4** | Racines prod AgentCore, `deploy-prod` | ✅ | #80 ; ADR-0099 |
| ② | Point de contrôle : filtre en détection, CI, déroulé de `deploy-prod`, réglages prod | ✅ validé | — |
| **D1–D3** | Release, premier déploiement de la prod, vérifications | ✅ | #83–#86 |
| ③ | Point de contrôle avant de partager l'adresse | ✅ validé | — |
| après ③ | Nouvel essai de la page sur 429 ; évaluation robuste aux traces manquantes | ✅ | #87, #88, release #90 |
| **E2** | Banc de la recherche : 50 questions difficiles ; reranker écarté, extraits enrichis adoptés | ✅ | #91, #92 ; ADR-0101 |
| **E3** | Documentation complète : README, architecture en service, guide d'exploitation, journal §77–§83 | ✅ | #93 |
| **E4** | Nouvel audit Well-Architected : **80/100** (76 en octobre), maturité 4, aucun constat Critical ni High ([synthèse](audit/2026-12-02/README.md)) | ✅ | #93 |
| **E1** | Rapport FinOps à J+7 (FinOps Agent, console us-east-1) | ⏳ vers le 2026-12-08 | — |

## Ce qui a été appris en chemin

- **Les noms des politiques Cedar sont uniques dans le compte**, pas seulement dans leur moteur : le premier `deploy-prod` a échoué sur un moteur vide (#85).
- **Lambda échantillonne lui-même ses traces** (traçage actif) : une question sur vingt environ n'a aucun span, d'où la nouvelle tentative d'AgentCore Evaluations (#87).
- **Budgets réagit instantanément** quand on change le budget, avec la liste de rôles du moment : une seule modification par application de `account` (ADR-0100).
- **Un reranker peut ne rien apporter** : il fait entrer autant d'extraits dans les 4 premiers qu'il en fait sortir. Enrichir les extraits a fait mieux, et sans coût par question (ADR-0101).
- **Un jeu adversarial vérifie une propriété de sécurité**, pas une formule de refus : exiger la phrase exacte donnait 4 faux échecs sur 25 (ADR-0096).

## Pistes après la reconstruction

- **Corpus extérieur** (lois organiques, décisions du Conseil constitutionnel) : à cadrer d'abord (textes, outils, façon de citer, ADR).
- **Passage du filtre en blocage** : à décider sur le trafic réel (métrique `PromptAttacks`, confiance), avec des témoins plus nombreux.
- **Monter le nombre de questions simultanées** de la prod si le trafic le justifie (une ligne de Terraform).
