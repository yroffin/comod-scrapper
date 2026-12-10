# Spec — Interface utilisateur (fonctionnalité `ui`)

Interface web de l'application, réalisée avec NiceGUI (ADR 0004). Elle
décrit le comportement réel.

## Lancement

| Mode | Commande | Rechargement automatique |
|---|---|---|
| Production | `scrapper-ui` | non |
| Développement | `python -m scrapper.main` | oui, à chaque modification d'un fichier `.py` de `src/` |

- Écoute sur `127.0.0.1` uniquement (usage local, pas d'authentification).
- Port : 8080 par défaut, modifiable par la variable d'environnement
  `SCRAPPER_UI_PORT`.
- Le navigateur n'est pas ouvert automatiquement.
- Le rechargement de NiceGUI réexécute le script de départ : il ne
  fonctionne pas depuis la commande installée, d'où les deux commandes.

## En-tête (commun à toutes les pages)

- Nom de l'application : « Scrapper ».
- Menu de navigation : Accueil (`/`).
- L'entrée de la page courante est mise en évidence (gras, souligné) et
  porte l'attribut `aria-current="page"`.

## Page d'accueil

- Adresse : `/`, titre de l'onglet « Scrapper ».
- Contenu : l'en-tête seul. Le corps de la page est vide pour l'instant.

## Organisation du code

- `src/scrapper/ui/infrastructure/ui/` : `entete.py` (en-tête et menu),
  `accueil.py` (page `/`).
- `src/scrapper/ui/domain/` et `src/scrapper/ui/application/` existent mais
  sont vides : la page d'accueil n'a ni règle métier ni cas d'usage.
- `src/scrapper/main.py` : enregistre les pages et lance NiceGUI. C'est le
  seul module qui connaît toutes les implémentations (ADR 0004).
- import-linter interdit `nicegui` dans `domain/` et `application/` de
  chaque fonctionnalité.

## Critères d'acceptation

Testés avec la fixture `user` de NiceGUI (`tests/ui/test_accueil.py`).

- QUAND l'utilisateur ouvre `/`, ALORS la page affiche « Scrapper » et le
  lien de menu « Accueil ».
- QUAND l'utilisateur est sur `/`, ALORS l'entrée « Accueil » du menu porte
  `aria-current="page"`.
