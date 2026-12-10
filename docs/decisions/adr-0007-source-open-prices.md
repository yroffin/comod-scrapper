# ADR 0007 — Open Prices remplace le scraping coursesu

- Statut : Accepté
- Date : 2026-12-11

## Contexte

La fonctionnalité `browse` lisait le catalogue du drive coursesu.com
(Super U) en HTML. Le site renvoie désormais HTTP 403 (Cloudflare) dès la
page du magasin. Le projet ne contourne pas les protections anti-bot, et
les mentions légales du site interdisent l'extraction de sa base.

Open Prices (prices.openfoodfacts.org, projet Open Food Facts) publie des
prix relevés en magasin par des contributeurs, dont environ 100 magasins
Super U, sous licence ODbL, via une API REST publique.

## Décision

- La source des prix est l'API Open Prices ; les fiches produit (nom,
  marque, image, catégories) sont celles d'Open Food Facts incluses dans
  ses réponses.
- La fonctionnalité `browse` et la dépendance `beautifulsoup4` sont
  supprimées.
- L'import vit dans la fonctionnalité `catalogue` (port `SourceDePrix`,
  adaptateur `infrastructure/openprices/`), car les fonctionnalités ne
  s'importent pas entre elles (ADR 0003).
- Identités : produit = EAN, magasin = `location_id` Open Prices,
  catégories = taxonomie OFF (`categories_tags`).
- Les collections PocketBase sont renommées `catalog_*`, collection des
  bots comprise (`courseu_bots` → `catalog_bots`, ce qui met à jour les
  noms cités par les ADR 0005 et 0006) ; les données coursesu sont purgées.
- Les réponses de l'API sont lues avec Pydantic (ADR 0003 :
  infrastructure uniquement), déclaré comme dépendance à la place de
  `beautifulsoup4`.

## Conséquences

- Plus de blocage ni de zone grise juridique ; données réutilisables à
  condition de citer la source (ODbL).
- Couverture dépendante des contributeurs : un magasin sans contribution
  n'a pas de prix (cas du Super U de Saint-Aubin-d'Aubigné au 2026-12-11).
  Contribuer ses tickets sur Open Prices alimente sa propre base.
- Prix datés au jour (pas d'heure), relevés ponctuels et non le catalogue
  complet d'un magasin.
- Schéma PocketBase : collecte rattachée à un magasin, référence du prix
  source pour un import rejouable.
