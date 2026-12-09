# Migration de <scrapper/coursesu_produits.py> vers l'architecture (ADR 0003)

## Pourquoi
Le script est hors de src/scrapper/ : ni import-linter ni les règles
d'architecture ne s'y appliquent.

## Objectif
Même comportement qu'avant, réorganisé selon ADR 0003 :
- règles métier → <fonctionnalité>/domain/
- orchestration → <fonctionnalité>/application/
- I/O (fichiers, API, base, arguments CLI) → <fonctionnalité>/infrastructure/
- point d'entrée déclaré dans pyproject.toml ([project.scripts])

## Critères d'acceptation
- QUAND on lance la nouvelle commande avec les mêmes entrées, ALORS la
  sortie est identique à celle de l'ancien script.
- ruff, mypy --strict, lint-imports et pytest passent.
- La fonctionnalité est ajoutée aux trois contrats import-linter.
- L'ancien script est supprimé.

## Hors périmètre
- Aucune nouvelle fonctionnalité, aucun changement de comportement.
- Si un bug est trouvé, le signaler sans le corriger.