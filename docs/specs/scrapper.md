# Spec — Scrapper Coursesu

Spécification de la fonctionnalité `browse` (`src/scrapper/browse/`), exposée
par la commande `coursesu-produits`. Elle décrit le comportement réel.

## Objet

Lister les produits d'un rayon d'un drive Coursesu (Super U) avec nom, prix,
prix à l'unité, promotion, disponibilité, URL et image. Le résultat sort sur la
sortie standard (texte ou JSON), dans un CSV

Usage personnel et faible volume uniquement (voir « Contraintes »).

## Périmètre

- Un seul magasin par exécution, désigné par le slug de sa page drive.
  Valeur par défaut : `drive-superu-saintaubindaubigne`
  (Super U ST AUBIN D AUBIGNÉ, storeID 35134).
- Un seul rayon par exécution, désigné par son slug (ex. `epicerie-sucree`).
- Hors périmètre : la recherche plein texte, les fiches produit détaillées,
  la comparaison entre magasins, la planification des exécutions.

## Interface en ligne de commande

```
coursesu-produits [RAYON] [options]
```

| Argument / option | Défaut | Effet |
|---|---|---|
| `RAYON` (positionnel, facultatif) | — | Slug du rayon à lire. Absent : liste les rayons. |
| `--rayons` | faux | Liste les rayons (slug et libellé) au lieu de lire un rayon. |
| `--pages N` | 1 | Nombre de pages de 18 produits à lire. Plafonné à 20. |
| `--magasin SLUG` | `drive-superu-saintaubindaubigne` | Slug de la page drive du magasin. |
| `--csv FICHIER` | — | Écrit les produits en CSV (UTF-8). Prioritaire sur `--json`. |
| `--json` | faux | Écrit les produits en JSON (indenté, UTF-8 non échappé) sur stdout. |
| `--produit ID` | — | Ne garde que le produit d'identifiant `ID` dans la sortie. |

Les messages de suivi (magasin, nombre de produits, fichiers écrits,
avertissements) sortent sur stderr, préfixés par `# `. Les données sortent
sur stdout.

## Déroulement

1. **Choix du magasin.** `GET /<slug-magasin>`. Le serveur fixe le magasin
   dans les cookies de session ; sans cette étape les pages rayon n'ont pas
   de prix. Le script relève :
   - le storeID : première occurrence de `storeID=<chiffres>` dans le HTML ;
   - le nom du magasin : partie du `<title>` avant ` - `, où `Drive ` est
     remplacé par `Super U `.
   Il affiche `# Magasin : <nom> (storeID <id ou ?>)`.
2. **Mode rayons** (si `--rayons` ou pas de `RAYON`). Nouveau
   `GET /<slug-magasin>`, puis collecte des liens `a[href*="/c/"]` dont le
   chemin se termine par `/c/<slug>` (`[a-z0-9-]+`). Dédoublonnage par slug,
   ordre d'apparition conservé. Chaque rayon est affiché `slug<TAB>libellé`.
3. **Mode produits.** Lecture des pages `GET /c/<rayon>` (page 1) puis
   `GET /c/<rayon>?page=N` (N ≥ 2), dans la limite de `min(--pages, 20)` :
   - sur la page 1, le libellé du rayon est pris dans le premier `<h1>` ;
   - le total de produits est lu dans `p.plp-products-count` (tous les
     non-chiffres sont retirés, « 3 761 produits » → 3761) ; le nombre de
     pages réel en est déduit (arrondi supérieur de total / 18) et affiché
     une fois ;
   - la lecture s'arrête dès qu'une page ne contient aucun produit ou que la
     dernière page réelle est atteinte.
4. **Post-traitement** : avertissement « aucun prix », puis sortie.

## Extraction d'un produit

Chaque produit est un `li.grid-tile` dans `#search-result-items`. La « tuile »
est `.product-tile` à l'intérieur, ou le `li` lui-même à défaut.

| Champ | Type | Source |
|---|---|---|
| `id` | str | `li[data-product-id]`, sinon `tuile[data-itemid]`, sinon `/(\d+).html` dans l'URL du produit, sinon chaîne vide. |
| `ean` | str \| None | `tuile[data-item-ean]`. |
| `nom` | str | Texte de `.name-link`, sinon `.product-name`, sinon chaîne vide. |
| `prix` | float \| None | Attribut `data-item-price` du premier élément qui le porte ; virgule convertie en point ; `None` si absent ou non numérique. |
| `prix_unite` | str \| None | Texte de `.product-pricing .unit-info`, sinon `.unit-info`. |
| `promo` | str \| None | Texte de `.promotion-tooltip-first`, sinon `.promotion-block-info`. |
| `disponible` | bool | Vrai si un `.product-button__bag` existe et n'a pas l'attribut `disabled`. |
| `url` | str | `href` de `a.product-tile-link`, préfixé par `https://www.coursesu.com` s'il est relatif. |

## Sorties

- **Texte** (défaut) : une ligne par produit,
  `id<TAB>prix<TAB>dispo|indispo<TAB>nom  (prix_unite)  [promo]`.
  Prix au format `12.34 €` aligné à droite sur 9 caractères, `?` si inconnu.
  `[promo]` seulement s'il y a une promotion.
- **JSON** (`--json`) : liste d'objets avec les champs du tableau ci-dessus.
- **CSV** (`--csv`) : en-tête = noms des champs, une ligne par produit.
  Sans produit, le fichier ne contient que l'en-tête `id`. Message
  `# N produits écrits dans FICHIER`.
- **Avertissement** : si au moins un produit est retenu et qu'aucun n'a de
  prix, message `# Attention : aucun prix, le magasin n'a pas été pris en
  compte.`

## Contraintes et comportement réseau

- **Politesse** : au moins 500 ms entre deux requêtes HTTP.
  Délai de 30 s par requête. Au plus 20 pages par rayon.
- **robots.txt** : seules les URL `/<slug-magasin>`, `/c/<rayon>` et
  `?page=N` sont appelées. Les endpoints `/on/demandware.store/…`,
  `/recherche`, `?q=`, `?start=`, `?format=` ne sont jamais utilisés.
- **Anti-bot** : aucune protection n'est contournée. Une réponse HTTP 403,
  ou la présence de `cf-error-details` dans les 20 000 premiers caractères,
  lève `Bloque` ; le script s'arrête avec un code de sortie non nul et le
  message `Bloqué : … Le site refuse ce client ; ce script ne contourne pas
  la protection.` Les produits déjà lus ne sont pas sortis.
- Toute autre réponse HTTP en erreur (4xx/5xx) lève une exception.
- En-têtes envoyés : User-Agent Chrome/Linux fixe,
  `Accept-Language: fr-FR,fr;q=0.9`, `Accept: text/html,application/xhtml+xml`.
- **Mentions légales** : l'extraction de la base du site et la
  reproduction hors usage privé sont interdites ; le script est réservé à
  un usage personnel.

## Organisation du code

Fonctionnalité `browse`, découpée selon l'ADR 0003 :

- `domain/` : entités `Magasin`, `Rayon`, `Produit`, `PageRayon`, exception
  `Bloque` ; règles `pages_a_lire` (plafond 20), `nombre_pages` (18 par
  page), `aucun_prix`, `filtrer_par_id` ; ports `CatalogueMagasin` et
  `Journal`.
- `application/` : cas d'usage `ChoisirMagasin`, `ListerRayons`,
  `ListerProduits` (pagination et message de progression).
- `infrastructure/` : `CoursesuHttp` (client HTTP, pause, détection du
  blocage ; implémente `CatalogueMagasin`), `html_coursesu` (lecture du
  HTML), `sortie` (texte, JSON, CSV, `JournalStderr`), `cli` (arguments,
  point d'entrée `coursesu-produits` déclaré dans `pyproject.toml`).

## Dépendances

Python 3.10+, `requests`, `beautifulsoup4` (versions figées dans
`requirements.txt`, outils de développement dans `requirements-dev.txt`),
parseur `html.parser`.

## Points ouverts

Écarts constatés entre le code et l'intention apparente, à trancher :

- Le libellé du rayon (premier `<h1>` de la page 1) est lu mais n'est
  utilisé dans aucune sortie.
- Le mode rayons recharge la page du magasin déjà chargée par le choix du
  magasin : deux requêtes identiques.
- `--rayons` avec un `RAYON` ignore le rayon sans prévenir.
- `--pages` au-delà de 20 est ramené à 20 sans message.
- `--produit` ne filtre qu'après lecture de toutes les pages demandées.
- Les liens de rayon terminés par `/` (`/c/<slug>/`) ne sont pas retenus.
- La section « Objet » mentionne une image, qui n'est pas extraite (hors
  périmètre pour l'instant).

## Critères d'acceptation

Testables hors ligne sur des pages HTML enregistrées (`parse_page`) ou avec
un faux client HTTP (`tests/browse/test_criteres_spec.py`). Les sorties
complètes de la commande (stdout, stderr, code de sortie, fichiers, URL
appelées) sont figées dans `tests/browse/golden/`.

- Une tuile avec `data-item-price="2,49"` donne `prix == 2.49`.
- Une tuile sans `.product-button__bag`, ou avec ce bouton `disabled`,
  donne `disponible == False`.
- `p.plp-products-count` « 3 761 produits » donne un total de 3761.
- Deux requêtes successives sont espacées d'au moins `PAUSE_S`.
- Le mode rayons ne renvoie chaque slug qu'une fois.
- Aucune URL appelée ne correspond à un motif interdit par robots.txt.
