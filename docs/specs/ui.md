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
  porte l'attribut `aria-current="page"`.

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
  - « Catégorie » : le libellé (nom, à défaut slug) ;
  - « Slug » ;
  - « Sous-catégories » : nombre de descendants, tous niveaux confondus.
- Ligne dépliée : une ligne sur toute la largeur liste tous les
  descendants (libellé et slug entre parenthèses), en profondeur, avec un
  retrait de 1,5 rem par niveau. Le composant ne déplie qu'un niveau de
  ligne : la hiérarchie plus profonde est rendue par ce retrait.
- Toutes les lignes sont repliées au chargement et se déplient
  indépendamment.
- Aucune catégorie : « Aucune catégorie dans le catalogue. » à la place du
  compteur et du tableau.
- Les catégories sont relues à chaque ouverture de la page ; lecture seule.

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
- `src/scrapper/main.py` : se connecte à PocketBase (`connecter_catalogue`),
  enregistre les pages (`enregistrer_pages(lister_categories)`) et lance
  NiceGUI. C'est le seul module qui connaît toutes les implémentations
  (ADR 0004).
- import-linter interdit `nicegui` dans `domain/` et `application/` de
  chaque fonctionnalité.

## Critères d'acceptation

Pages testées avec la fixture `user` de NiceGUI (`tests/ui/test_accueil.py`,
`tests/ui/test_catalogue.py`). Son fichier principal est
`tests/app_factice.py` (réglage `main_file` de `pyproject.toml`) : il appelle
`enregistrer_pages` avec un dépôt de catégories en mémoire, que la fixture
`categories_ui` vide et remplit ; aucune connexion à PocketBase sous pytest.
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
