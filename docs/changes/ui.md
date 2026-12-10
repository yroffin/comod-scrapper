# Page d'accueil

Le nom de cette fonctionnalité est ui.

## Rôle
Point d'entrée de l'application. Elle permet de voir d'un coup d'œil
l'état du scraper et d'accéder à chaque fonctionnalité.

## Accès
- Adresse : `/`
- Pas d'authentification (usage local).

## Contenu

### En-tête (commun à toutes les pages)
- Nom de l'application : « Scrapper ».
- Menu de navigation : Accueil.
- L'entrée de la page courante est mise en évidence.

### Corps de la page
- Vide pour l'instant : la page n'affiche que l'en-tête.
- Résumé et accès rapides : plus tard, dans un autre changement.

## Règles
- On verra plus tard.

## Lancement
- Production : commande `scrapper-ui`, sans rechargement automatique.
- Développement : `python -m scrapper.main`, avec rechargement automatique.
- Écoute sur `127.0.0.1` uniquement ; port 8080 par défaut, modifiable par
  la variable d'environnement `SCRAPPER_UI_PORT`.

## Critères d'acceptation
- QUAND l'utilisateur ouvre `/`, ALORS la page d'accueil s'affiche avec
  le nom « Scrapper » et le menu « Accueil ».
- QUAND l'utilisateur est sur `/`, ALORS l'entrée « Accueil » du menu est
  mise en évidence.

## Hors périmètre
- Authentification.

## Références
- ADR 0002 : aucun secret dans git
- ADR 0003 : règle de dépendance
- ADR 0004 : interface NiceGUI
