"""Point d'entrée de l'interface (ADR 0004) : enregistre les pages et lance NiceGUI.

Seul module qui connaît toutes les implémentations concrètes.

- Production : `scrapper-ui` (sans rechargement automatique).
- Développement : `python -m scrapper.main` (rechargement automatique quand un
  fichier de src/ change). Le rechargement de NiceGUI réexécute le script de
  départ ; il ne fonctionne donc pas depuis la commande installée.

La connexion à PocketBase (jeton du bot) se fait au démarrage ; en cas
d'échec, un message est écrit sur la sortie d'erreur et le processus s'arrête
(code 1). Un jeton qui expire bientôt donne un avertissement, sans arrêt.
Les tests n'exécutent pas ce module : ils appellent `enregistrer_pages` avec
des dépôts factices (tests/app_factice.py).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from nicegui import ui

from scrapper.catalogue.application.lister_categories import ListerCategories
from scrapper.catalogue.application.lister_produits_de_categorie import (
    ListerProduitsDeCategorie,
)
from scrapper.catalogue.infrastructure.pocketbase.config import lire_config
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    ConfigurationManquante,
    DepotIndisponible,
    JetonExpire,
    JetonRefuse,
)
from scrapper.catalogue.infrastructure.pocketbase.fabrique import (
    connecter,
    expire_bientot,
)
from scrapper.catalogue.infrastructure.ui import catalogue, produits
from scrapper.ui.infrastructure.ui import accueil
from scrapper.ui.infrastructure.ui.entete import entete

HOTE = "127.0.0.1"  # usage local uniquement, pas d'authentification
PORT_PAR_DEFAUT = 9080  # surchargeable par la variable SCRAPPER_UI_PORT
SOURCES = Path(__file__).resolve().parent.parent  # src/
CODE_ECHEC_CONNEXION = 1


class ConnexionImpossible(Exception):
    """Démarrage impossible : PocketBase mal configuré, refusé ou injoignable."""


def connecter_catalogue() -> tuple[ListerCategories, ListerProduitsDeCategorie]:
    """Connexion PocketBase depuis l'environnement ; messages sans le jeton."""
    try:
        config = lire_config()
    except ConfigurationManquante as e:
        raise ConnexionImpossible(str(e)) from e
    try:
        depots = connecter(config)
    except JetonRefuse as e:
        raise ConnexionImpossible(f"jeton refusé ({e})") from e
    except JetonExpire as e:
        raise ConnexionImpossible(str(e)) from e
    except DepotIndisponible as e:
        raise ConnexionImpossible(
            f"serveur injoignable ou en erreur à {config.url} ({e})"
        ) from e
    if expire_bientot(depots.expiration_jeton, datetime.now(timezone.utc)):
        print(
            "Attention : le jeton PocketBase expire le "
            f"{depots.expiration_jeton:%Y-%m-%d %H:%M} UTC",
            file=sys.stderr,
        )
    lister_produits = ListerProduitsDeCategorie(
        depots.categories, depots.produits, depots.prix, depots.magasins
    )
    return ListerCategories(depots.categories), lister_produits


def enregistrer_pages(
    lister_categories: ListerCategories, lister_produits: ListerProduitsDeCategorie
) -> None:
    accueil.enregistrer()
    catalogue.enregistrer(lister_categories, entete)
    produits.enregistrer(lister_produits, entete)


def demarrer(dev: bool) -> None:
    try:
        lister_categories, lister_produits = connecter_catalogue()
    except ConnexionImpossible as e:
        print(f"Erreur : connexion à PocketBase impossible : {e}", file=sys.stderr)
        sys.exit(CODE_ECHEC_CONNEXION)
    enregistrer_pages(lister_categories, lister_produits)
    ui.run(
        host=HOTE,
        port=int(os.environ.get("SCRAPPER_UI_PORT", PORT_PAR_DEFAUT)),
        title="Scrapper",
        reload=dev,
        show=False,
        uvicorn_reload_dirs=str(SOURCES),
    )


def main() -> None:
    """Commande `scrapper-ui` : mode production."""
    demarrer(dev=False)


# Exécuté par `python -m scrapper.main` et par le processus relancé à chaque
# rechargement (__mp_main__).
if __name__ in {"__main__", "__mp_main__"}:
    demarrer(dev=True)
