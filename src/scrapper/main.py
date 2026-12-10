"""Point d'entrée de l'interface (ADR 0004) : enregistre les pages et lance NiceGUI.

Seul module qui connaît toutes les implémentations concrètes.

- Production : `scrapper-ui` (sans rechargement automatique).
- Développement : `python -m scrapper.main` (rechargement automatique quand un
  fichier de src/ change). Le rechargement de NiceGUI réexécute le script de
  départ ; il ne fonctionne donc pas depuis la commande installée.
"""

from __future__ import annotations

import os
from pathlib import Path

from nicegui import ui

from scrapper.ui.infrastructure.ui import accueil

HOTE = "127.0.0.1"  # usage local uniquement, pas d'authentification
PORT_PAR_DEFAUT = 8080  # surchargeable par la variable SCRAPPER_UI_PORT
SOURCES = Path(__file__).resolve().parent.parent  # src/


def enregistrer_pages() -> None:
    accueil.enregistrer()


def demarrer(dev: bool) -> None:
    enregistrer_pages()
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


# Exécuté par `python -m scrapper.main`, par le processus relancé à chaque
# rechargement (__mp_main__) et par le plugin de test de NiceGUI.
if __name__ in {"__main__", "__mp_main__"}:
    demarrer(dev=True)
