# Spec — Interface utilisateur (fonctionnalité `ui`)

Interface web de l'application, réalisée avec NiceGUI (ADR 0004). Elle
décrit le comportement réel.

## Lancement

| Mode | Commande | Rechargement automatique |
|---|---|---|
| Production | `scrapper-ui` | non |
| Développement | `python -m scrapper.main` | oui, à chaque modification d'un fichier `.py` de `src/` |

- Écoute sur `127.0.0.1` uniquement (usage local, pas d'authentification).
- Port : 9080 par défaut, modifiable par la variable d'environnement
  `SCRAPPER_UI_PORT`.
- Le navigateur n'est pas ouvert automatiquement.
- Le rechargement de NiceGUI réexécute le script de départ : il ne
  fonctionne pas depuis la commande installée, d'où les deux commandes.

### Connexion à PocketBase

- Les deux commandes se connectent à PocketBase au démarrage, avant de
  lancer NiceGUI (variables `POCKETBASE_URL` et `POCKETBASE_BOT_TOKEN`, voir
  docs/specs/catalogue.md, « Connexion et sécurité »).
- En cas d'échec, le message « Erreur : connexion à PocketBase
  impossible : … » est écrit sur la sortie d'erreur et le processus
  s'arrête avec le code 1, sans lancer NiceGUI. Le message nomme la cause,
  jamais le jeton :
  - variable absente ou vide : noms des variables manquantes ;
  - jeton illisible ou refusé par le serveur : « jeton refusé » ;
  - jeton expiré : « jeton PocketBase expiré le <date> UTC » ;
  - serveur injoignable ou en erreur : l'URL essayée.
- Jeton qui expire dans moins de 7 jours : « Attention : le jeton PocketBase
  expire le <date> UTC » sur la sortie d'erreur, et l'interface démarre.
- PocketBase devenu injoignable, ou jeton expiré, après le démarrage :
  l'erreur n'est pas masquée (ADR 0004).

## En-tête (commun à toutes les pages)

- Nom de l'application : « Scrapper ».
- Menu de navigation, dans l'ordre : Accueil (`/`), Catalogue
  (`/catalogue`).
- L'entrée de la page courante est mise en évidence (gras, souligné) et
  porte l'attribut `aria-current="page"`. Sur une page produits
  (`/catalogue/<slug>`), c'est l'entrée « Catalogue ».

## Page d'accueil

- Adresse : `/`, titre de l'onglet « Scrapper ».
- Contenu : l'en-tête seul. Le corps de la page est vide pour l'instant.

## Page catalogue

- Adresse : `/catalogue`, titre de l'onglet « Scrapper — Catalogue ».
- Titre « Catégories », puis « Chargement… » pendant la lecture des
  catégories (appel bloquant lancé via `run.io_bound`).
- Compteur : « N catégories » (« 1 catégorie » au singulier), nombre total
  tous niveaux confondus.
- Tableau à lignes dépliables (`ui.table`, slots `header` et `body`), sans
  pagination. Une ligne par catégorie racine, triée sur le libellé
  (docs/specs/catalogue.md, « Arborescence des catégories »). Colonnes :
  - bouton « + » / « − » pour déplier, présent uniquement si la catégorie
    a des sous-catégories ; libellé accessible « Déplier X » /
    « Replier X » et `aria-expanded` ;
  - « Catégorie » : le libellé (nom, à défaut slug), lien vers la page
    produits de la catégorie ;
  - « Slug » ;
  - « Sous-catégories » : nombre de descendants, tous niveaux confondus.
- Ligne dépliée : une ligne sur toute la largeur liste tous les
  descendants (libellé et slug entre parenthèses), en profondeur, avec un
  retrait de 1,5 rem par niveau. Le composant ne déplie qu'un niveau de
  ligne : la hiérarchie plus profonde est rendue par ce retrait. Le libellé
  de chaque descendant est aussi un lien vers sa page produits.
- Les liens pointent vers `/catalogue/<slug>`, slug encodé pour l'URL.
  Cliquer sur un lien ne déplie ni ne replie la ligne.
- Toutes les lignes sont repliées au chargement et se déplient
  indépendamment.
- Aucune catégorie : « Aucune catégorie dans le catalogue. » à la place du
  compteur et du tableau.
- Les catégories sont relues à chaque ouverture de la page ; lecture seule.

## Page produits d'une catégorie

- Adresse : `/catalogue/<slug>`, titre de l'onglet « Scrapper — <libellé
  de la catégorie> » (« Scrapper — Catalogue » si la catégorie est
  inconnue).
- Lien « ← Catalogue » vers `/catalogue`, puis titre : le libellé de la
  catégorie.
- « Chargement… » pendant la lecture (cas d'usage
  `ListerProduitsDeCategorie`, appel bloquant lancé via `run.io_bound`).
- Produits de la catégorie et de toutes ses sous-catégories
  (docs/specs/catalogue.md, « ListerProduitsDeCategorie »), triés sur le
  libellé du produit.
- Compteur : « N produits » (« 1 produit » au singulier).
- Tableau (`ui.table`), 50 lignes par page, colonnes triables au clic sur
  l'en-tête. Colonnes, dans l'ordre :
  - « Image » : vignette de 48 px de côté, chargement différé, texte
    alternatif = libellé du produit ; vide sans URL d'image ;
  - « Produit » : libellé (nom, à défaut `product_id`) ;
  - « Marque » ;
  - « EAN » ;
  - « Catégorie » : libellé de la catégorie du produit ;
  - « Prix » : dernier prix au format français, « 2,49 € » pour un produit
    à la pièce ou sans mode de prix, « 12,90 €/kg » pour un produit au
    kilo ; tri sur la valeur numérique ;
  - « Promo » : texte de promo du relevé ;
  - « Disponibilité » : « disponible » ou « indisponible » ;
  - « Magasin » : nom du magasin du relevé, à défaut son `store_id` ;
  - « Relevé le » : date du relevé, `JJ/MM/AAAA HH:MM` en heure de Paris.
- Produit sans relevé : « — » dans « Prix », et « Promo »,
  « Disponibilité », « Magasin », « Relevé le » vides.
- Champs vides du produit (marque, EAN) : cellule vide.
- Aucun produit : « Aucun produit dans cette catégorie. » à la place du
  compteur et du tableau.
- Catégorie inconnue : « Catégorie inconnue : <slug>. » à la place du
  titre, du compteur et du tableau ; le lien « ← Catalogue » reste.
- Les données sont relues à chaque ouverture de la page ; lecture seule.

## Organisation du code

- `src/scrapper/ui/infrastructure/ui/` : `entete.py` (en-tête et menu),
  `accueil.py` (page `/`).
- `src/scrapper/ui/domain/` et `src/scrapper/ui/application/` existent mais
  sont vides : la page d'accueil n'a ni règle métier ni cas d'usage.
- `src/scrapper/catalogue/infrastructure/ui/catalogue.py` : page
  `/catalogue`. Elle reçoit le cas d'usage `ListerCategories` et la
  fonction d'en-tête en paramètres : le contrat import-linter
  « Fonctionnalités indépendantes » interdit à `catalogue` d'importer
  `scrapper.ui`. Les lignes du tableau (dict) sont construites dans la page
  à partir des objets du domaine.
- `src/scrapper/catalogue/infrastructure/ui/produits.py` : page
  `/catalogue/<slug>`. Elle reçoit le cas d'usage
  `ListerProduitsDeCategorie` et la fonction d'en-tête, comme la page
  catalogue. Formatage du prix et de la date dans la page.
- `src/scrapper/main.py` : se connecte à PocketBase (`connecter_catalogue`),
  enregistre les pages
  (`enregistrer_pages(lister_categories, lister_produits)`) et lance
  NiceGUI. C'est le seul module qui connaît toutes les implémentations
  (ADR 0004).
- import-linter interdit `nicegui` dans `domain/` et `application/` de
  chaque fonctionnalité.

## Critères d'acceptation

Pages testées avec la fixture `user` de NiceGUI (`tests/ui/test_accueil.py`,
`tests/ui/test_catalogue.py`, `tests/ui/test_produits.py`). Son fichier
principal est `tests/app_factice.py` (réglage `main_file` de
`pyproject.toml`) : il appelle `enregistrer_pages` avec des dépôts en
mémoire (catégories, produits, prix, magasins), que les fixtures vident et
remplissent ; aucune connexion à PocketBase sous pytest.
Le contenu des lignes du tableau est rendu par le navigateur (gabarit
Vue) : les tests vérifient les lignes (`table.rows`), et le dépliage
lui-même n'est pas testé automatiquement.

- QUAND l'utilisateur ouvre `/`, ALORS la page affiche « Scrapper » et le
  lien de menu « Accueil ».
- QUAND l'utilisateur est sur `/`, ALORS l'entrée « Accueil » du menu porte
  `aria-current="page"`.
- QUAND l'utilisateur ouvre `/`, ALORS le menu affiche « Accueil » et
  « Catalogue ».
- QUAND l'utilisateur clique sur « Catalogue », ALORS il arrive sur
  `/catalogue`, l'entrée « Catalogue » porte `aria-current="page"` et
  « Accueil » ne la porte pas.
- QUAND le dépôt contient A, B (enfant de A) et C (enfant de B), ALORS la
  page affiche « 3 catégories » et le tableau a une seule ligne, A, avec
  2 sous-catégories, B (niveau 1) puis C (niveau 2).
- QUAND le dépôt est vide, ALORS la page affiche « Aucune catégorie dans le
  catalogue. » et pas de tableau.
- QUAND le dépôt contient A et B (enfant de A), ALORS la ligne de A porte
  les liens `/catalogue/A` et, dans ses descendants, `/catalogue/B`.

Page produits :

- QUAND l'utilisateur ouvre `/catalogue/A`, A ayant un produit et B
  (enfant de A) un autre, ALORS la page affiche le libellé de A,
  « 2 produits », et le tableau a deux lignes triées sur le libellé.
- QUAND le produit est à la pièce avec un dernier relevé à 2,49, ALORS la
  cellule « Prix » vaut « 2,49 € » ; au kilo à 12,9, « 12,90 €/kg ».
- QUAND un produit a deux relevés, ALORS sa ligne affiche le prix, le
  magasin et la date du plus récent.
- QUAND un produit n'a aucun relevé, ALORS sa cellule « Prix » vaut « — ».
- QUAND la catégorie n'a aucun produit, ALORS la page affiche « Aucun
  produit dans cette catégorie. » et pas de tableau.
- QUAND le slug est inconnu, ALORS la page affiche « Catégorie inconnue :
  <slug>. » et le lien « ← Catalogue ».
- QUAND l'utilisateur est sur `/catalogue/A`, ALORS l'entrée « Catalogue »
  du menu porte `aria-current="page"`.
- QUAND l'utilisateur clique sur « ← Catalogue », ALORS il arrive sur
  `/catalogue`.

Démarrage (`tests/ui/test_demarrage.py`, sans PocketBase réel) :

- QUAND `POCKETBASE_BOT_TOKEN` est absente, ALORS le démarrage affiche
  son nom et s'arrête avec le code 1, sans lancer NiceGUI.
- QUAND le jeton est refusé, ALORS le démarrage affiche « jeton refusé »,
  sans le jeton, et s'arrête avec le code 1.
- QUAND le jeton est expiré, ALORS le démarrage affiche « jeton PocketBase
  expiré le » suivi de la date, sans le jeton, et s'arrête avec le code 1.
- QUAND le jeton expire dans 3 jours, ALORS le démarrage affiche
  l'avertissement avec la date et NiceGUI est lancé ; à 30 jours, aucun
  avertissement.
- QUAND PocketBase est injoignable, ALORS le démarrage affiche l'URL
  essayée et s'arrête avec le code 1.
