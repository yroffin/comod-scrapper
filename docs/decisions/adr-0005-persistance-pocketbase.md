# ADR 0005 — Persistance du catalogue dans PocketBase

- Statut : Accepté
- Date : 2026-12-10

## Contexte

Le scraper doit conserver les données du catalogue (magasins, catégories,
produits, relevés de prix, collectes) pour suivre les prix dans le temps.
Une instance PocketBase existe déjà avec les collections `courseu_*`.
L'ADR 0003 impose que le métier ne dépende d'aucune technologie de
stockage.

## Décision

- Les données du catalogue sont stockées dans **PocketBase 0.23**, via son
  API REST.
- L'accès passe uniquement par les ports (Protocol) de
  `catalogue/domain/ports.py` ; l'implémentation vit dans
  `catalogue/infrastructure/pocketbase/`. Aucun identifiant technique
  PocketBase ne sort de l'adaptateur.
- Client HTTP : `requests`, déjà utilisé par le projet. Pas de SDK : le SDK
  Python de PocketBase n'est pas officiel, et l'API utilisée est réduite
  (authentification, liste, lecture, création, modification).
- L'application s'authentifie comme un enregistrement de la collection auth
  `courseu_bots` ; les identifiants viennent de l'environnement (ADR 0002).
- Le schéma de référence est le bloc JSON de `docs/specs/catalogue.md` ;
  les tests d'intégration l'importent dans un PocketBase jetable (docker,
  version figée 0.23.12).

## Conséquences

- Contraintes de PocketBase à absorber dans l'adaptateur : pas de nombre ni
  de booléen « vide » (0 / false), textes et dates vides en `""`, dates à la
  milliseconde, un nombre obligatoire refuse 0.
- Avec un jeton expiré, une liste renvoie 200 et zéro résultat (les règles
  d'accès filtrent) au lieu de 401 : le jeton doit être renouvelé avant son
  expiration.
- Aucune suppression via l'API (`deleteRule = null`) : les tests vident les
  collections en superutilisateur.
- Changer de stockage (par exemple PostgreSQL) ne touche que
  `catalogue/infrastructure/` ; les fakes en mémoire et les tests de cas
  d'usage restent valables.
- Les tests d'intégration demandent docker ; ils sont exclus du pre-commit
  et lancés avec `pytest -m integration`.
