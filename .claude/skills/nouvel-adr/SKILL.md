---
name: nouvel-adr
description: Écrire un Architecture Decision Record (docs/adr/) pour une décision structurante du projet RAG. À utiliser quand un choix change l'architecture, la sécurité, les coûts, un contrat entre briques, ou écarte une option sérieuse.
---

# Écrire un ADR

Un ADR consigne **une** décision : contexte, décision, options écartées, conséquences. Il ne se modifie plus une fois
accepté : une décision qui le change crée un nouvel ADR qui le **précise**, le **modifie** ou le **remplace**.

## Quand en faut-il un ?
Oui : nouveau service ou nouvel accès AWS, nouvel appelant d'une brique, contrat changé (enveloppe, erreurs, SSM),
seuil de garde-fou, compromis coût/sécurité, option sérieuse écartée après mesure.
Non : correction de bug, renommage, mise à jour de dépendance sans changement de comportement.

## Étapes
1. Numéro : le plus grand de `docs/adr/` + 1 (`ls docs/adr | sort | tail -3`). Quatre chiffres.
2. Fichier `docs/adr/NNNN-<titre-en-kebab-case-sans-accents>.md`, à partir de `docs/adr/template.md`.
3. Remplir, en français, concret et vérifiable :
   - **En-tête** : statut (`Accepté`, et « précise / modifie / remplace ADR-XXXX » s'il y a lieu), date du jour
     (AAAA-MM-JJ), phase (ex. « Reconstruction (C2) »).
   - **Contexte** : le problème, les contraintes, les MESURES (chiffres, dates). Pas d'opinion sans preuve.
   - **Décision** : ce qui est fait, avec les noms réels (fichiers, ressources, rôles, seuils).
   - **Options écartées** : chaque option sérieuse et la raison, mesurée si possible.
   - **Conséquences** : `+` bénéfices, `-` coûts, risques, limites, dette assumée.
   - **Références** : ADR liés, sections d'`APPRENTISSAGE.md`, liens officiels.
4. Index `docs/adr/README.md` : ajouter la ligne à la fin du tableau (même format que les précédentes).
5. ADR précisés ou modifiés : NE PAS réécrire leur corps ; mettre à jour leur statut dans l'index seulement
   (ex. « Accepté, modifié par ADR-NNNN »).
6. Citer l'ADR là où la décision vit : commentaire du code ou du Terraform (`(ADR-NNNN)`), titre du commit,
   description de la PR.
