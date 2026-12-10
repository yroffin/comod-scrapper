# Spec — Catalogue Super U : données et import Open Prices (fonctionnalité `catalogue`)

## Rôle

Donner à l'application un accès typé aux données du catalogue stockées dans
PocketBase (magasins, catégories, produits, relevés de prix, collectes),
sans que le reste du code connaisse PocketBase, et alimenter ces données
depuis Open Prices (commande `scrapper-import`, ADR 0007).

## Emplacement

Fonctionnalité `src/scrapper/catalogue/` (ADR 0003) :

- `domain/` : entités, valeurs, ports (Protocol), erreurs, arborescence des
  catégories (`arborescence.py`), produits avec leur dernier prix
  (`produits.py`), source de prix externe et règles d'import (`source.py`).
- `application/` : cas d'usage.
- `infrastructure/pocketbase/` : adaptateurs qui implémentent les ports
  (`client`, `conversions`, `depots`, `config`, `erreurs`, `fabrique`).
- `infrastructure/openprices/` : client de l'API Open Prices (`client`,
  implémente `SourceDePrix`) et lecture des réponses avec Pydantic
  (`modeles`).
- `infrastructure/cli.py` : commande `scrapper-import`.
- `infrastructure/horloge.py` : horloge système.
- `infrastructure/ui/` : pages `/catalogue` et `/catalogue/<slug>`
  (docs/specs/ui.md).

Persistance : PocketBase v0.40.6 (ADR 0005), authentification par jeton
(ADR 0006).

## Vocabulaire et correspondance

| Domaine        | Collection PocketBase  | Identité métier         |
|----------------|------------------------|-------------------------|
| Magasin        | catalog_stores         | `store_id`              |
| Categorie      | catalog_categories     | `slug`                  |
| Produit        | catalog_products       | `product_id`            |
| ReleveDePrix   | catalog_prices         | aucune (append-only)    |
| Collecte       | catalog_scrape_runs    | identifiant opaque      |

Les identifiants techniques PocketBase (`id` à 15 caractères) ne sortent pas
de l'adaptateur. Le domaine désigne un magasin, une catégorie ou un produit
par son identité métier ; l'adaptateur résout les relations.
Une collecte est désignée par un `CollecteId` opaque fourni par l'adaptateur.

## Modèle du domaine

- Magasin : store_id (obligatoire) ; nom, slug, ville.
- Categorie : slug (obligatoire) ; nom, slug du parent.
- Produit : product_id, slug de catégorie (obligatoires) ; ean, nom, marque,
  url d'image, mode de prix, première vue, dernière vue.
- ReleveDePrix : product_id, store_id, prix, date du relevé (obligatoires) ;
  promo (texte libre), disponible, CollecteId, référence source
  (`source_ref` : identifiant du prix Open Prices).
- Collecte : CollecteId, store_id du magasin importé, début (obligatoires) ;
  fin, nombre de pages, nombre de produits, statut.

### Correspondance des valeurs énumérées

| Domaine                  | PocketBase                          |
|--------------------------|-------------------------------------|
| ModeDePrix.A_LA_PIECE    | unit_label : `à la pièce`           |
| ModeDePrix.AU_KILO       | unit_label : `prix au kilo`         |
| StatutCollecte.OK        | status : `ok`                       |
| StatutCollecte.BLOQUE    | status : `bloqué`                   |
| StatutCollecte.ERREUR    | status : `erreur`                   |
| StatutCollecte.EN_COURS  | `ended_at` vide (pas de valeur PB)  |

### Règles de valeur

- Les prix sont des `Decimal` à 2 décimales, jamais des float dans le domaine.
  Un prix doit être strictement positif (PocketBase refuse 0 sur un champ
  nombre obligatoire) ; sinon `ValeurInvalide`. Lecture : arrondi à 2
  décimales (ROUND_HALF_UP).
- Le prix d'un relevé s'interprète selon le mode de prix de son produit :
  prix de l'unité pour `A_LA_PIECE`, prix du kilo pour `AU_KILO`.
- Toutes les dates sont en UTC et avec fuseau (`datetime` aware), sinon
  `ValeurInvalide`. PocketBase stocke à la milliseconde : l'adaptateur
  tronque les dates à la milliseconde à l'écriture.
- Les entités sont immuables (`@dataclass(frozen=True)`).

### Erreurs

Toutes les erreurs du domaine héritent de `DomainError`
(`src/scrapper/shared/erreurs.py`).

- `ReferenceInconnue` (domaine) : une entité référencée n'existe pas.
- `TransitionInvalide` (domaine) : `terminer` avec le statut `EN_COURS`.
- `ValeurInvalide` (domaine) : identité ou catégorie vide, prix ≤ 0 ou à
  plus de 2 décimales, date sans fuseau UTC.
- `DonneeInvalide` (infrastructure) : donnée PocketBase non convertible
  vers le domaine.
- `DepotIndisponible` (infrastructure) : PocketBase injoignable ou en erreur.
- `EcritureRefusee` (infrastructure) : PocketBase refuse la requête
  (400 validation, 403 droits).
- `ConfigurationManquante`, `JetonRefuse`, `JetonExpire` (infrastructure) :
  voir « Connexion et sécurité ».

Les erreurs d'infrastructure héritent de `ErreurInfrastructure`
(`catalogue/infrastructure/pocketbase/erreurs.py`), et non de `DomainError`.

## Ports (opérations disponibles)

MagasinRepository

- `get(store_id) -> Magasin | None`
- `enregistrer(magasin)` : crée ou met à jour selon `store_id`.

CategorieRepository

- `get(slug) -> Categorie | None`
- `lister() -> list[Categorie]`
- `enregistrer(categorie)` : crée ou met à jour selon `slug`.

ProduitRepository

- `get(product_id) -> Produit | None`
- `lister_par_categorie(slug) -> list[Produit]`
- `enregistrer(produit)` : crée ou met à jour selon `product_id`.
- `compter() -> int`

PrixRepository

- `ajouter(releve)` : ajoute toujours un nouveau relevé, ne modifie jamais
  un relevé existant.
- `dernier(product_id, store_id) -> ReleveDePrix | None`
- `dernier_tous_magasins(product_id) -> ReleveDePrix | None` : le relevé le
  plus récent du produit, quel que soit le magasin.
- `historique(product_id, store_id) -> list[ReleveDePrix]`, du plus récent
  au plus ancien.
- `references_source(store_id) -> set[str]` : les `source_ref` non vides
  des relevés du magasin ; ensemble vide si le magasin est inconnu.

CollecteRepository

- `demarrer(store_id, debut) -> CollecteId` : `ended_at` vide,
  statut vide côté PocketBase, `EN_COURS` côté domaine.
- `terminer(id, fin, pages, nb_produits, statut)` : statut parmi
  `OK`, `BLOQUE`, `ERREUR` ; `EN_COURS` est refusé.
- `abandonner(id, fin)` : statut `ERREUR`, compteurs laissés vides.
- `non_terminees() -> list[Collecte]` : toutes les collectes sans `ended_at`.
- `derniere_terminee() -> Collecte | None`
- `en_cours() -> Collecte | None` : la plus récente des collectes non
  terminées.
- `recentes(limite) -> list[Collecte]`, de la plus récente à la plus ancienne
  (date de début).

`terminer` et `abandonner` sur une collecte inconnue lèvent
`ReferenceInconnue`.

Aucune opération de suppression (cohérent avec `deleteRule = null`).

## Cas d'usage

DemarrerCollecte (`catalogue/application/`)

- Reçoit `CollecteRepository`, `MagasinRepository` et une `Horloge`.
  Appel : `(store_id) -> CollecteId`.
- Une seule collecte peut être en cours à la fois.
- Le magasin est vérifié en premier : inconnu, `ReferenceInconnue` est
  levée et rien n'est modifié (aucune orpheline abandonnée).
- Au démarrage, toute collecte sans `ended_at` est considérée comme
  orpheline (arrêt brutal du scraper) : elle est abandonnée avec
  `fin` = date de démarrage de la nouvelle collecte.
- La nouvelle collecte est ensuite démarrée.
- La règle vit dans le cas d'usage, pas dans l'adaptateur : le dépôt
  fournit les opérations, le cas d'usage décide.

ListerCategories (`catalogue/application/`)

- Reçoit `CategorieRepository`.
- Renvoie les catégories en arborescence triée : `list[NoeudCategorie]`,
  les racines, chaque nœud portant sa `Categorie` et ses enfants.

ListerProduitsDeCategorie (`catalogue/application/`)

- Reçoit `CategorieRepository`, `ProduitRepository`, `PrixRepository` et
  `MagasinRepository`. Appel : `(slug) -> ProduitsDeCategorie`.
- Catégorie inconnue : `ReferenceInconnue`.
- Périmètre : les produits de la catégorie et de tous ses descendants, tous
  niveaux confondus, d'après l'arborescence (« Arborescence des
  catégories ») construite sur `CategorieRepository.lister()`. Une lecture
  `lister_par_categorie` par catégorie du sous-arbre.
- Pour chaque produit, le prix le plus à jour est son dernier relevé tous
  magasins confondus (`dernier_tous_magasins`) ; `None` si le produit n'a
  aucun relevé. Le magasin du relevé est lu une seule fois par `store_id`
  (`MagasinRepository.get`) ; `None` s'il est inconnu.
- Résultat, types nommés du domaine (`domain/produits.py`) :
  - `ProduitsDeCategorie` : la `Categorie` demandée, son libellé et
    `produits: tuple[ProduitAvecPrix, ...]` ;
  - `ProduitAvecPrix` : `produit`, `categorie` (la `Categorie` du produit,
    pour afficher son libellé), `releve: ReleveDePrix | None`,
    `magasin: Magasin | None`.
- Libellé d'un produit : son nom ; à défaut, son `product_id`.
- Tri sur le libellé du produit, sans casse ni accents (`cle_de_tri`), puis
  sur `product_id`.
- Un produit n'apparaît qu'une fois (il n'a qu'une catégorie).
- Limite connue : une requête de prix par produit (PocketBase ne sait pas
  renvoyer le dernier relevé de chaque produit en une requête sans
  modifier le schéma, hors périmètre).

### Arborescence des catégories (`domain/arborescence.py`)

- Une catégorie est rangée sous son parent. Sans parent, ou avec un parent
  absent de la liste, elle est à la racine : aucune catégorie n'est perdue.
- Une boucle de parents (A parent de B, B parent de A) n'a pas de racine :
  la première catégorie de la boucle, dans l'ordre de tri, devient racine.
- Libellé : le nom de la catégorie ; à défaut, son slug.
- Tri à chaque niveau sur le libellé, sans casse ni accents (« Boissons »,
  « Crèmerie », « épicerie »), puis sur le slug en cas d'égalité.
- `descendants()` : (niveau, nœud) de tous les descendants, en profondeur,
  dans l'ordre d'affichage ; enfants directs au niveau 1.
- `sous_arbre()` : la catégorie du nœud puis tous ses descendants.
- `trouver(arborescence, slug)` : le nœud d'une catégorie à n'importe quel
  niveau ; `None` si elle est absente.

## Import Open Prices

Source : API publique Open Prices (`https://prices.openfoodfacts.org/api/v1`),
lecture seule, sans authentification ; données sous licence ODbL (ADR 0007).

### Commande `scrapper-import`

```
scrapper-import --magasin ID [--magasin ID ...] [--depuis AAAA-MM-JJ]
scrapper-import --lister-magasins [--marque "Super U"] [--ville TEXTE]
```

| Option | Défaut | Effet |
|---|---|---|
| `--magasin ID` (répétable) | — | `location_id` Open Prices à importer ; obligatoire hors `--lister-magasins`. |
| `--depuis AAAA-MM-JJ` | tout l'historique | Seulement les prix datés de ce jour ou après. |
| `--lister-magasins` | faux | Affiche `id<TAB>nom<TAB>ville<TAB>nb prix` des lieux de la marque, du plus fourni au moins fourni ; n'appelle pas PocketBase. |
| `--marque` | `Super U` | Marque OSM des lieux listés. |
| `--ville TEXTE` | — | Lieux dont la ville contient ce texte. |

- La connexion PocketBase se fait comme pour l'interface (`POCKETBASE_URL`,
  `POCKETBASE_BOT_TOKEN`).
- Suivi sur stderr préfixé par `# ` ; par magasin : prix importés, produits
  et catégories créés, pages lues, prix ignorés par motif, erreur éventuelle.
- Code de sortie 1 si la connexion échoue ou si au moins un magasin est en
  erreur ; les autres magasins sont importés quand même.

### ImporterPrix (`catalogue/application/importer_prix.py`)

- Reçoit une `SourceDePrix`, les dépôts (`DepotsCatalogue`) et une
  `Horloge`. Appel : `(lieu_id, depuis) -> BilanImport`.
- Lieu inconnu de la source, ou source indisponible à sa lecture : rien
  n'est écrit, le bilan porte l'erreur.
- Sinon : le lieu est enregistré comme `Magasin` (store_id = id du lieu,
  nom = `osm_name`, ville = `osm_address_city`, slug vide), puis une
  collecte démarre (`DemarrerCollecte`).
- Les prix sont lus page par page (100 par page, du plus ancien au plus
  récent). Les `source_ref` déjà présents pour le magasin sont lus une fois
  au début.
- Prix ignorés, comptés par motif (`Motif`), dans cet ordre :
  type autre que `PRODUCT` ou sans code-barres ; devise autre que `EUR` ;
  prix absent ou nul après arrondi au centime ; `duplicate_of` renseigné ;
  `source_ref` déjà présent.
- Prix retenu :
  - catégories : chaîne tirée de `categories_tags` (voir ci-dessous) ; seuls
    les tags absents du dépôt sont créés ; un tag existant garde son parent ;
  - produit : `product_id` = `ean` = code-barres ; nom de la fiche Open Food
    Facts, sinon nom saisi avec le prix ; marque, image ; mode `A_LA_PIECE` ;
    première vue = la plus ancienne et dernière vue = la plus récente des
    dates connues ; un produit existant garde sa catégorie, sauf s'il est
    `non-classe` et que le prix apporte des catégories ;
  - relevé : prix arrondi au centime (ROUND_HALF_UP), date du prix à
    00:00 UTC, `disponible` vrai, collecte, `source_ref` = id du prix ;
    `promo` = « remise », suivi de ` (<type>)` et de `, prix barré X €`
    s'ils sont connus ; vide sans remise.
- Fin : collecte `OK` avec `pages` = pages lues et `nb_produits` = relevés
  ajoutés. `SourceIndisponible` pendant la lecture : collecte `ERREUR`, les
  relevés déjà ajoutés restent, le bilan porte l'erreur. Toute autre
  exception termine la collecte en `ERREUR` puis est propagée.

### Catégories (taxonomie Open Food Facts)

- `categories_tags` est lue dans l'ordre, doublons retirés : chaque tag a
  pour parent le précédent ; le dernier est la catégorie du produit.
- Slug = le tag tel quel (`en:meat-analogues`) ; nom = le tag sans préfixe
  de langue, tirets remplacés par des espaces (`meat analogues`).
- Sans tag : catégorie racine `non-classe` (« Non classé »).
- Limite connue : Open Food Facts ne garantit pas que `categories_tags` va
  du plus général au plus précis (ex. `en:groceries` en dernier) ; certains
  produits sont donc rangés dans une catégorie trop large.

### Client Open Prices (`infrastructure/openprices/client.py`)

- `GET /locations/<id>` (404 : lieu inconnu), `GET /locations?osm_brand=…
  &osm_address_city__like=…&order_by=-price_count`, `GET /prices?
  location_id=…&order_by=date&date__gte=…`, pages de 100 (`page`, `size`)
  jusqu'à `pages`.
- User-Agent `comod-scrapper/<version>`, sans donnée personnelle.
- Au moins 500 ms entre deux requêtes ; délai de 30 s par requête.
- Réponse 429, 5xx ou erreur réseau : nouvelles tentatives après 2, 4 puis
  8 s ; ensuite `SourceIndisponible`. Autre erreur HTTP, JSON illisible ou
  réponse non conforme : `SourceIndisponible`.
- `SourceIndisponible` est une erreur du domaine (`domain/source.py`) : le
  cas d'usage la traite sans connaître le client HTTP.

## Règles de comportement

- `enregistrer(produit)` sur un produit existant conserve sa `première vue`
  d'origine et met à jour tous les autres champs, dont `dernière vue`. Si
  l'enregistrement existant n'a pas de `première vue`, celle du produit
  enregistré est prise.
- Les références sont vérifiées avant toute écriture ; si l'une n'existe pas,
  `ReferenceInconnue` est levée et rien n'est écrit :
  - catégorie d'un produit ;
  - produit, magasin et collecte (si renseignée) d'un relevé de prix ;
  - parent d'une catégorie ;
  - magasin d'une collecte (un magasin doit être enregistré avant d'être
    importé).
- Une collecte est `EN_COURS` tant que `ended_at` est vide. Une collecte
  terminée (`ended_at` rempli) sans `status` lève `DonneeInvalide`.
- PocketBase n'a pas de nombre vide (0) ni de booléen vide (false). Les
  compteurs d'une collecte valent `None` quand elle est en cours, ou quand
  elle est `ERREUR` avec ses deux compteurs à 0 (collecte abandonnée) ;
  une collecte terminée en erreur après 0 page et 0 produit est donc lue
  comme abandonnée. `disponible` est un booléen, jamais `None`.
- Textes, dates, select et relations vides valent `""` dans PocketBase et
  `None` dans le domaine.
- Les doublons de relevés (même produit, même magasin, même collecte) sont
  tolérés : `historique` les renvoie tels quels, sans dédoublonner.
- Les listes renvoient toujours tous les résultats : l'adaptateur parcourt
  toutes les pages de l'API PocketBase.
- Toutes les relations sont traitées comme à valeur unique. Si PocketBase
  renvoie plusieurs valeurs pour une relation, l'adaptateur lève
  `DonneeInvalide`.
- Une valeur PocketBase inconnue pour un champ select (mode de prix, statut)
  lève `DonneeInvalide` avec le nom du champ et la valeur reçue.
  Les champs obligatoires sont garantis par PocketBase ; l'adaptateur ne
  les revérifie pas.
- PocketBase injoignable ou réponse 5xx : `DepotIndisponible`.
- Réponse 400 ou 403 : `EcritureRefusee` (message PocketBase, sans jeton).
- `historique`, `dernier` et `dernier_tous_magasins` trient par
  `scraped_at` décroissant, puis par date de création ; un produit ou un
  magasin inconnu donne `[]` / `None`.

## Connexion et sécurité (ADR 0002, ADR 0006)

- L'adaptateur s'authentifie avec un jeton « impersonate » d'un
  enregistrement de la collection `catalog_bots`. Il porte les droits du bot,
  pas ceux d'un superutilisateur.
- URL et jeton sont lus depuis les variables d'environnement
  `POCKETBASE_URL` et `POCKETBASE_BOT_TOKEN`, déclarées dans `.env.example`.
  Le jeton n'apparaît jamais dans `repr`, un message d'erreur ou un journal.
- Variable manquante ou vide : `ConfigurationManquante`, dont le message
  nomme la ou les variables, jamais leurs valeurs.
- Pourquoi contrôler le jeton : PocketBase traite une requête avec un jeton
  expiré, invalide ou révoqué comme anonyme ; une liste renvoie 200 et zéro
  résultat, sans erreur.
- Au démarrage, `connecter()` (fabrique) valide le jeton, dans cet ordre :
  1. illisible (pas un JWT, champ `exp` absent) : `JetonRefuse`, sans appel
     au serveur ;
  2. expiré : `JetonExpire`, dont le message donne la date d'expiration
     (UTC), sans appel au serveur ;
  3. `POST /api/collections/catalog_bots/auth-refresh` : 401 ou 403 (révoqué,
     signé par une autre instance, jeton d'une autre collection) :
     `JetonRefuse` ; injoignable ou 5xx : `DepotIndisponible`. Le jeton
     renvoyé par le serveur n'est pas utilisé.
- `connecter()` renvoie aussi la date d'expiration du jeton
  (`DepotsPocketBase.expiration_jeton`) ; `expire_bientot()` est vrai à
  moins de 7 jours (`SEUIL_EXPIRATION_PROCHE`).
- Avant chaque requête, l'expiration est comparée à l'heure courante : jeton
  expiré, `JetonExpire` est levée et la requête n'est pas envoyée.
- Réponse 401 : `JetonRefuse`, sans nouvelle tentative.
- Limite connue : un jeton révoqué en cours de fonctionnement n'est pas
  détecté par le contrôle d'expiration ; une écriture renvoie alors 400
  (`EcritureRefusee`) et une lecture une liste vide.
- Le jeton n'est pas renouvelable : à son expiration, il faut en générer un
  nouveau et redémarrer l'application. Révocation : changer le mot de passe
  ou l'email du bot invalide tous ses jetons.
- Génération (superutilisateur, durée en secondes, ici un an) :

  ```
  POST /api/collections/catalog_bots/impersonate/<id du bot>
  Authorization: <jeton superutilisateur>
  {"duration": 31536000}
  ```

  La réponse contient `token`, à placer dans `POCKETBASE_BOT_TOKEN`.
- La collection `catalog_bots` est hors périmètre (créée et administrée
  hors de ce dépôt).

## Critères d'acceptation

### Produits

- QUAND on enregistre un produit inconnu, ALORS `get(product_id)` le renvoie
  avec ses valeurs.
- QUAND on enregistre deux fois le même `product_id`, ALORS il n'existe qu'un
  enregistrement, avec la `première vue` du premier enregistrement.
- QUAND une catégorie contient plus de produits qu'une page de l'API,
  ALORS `lister_par_categorie` les renvoie tous.
- QUAND on enregistre un produit dont la catégorie n'existe pas, ALORS
  `ReferenceInconnue` est levée et aucun produit n'est créé.
- QUAND on enregistre un produit sans catégorie, ALORS l'enregistrement est
  refusé (`ValeurInvalide` à la création du `Produit`).
- QUAND `unit_label` vaut `prix au kilo`, ALORS le produit a le mode de prix
  `AU_KILO`.
- QUAND `unit_label` contient une valeur inconnue, ALORS `DonneeInvalide`
  est levée et nomme le champ et la valeur.

### Prix

- QUAND on ajoute deux relevés pour le même produit et le même magasin,
  ALORS `historique` en renvoie deux et `dernier` renvoie le plus récent.
- QUAND on ajoute deux fois le même relevé dans une même collecte, ALORS
  `historique` renvoie les deux.
- QUAND un produit a un relevé dans le magasin M1 puis un plus récent dans
  M2, ALORS `dernier_tous_magasins` renvoie celui de M2.
- QUAND un produit n'a aucun relevé, ALORS `dernier_tous_magasins` renvoie
  `None`.
- QUAND un prix vaut 2,49 dans PocketBase, ALORS le domaine reçoit
  `Decimal("2.49")`.
- QUAND on ajoute un relevé dont le produit ou le magasin n'existe pas,
  ALORS `ReferenceInconnue` est levée et aucun relevé n'est créé.

### Collectes

- QUAND on démarre une collecte sur un magasin inconnu, ALORS
  `ReferenceInconnue` est levée et aucune collecte n'est créée.
- QUAND on démarre une collecte, ALORS `en_cours` la renvoie avec le statut
  `EN_COURS`.
- QUAND on termine cette collecte, ALORS `derniere_terminee` la renvoie avec
  son statut et ses compteurs, et `en_cours` renvoie None.
- QUAND on appelle `terminer` avec le statut `EN_COURS`, ALORS
  `TransitionInvalide` est levée et la collecte n'est pas modifiée.
- QUAND une collecte est restée sans `ended_at` et qu'on en démarre une
  nouvelle, ALORS l'ancienne passe au statut `ERREUR` avec une `fin` égale
  au début de la nouvelle, et seule la nouvelle est `EN_COURS`.
- QUAND une collecte est abandonnée, ALORS ses nombres de pages et de
  produits restent vides (`None` dans le domaine, 0 dans PocketBase).

### Arborescence

- QUAND le dépôt contient une catégorie B de parent A, ALORS
  `ListerCategories` renvoie A à la racine avec B pour enfant.
- QUAND une catégorie a un parent absent de la liste, ALORS elle est à la
  racine.
- QUAND une catégorie n'a pas de nom, ALORS son libellé est son slug.
- QUAND des catégories sœurs s'appellent « épicerie », « Boissons »,
  « Crèmerie », ALORS elles sont triées Boissons, Crèmerie, épicerie.
- QUAND deux catégories sont parentes l'une de l'autre, ALORS les deux
  figurent dans l'arborescence.

### Produits d'une catégorie

- QUAND A a pour enfant B, B pour enfant C, et que A, B et C contiennent
  chacune un produit, ALORS `ListerProduitsDeCategorie("A")` renvoie les
  trois produits et `ListerProduitsDeCategorie("B")` ceux de B et C.
- QUAND le slug est inconnu, ALORS `ReferenceInconnue` est levée.
- QUAND la catégorie et ses descendants n'ont aucun produit, ALORS la liste
  est vide.
- QUAND un produit a deux relevés, ALORS `ProduitAvecPrix.releve` est le
  plus récent et `magasin` le magasin de ce relevé.
- QUAND un produit n'a aucun relevé, ALORS `releve` et `magasin` valent
  `None`.
- QUAND des produits s'appellent « œufs », « Beurre », « éclairs » et
  qu'un produit n'a pas de nom, ALORS ils sont triés sur leur libellé
  (le `product_id` pour celui sans nom), sans casse ni accents.
- QUAND plusieurs produits ont des relevés du même magasin, ALORS ce
  magasin n'est lu qu'une fois.

### Connexion

Tests sans réseau (`tests/catalogue/test_client.py`) :

- QUAND `POCKETBASE_BOT_TOKEN` est absente, ALORS `ConfigurationManquante`
  nomme la variable.
- QUAND la configuration est affichée (`repr`), ALORS le jeton n'y figure
  pas.
- QUAND le jeton n'est pas un JWT lisible, ALORS `valider_jeton` lève
  `JetonRefuse` sans appeler le serveur.
- QUAND le jeton est expiré, ALORS `valider_jeton` lève `JetonExpire` avec
  la date d'expiration, sans appeler le serveur.
- QUAND `auth-refresh` répond 401 ou 403, ALORS `JetonRefuse` est levée et
  son message ne contient pas le jeton.
- QUAND le jeton expire pendant le fonctionnement, ALORS la requête
  suivante lève `JetonExpire` et n'est pas envoyée.
- QUAND une requête reçoit 401, ALORS `JetonRefuse` est levée, sans
  nouvelle tentative.

Tests d'intégration :

- QUAND PocketBase est arrêté, ALORS `connecter` lève `DepotIndisponible`.
- QUAND `POCKETBASE_BOT_TOKEN` est absente, ALORS le démarrage échoue avec
  un message qui nomme la variable.
- QUAND le jeton impersonate du bot est valide, ALORS `connecter` réussit.
- QUAND le mot de passe du bot a été changé après la génération du jeton,
  ALORS `connecter` lève `JetonRefuse`.
- QUAND le jeton est celui d'un superutilisateur, ou signé par une autre
  instance, ALORS `connecter` lève `JetonRefuse`.

### Import Open Prices

- QUAND on importe un magasin, ALORS chaque prix de type PRODUCT en EUR
  donne un relevé avec `product_id` = EAN, `store_id` = id du lieu, la date
  du prix à 00:00 UTC et `source_ref` = id du prix.
- QUAND on rejoue le même import, ALORS aucun relevé n'est ajouté et tous
  les prix sont comptés « déjà présent ».
- QUAND un prix est de type CATEGORY, en devise autre que EUR, à 0, ou
  marqué `duplicate_of`, ALORS il n'est pas importé et il est compté dans
  son motif.
- QUAND `categories_tags` vaut `[a, b, c]`, ALORS les catégories a, b
  (parent a) et c (parent b) existent et le produit est rangé dans c.
- QUAND un produit n'a pas de catégorie, ALORS il est rangé dans
  `non-classe`.
- QUAND un prix est en remise avec un prix barré, ALORS `promo` contient
  « remise » et le prix barré.
- QUAND l'API répond 429 puis 200, ALORS la lecture continue sans erreur.
- QUAND un lieu est inconnu d'Open Prices, ALORS rien n'est écrit et le
  bilan est en erreur (code de sortie 1).
- QUAND la source tombe en panne pendant l'import, ALORS la collecte finit
  en `ERREUR` et les relevés déjà ajoutés restent.
- QUAND deux requêtes se suivent, ALORS elles sont espacées d'au moins
  500 ms.
- QUAND on lance `--lister-magasins`, ALORS PocketBase n'est pas appelé.
- QUAND deux relevés n'ont pas de `source_ref`, ALORS les deux sont
  acceptés ; deux relevés avec le même `source_ref` : `EcritureRefusee`.

## Tests

- Les cas d'usage sont testés avec des fakes en mémoire qui implémentent les
  ports (`tests/catalogue/`). Conversions et clients HTTP sont testés sans
  réseau ; le client Open Prices rejoue des réponses enregistrées depuis
  l'API (`tests/catalogue/openprices/reponses/`).
- Les adaptateurs sont testés contre une instance PocketBase 0.40.6 locale
  (docker, `tests/catalogue/integration/Dockerfile`), avec les collections
  importées depuis le schéma ci-dessous. La fixture crée un superutilisateur,
  une collection `catalog_bots` minimale et un bot, avec des mots de passe
  générés au lancement (ADR 0002), puis un jeton impersonate d'une heure pour
  le bot ; elle vide les collections avant chaque test.
  Ces tests sont marqués `@pytest.mark.integration`, exclus du pre-commit, et
  se lancent avec `pytest -m integration`.

## Hors périmètre

- Prix sans code-barres (type CATEGORY, fruits et légumes au poids) et prix
  au kilo.
- Noms de catégories traduits (taxonomie Open Food Facts en français).
- Contribution de prix vers Open Prices ; planification des imports.
- Écrans d'historique des prix, de comparaison entre magasins et de
  consultation des collectes (les catégories sont affichées par
  `/catalogue`, les produits d'une catégorie et leur dernier prix par
  `/catalogue/<slug>`).
- Suppression ou archivage de données.
- Modification du schéma PocketBase.

## Points tranchés

- `slug` (catégories) et `product_id` (produits) sont obligatoires.
- La catégorie d'un produit est une relation obligatoire vers
  `catalog_categories`. Une collecte est rattachée à un magasin (`store`,
  relation vers `catalog_stores`, facultative dans PocketBase, obligatoire
  dans le domaine).
- L'état « en cours » d'une collecte se déduit d'un `ended_at` vide ;
  pas de valeur dédiée dans `status`.
- Une seule collecte à la fois ; les collectes orphelines sont abandonnées
  (statut `ERREUR`) au démarrage de la suivante.
- Le mode de prix (à la pièce / au kilo) est une propriété du produit,
  pas du relevé de prix.
- Produit, magasin, prix et date sont obligatoires sur un relevé ;
  début et magasin sont obligatoires sur une collecte.
- L'historique des prix s'appuie sur l'index (product, store, scraped_at).
- Pas d'unicité sur les relevés, sauf `source_ref` : index unique quand il
  n'est pas vide (`WHERE source_ref != ''`). Les relevés sans référence
  peuvent être en double.
- Les relations sont considérées comme à valeur unique ; le réglage
  `maxSelect` de PocketBase n'est pas modifié.

- PocketBase v0.40.6 ; client HTTP `requests`, sans SDK.
- Authentification par jeton impersonate du bot (ADR 0006).

## Points à trancher

Aucun.

## Références

- ADR 0002 : aucun secret dans les fichiers versionnés
- ADR 0003 : règle de dépendance (Clean Architecture)
- ADR 0005 : persistance PocketBase
- ADR 0006 : authentification PocketBase par jeton
- ADR 0007 : Open Prices remplace le scraping coursesu

## Modèle de données (export PocketBase)

Schéma des collections, importé tel quel par les tests d'intégration
(`PUT /api/collections/import`). À tenir à jour avec l'instance réelle.

```json
[
  {
    "id": "pbc_3053279671",
    "listRule": "@request.auth.collectionName = \"catalog_bots\"",
    "viewRule": "@request.auth.collectionName = \"catalog_bots\"",
    "createRule": "@request.auth.collectionName = \"catalog_bots\"",
    "updateRule": "@request.auth.collectionName = \"catalog_bots\"",
    "deleteRule": null,
    "name": "catalog_categories",
    "type": "base",
    "fields": [
      {
        "autogeneratePattern": "[a-z0-9]{15}",
        "help": "",
        "hidden": false,
        "id": "text3208210256",
        "max": 15,
        "min": 15,
        "name": "id",
        "pattern": "^[a-z0-9]+$",
        "presentable": false,
        "primaryKey": true,
        "required": true,
        "system": true,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text2560465762",
        "max": 0,
        "min": 0,
        "name": "slug",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": true,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text1579384326",
        "max": 0,
        "min": 0,
        "name": "name",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "cascadeDelete": false,
        "collectionId": "pbc_3053279671",
        "help": "",
        "hidden": false,
        "id": "relation1032740943",
        "maxSelect": 0,
        "minSelect": 0,
        "name": "parent",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "relation"
      },
      {
        "hidden": false,
        "id": "autodate2990389176",
        "name": "created",
        "onCreate": true,
        "onUpdate": false,
        "presentable": false,
        "system": false,
        "type": "autodate"
      },
      {
        "hidden": false,
        "id": "autodate3332085495",
        "name": "updated",
        "onCreate": true,
        "onUpdate": true,
        "presentable": false,
        "system": false,
        "type": "autodate"
      }
    ],
    "indexes": [
      "CREATE UNIQUE INDEX `idx_6k3xmalgll` ON `catalog_categories` (`slug`)"
    ],
    "system": false
  },
  {
    "id": "pbc_1516667967",
    "listRule": "@request.auth.collectionName = \"catalog_bots\"",
    "viewRule": "@request.auth.collectionName = \"catalog_bots\"",
    "createRule": "@request.auth.collectionName = \"catalog_bots\"",
    "updateRule": "@request.auth.collectionName = \"catalog_bots\"",
    "deleteRule": null,
    "name": "catalog_prices",
    "type": "base",
    "fields": [
      {
        "autogeneratePattern": "[a-z0-9]{15}",
        "help": "",
        "hidden": false,
        "id": "text3208210256",
        "max": 15,
        "min": 15,
        "name": "id",
        "pattern": "^[a-z0-9]+$",
        "presentable": false,
        "primaryKey": true,
        "required": true,
        "system": true,
        "type": "text"
      },
      {
        "cascadeDelete": false,
        "collectionId": "pbc_1506505226",
        "help": "",
        "hidden": false,
        "id": "relation3544843437",
        "maxSelect": 0,
        "minSelect": 0,
        "name": "product",
        "presentable": false,
        "required": true,
        "system": false,
        "type": "relation"
      },
      {
        "cascadeDelete": false,
        "collectionId": "pbc_1504587269",
        "help": "",
        "hidden": false,
        "id": "relation4283914359",
        "maxSelect": 0,
        "minSelect": 0,
        "name": "store",
        "presentable": false,
        "required": true,
        "system": false,
        "type": "relation"
      },
      {
        "help": "",
        "hidden": false,
        "id": "number3402113753",
        "max": null,
        "min": null,
        "name": "price",
        "onlyInt": false,
        "presentable": false,
        "required": true,
        "system": false,
        "type": "number"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text2954074875",
        "max": 0,
        "min": 0,
        "name": "promo",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "help": "",
        "hidden": false,
        "id": "bool2777654405",
        "name": "available",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "bool"
      },
      {
        "help": "",
        "hidden": false,
        "id": "date4201916886",
        "max": "",
        "min": "",
        "name": "scraped_at",
        "presentable": false,
        "required": true,
        "system": false,
        "type": "date"
      },
      {
        "cascadeDelete": false,
        "collectionId": "pbc_1292632730",
        "help": "",
        "hidden": false,
        "id": "relation1349952704",
        "maxSelect": 0,
        "minSelect": 0,
        "name": "run",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "relation"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text1167801314",
        "max": 0,
        "min": 0,
        "name": "source_ref",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "hidden": false,
        "id": "autodate2990389176",
        "name": "created",
        "onCreate": true,
        "onUpdate": false,
        "presentable": false,
        "system": false,
        "type": "autodate"
      },
      {
        "hidden": false,
        "id": "autodate3332085495",
        "name": "updated",
        "onCreate": true,
        "onUpdate": true,
        "presentable": false,
        "system": false,
        "type": "autodate"
      }
    ],
    "indexes": [
      "CREATE INDEX `idx_9id1sl0nh6` ON `catalog_prices` (\n  `product`,\n  `store`,\n  `scraped_at`\n)",
      "CREATE UNIQUE INDEX `idx_dhz0bzmu8v` ON `catalog_prices` (`source_ref`) WHERE `source_ref` != ''"
    ],
    "system": false
  },
  {
    "id": "pbc_1506505226",
    "listRule": "@request.auth.collectionName = \"catalog_bots\"",
    "viewRule": "@request.auth.collectionName = \"catalog_bots\"",
    "createRule": "@request.auth.collectionName = \"catalog_bots\"",
    "updateRule": "@request.auth.collectionName = \"catalog_bots\"",
    "deleteRule": null,
    "name": "catalog_products",
    "type": "base",
    "fields": [
      {
        "autogeneratePattern": "[a-z0-9]{15}",
        "help": "",
        "hidden": false,
        "id": "text3208210256",
        "max": 15,
        "min": 15,
        "name": "id",
        "pattern": "^[a-z0-9]+$",
        "presentable": false,
        "primaryKey": true,
        "required": true,
        "system": true,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text1166304858",
        "max": 0,
        "min": 0,
        "name": "product_id",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": true,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text1739703904",
        "max": 0,
        "min": 0,
        "name": "ean",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text1579384326",
        "max": 0,
        "min": 0,
        "name": "name",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text475199832",
        "max": 0,
        "min": 0,
        "name": "brand",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "cascadeDelete": false,
        "collectionId": "pbc_3053279671",
        "help": "",
        "hidden": false,
        "id": "relation105650625",
        "maxSelect": 0,
        "minSelect": 0,
        "name": "category",
        "presentable": false,
        "required": true,
        "system": false,
        "type": "relation"
      },
      {
        "exceptDomains": [],
        "help": "",
        "hidden": false,
        "id": "url2895943165",
        "name": "image_url",
        "onlyDomains": [],
        "presentable": false,
        "required": false,
        "system": false,
        "type": "url"
      },
      {
        "help": "",
        "hidden": false,
        "id": "select2241146595",
        "maxSelect": 0,
        "name": "unit_label",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "select",
        "values": [
          "à la pièce",
          "prix au kilo"
        ]
      },
      {
        "help": "",
        "hidden": false,
        "id": "date1403041068",
        "max": "",
        "min": "",
        "name": "first_seen",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "date"
      },
      {
        "help": "",
        "hidden": false,
        "id": "date846843460",
        "max": "",
        "min": "",
        "name": "last_seen",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "date"
      },
      {
        "hidden": false,
        "id": "autodate2990389176",
        "name": "created",
        "onCreate": true,
        "onUpdate": false,
        "presentable": false,
        "system": false,
        "type": "autodate"
      },
      {
        "hidden": false,
        "id": "autodate3332085495",
        "name": "updated",
        "onCreate": true,
        "onUpdate": true,
        "presentable": false,
        "system": false,
        "type": "autodate"
      }
    ],
    "indexes": [
      "CREATE UNIQUE INDEX `idx_xy4vtv62rq` ON `catalog_products` (`product_id`)",
      "CREATE INDEX `idx_2ywqsip692` ON `catalog_products` (`ean`)"
    ],
    "system": false
  },
  {
    "id": "pbc_1292632730",
    "listRule": "@request.auth.collectionName = \"catalog_bots\"",
    "viewRule": "@request.auth.collectionName = \"catalog_bots\"",
    "createRule": "@request.auth.collectionName = \"catalog_bots\"",
    "updateRule": "@request.auth.collectionName = \"catalog_bots\"",
    "deleteRule": null,
    "name": "catalog_scrape_runs",
    "type": "base",
    "fields": [
      {
        "autogeneratePattern": "[a-z0-9]{15}",
        "help": "",
        "hidden": false,
        "id": "text3208210256",
        "max": 15,
        "min": 15,
        "name": "id",
        "pattern": "^[a-z0-9]+$",
        "presentable": false,
        "primaryKey": true,
        "required": true,
        "system": true,
        "type": "text"
      },
      {
        "help": "",
        "hidden": false,
        "id": "date222754019",
        "max": "",
        "min": "",
        "name": "started_at",
        "presentable": false,
        "required": true,
        "system": false,
        "type": "date"
      },
      {
        "help": "",
        "hidden": false,
        "id": "date473765221",
        "max": "",
        "min": "",
        "name": "ended_at",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "date"
      },
      {
        "help": "",
        "hidden": false,
        "id": "number544531829",
        "max": null,
        "min": null,
        "name": "pages",
        "onlyInt": false,
        "presentable": false,
        "required": false,
        "system": false,
        "type": "number"
      },
      {
        "help": "",
        "hidden": false,
        "id": "number1702935218",
        "max": null,
        "min": null,
        "name": "products_count",
        "onlyInt": false,
        "presentable": false,
        "required": false,
        "system": false,
        "type": "number"
      },
      {
        "help": "",
        "hidden": false,
        "id": "select2063623452",
        "maxSelect": 0,
        "name": "status",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "select",
        "values": [
          "ok",
          "bloqué",
          "erreur"
        ]
      },
      {
        "cascadeDelete": false,
        "collectionId": "pbc_1504587269",
        "help": "",
        "hidden": false,
        "id": "relation4283914359",
        "maxSelect": 0,
        "minSelect": 0,
        "name": "store",
        "presentable": false,
        "required": false,
        "system": false,
        "type": "relation"
      },
      {
        "hidden": false,
        "id": "autodate2990389176",
        "name": "created",
        "onCreate": true,
        "onUpdate": false,
        "presentable": false,
        "system": false,
        "type": "autodate"
      },
      {
        "hidden": false,
        "id": "autodate3332085495",
        "name": "updated",
        "onCreate": true,
        "onUpdate": true,
        "presentable": false,
        "system": false,
        "type": "autodate"
      }
    ],
    "indexes": [],
    "system": false
  },
  {
    "id": "pbc_1504587269",
    "listRule": "@request.auth.collectionName = \"catalog_bots\"",
    "viewRule": "@request.auth.collectionName = \"catalog_bots\"",
    "createRule": "@request.auth.collectionName = \"catalog_bots\"",
    "updateRule": "@request.auth.collectionName = \"catalog_bots\"",
    "deleteRule": null,
    "name": "catalog_stores",
    "type": "base",
    "fields": [
      {
        "autogeneratePattern": "[a-z0-9]{15}",
        "help": "",
        "hidden": false,
        "id": "text3208210256",
        "max": 15,
        "min": 15,
        "name": "id",
        "pattern": "^[a-z0-9]+$",
        "presentable": false,
        "primaryKey": true,
        "required": true,
        "system": true,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text2962401297",
        "max": 0,
        "min": 0,
        "name": "store_id",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": true,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text1579384326",
        "max": 0,
        "min": 0,
        "name": "name",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text2560465762",
        "max": 0,
        "min": 0,
        "name": "slug",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "autogeneratePattern": "",
        "help": "",
        "hidden": false,
        "id": "text760939060",
        "max": 0,
        "min": 0,
        "name": "city",
        "pattern": "",
        "presentable": false,
        "primaryKey": false,
        "required": false,
        "system": false,
        "type": "text"
      },
      {
        "hidden": false,
        "id": "autodate2990389176",
        "name": "created",
        "onCreate": true,
        "onUpdate": false,
        "presentable": false,
        "system": false,
        "type": "autodate"
      },
      {
        "hidden": false,
        "id": "autodate3332085495",
        "name": "updated",
        "onCreate": true,
        "onUpdate": true,
        "presentable": false,
        "system": false,
        "type": "autodate"
      }
    ],
    "indexes": [
      "CREATE UNIQUE INDEX `idx_y1tzn31aqj` ON `catalog_stores` (`store_id`)"
    ],
    "system": false
  }
]
```
