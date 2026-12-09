# ADR 0003 — Règle de dépendance (Clean Architecture)

- Statut : Accepté
- Date : 2026-12-10

## Contexte

Le code est en partie généré par des agents IA. Sans règle explicite et
vérifiée, ils placent la logique là où c'est le plus rapide (route FastAPI,
requête SQLAlchemy, script) et couplent le métier aux frameworks. Python
n'impose aucune frontière entre modules : tout peut importer tout. Le code
devient difficile à tester et chaque itération casse la précédente.

## Décision

Le code est organisé par fonctionnalité, sous `src/scrapper/<fonctionnalité>/`,
et chaque fonctionnalité est découpée en trois couches :

- `domain/` : entités (`@dataclass(frozen=True)` ou classes simples),
  règles métier, exceptions métier, ports (`typing.Protocol`).
  Python standard uniquement : aucun import de fastapi, sqlalchemy,
  pydantic, httpx, requests ni d'aucune librairie d'I/O.
- `application/` : cas d'usage, un par classe ou fonction, nommés selon
  le vocabulaire des specs (`AnnulerReservation`). Dépend uniquement de
  `domain/`. Les ports sont reçus par le constructeur, jamais importés
  comme instances globales.
- `infrastructure/` : routes API, schémas Pydantic, adaptateurs de
  persistance, clients d'API externes, configuration. Implémente les
  ports. Peut dépendre de tout.

Les dépendances pointent uniquement vers l'intérieur :
infrastructure → application → domain.

Les fonctionnalités ne s'importent pas entre elles directement. Un besoin
partagé passe par un module `shared/` (types et utilitaires sans logique
métier) ou fait l'objet d'un nouvel ADR.

Pydantic reste aux bords : il valide les entrées et sorties de l'API et la
configuration, puis les données sont converties en objets du domaine avant
d'appeler un cas d'usage.

## Mise en application

- import-linter vérifie trois contrats déclarés dans `pyproject.toml` :
  - `layers` : ordre infrastructure → application → domain dans chaque
    fonctionnalité ;
  - `forbidden` : aucun framework ni librairie d'I/O dans `domain/` ;
  - `independence` : aucun import direct entre fonctionnalités.
- `lint-imports` tourne en pre-commit et en CI ; un échec bloque le commit
  et la merge request.
- mypy --strict vérifie que les adaptateurs respectent bien les Protocol
  du domaine.
- Toute nouvelle fonctionnalité est ajoutée aux trois contrats dans le même
  commit que sa création.
- Toute exception à cette règle passe par un nouvel ADR, jamais par un
  `ignore_imports` ajouté sans justification.

## Conséquences

- Le domaine et les cas d'usage se testent avec pytest sans base de données,
  sans serveur et sans mock de framework : de simples fakes qui
  implémentent les Protocol suffisent.
- Changer de framework web ou de persistance (par exemple PocketBase vers
  PostgreSQL) ne touche que `infrastructure/`.
- Plus de fichiers et une conversion Pydantic → domaine aux bords ; coût
  accepté en échange de la stabilité entre itérations.
- Une fonctionnalité CRUD pure, sans règle métier, peut se limiter à
  `infrastructure/`, à condition de le signaler dans sa spec. Elle rejoint
  la structure complète dès qu'une règle métier apparaît.