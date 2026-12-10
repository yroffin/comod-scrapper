# ADR 0004 — Interface utilisateur avec NiceGUI

- Statut : Accepté
- Date : 2026-12-10

## Contexte

Le projet scrapper a besoin d'une interface graphique simple : lancer des
traitements, suivre leur avancement, consulter les résultats. Elle doit
être écrite en Python uniquement, sans code JavaScript à maintenir, et
respecter la règle de dépendance (ADR 0003) : l'interface est un
adaptateur, pas un endroit où vit la logique métier.

## Options étudiées

- NiceGUI : interface web en Python, pilotée par événements, construite
  sur FastAPI. Peut aussi s'ouvrir dans une fenêtre native.
- Streamlit : très rapide pour un tableau de bord, mais ré-exécute le
  script entier à chaque interaction, ce qui pousse à mélanger état
  d'affichage et logique. Incompatible avec ADR 0003.
- Flet : bureau, web et mobile avec le même code. Écarté tant qu'il n'y
  a pas de besoin mobile ou d'appli de bureau installable.
- PySide6 : appli de bureau native complète, mais nettement plus lourde
  à écrire et à maintenir pour ce besoin.

## Décision

L'interface utilisateur est réalisée avec NiceGUI.

Organisation :
- Le code d'interface vit uniquement dans
  `src/scrapper/<fonctionnalité>/infrastructure/ui/`.
- L'assemblage (création des adaptateurs, des cas d'usage, enregistrement
  des pages, `ui.run()`) se fait dans un seul point d'entrée :
  `src/scrapper/main.py`. C'est le seul endroit qui connaît toutes les
  implémentations concrètes.

Règles pour une page :
- Une page affiche, appelle un cas d'usage et notifie le résultat.
  Elle ne contient aucune règle métier, aucune requête vers une base,
  aucun appel HTTP ni aucune requête de scraping : tout accès externe
  passe par un cas d'usage et ses adaptateurs.
- Les cas d'usage sont fournis à la page en paramètre (injection), jamais
  importés comme instances globales.
- Les erreurs métier (`DomainError` et ses sous-classes) sont interceptées
  dans la page et converties en message pour l'utilisateur
  (`ui.notify`). Les autres erreurs ne sont pas masquées.
- Les données affichées sont des objets du domaine ou des vues construites
  à partir d'eux ; aucun dict brut ne circule entre une page et un cas
  d'usage.
- Un traitement long ou bloquant (scraping, export, traitement d'un gros
  volume) est lancé via `run.io_bound` ou `run.cpu_bound` pour ne pas
  figer l'interface ; la page affiche un état « en cours » pendant ce temps.
- `app.storage` sert uniquement à l'état d'affichage (préférences,
  filtres, onglet actif), jamais à stocker des données métier ni des
  résultats de scraping.

## Mise en application

- import-linter interdit `nicegui` dans `domain/` et `application/`
  (contrat `forbidden` dans `pyproject.toml`).
- Toute nouvelle page est ajoutée sous `infrastructure/ui/` de sa
  fonctionnalité et enregistrée dans `main.py`.
- Les règles d'affichage testables (ce qui s'affiche selon l'état) sont
  couvertes par les tests du domaine et des cas d'usage ; les pages
  peuvent être testées avec le plugin pytest fourni par NiceGUI pour les
  parcours importants.

## Conséquences

- Les cas d'usage restent testables sans interface ; l'interface peut être
  remplacée (Flet, API REST + front séparé, simple CLI) sans toucher au
  métier.
- NiceGUI tourne sur FastAPI : une API REST pourra être ajoutée plus tard
  dans le même processus si besoin.
- L'interface s'utilise dans un navigateur. Pour une appli de bureau
  installable ou un usage mobile, cet ADR sera remplacé par un nouveau.
- L'application doit tourner en continu comme un serveur ; pas de simple
  script lancé à la demande.