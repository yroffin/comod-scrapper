"""Page d'accueil `/` (docs/specs/ui.md) : en-tête seul pour l'instant."""

from __future__ import annotations

from nicegui import ui

from scrapper.ui.infrastructure.ui.entete import NOM_APPLICATION, entete

CHEMIN = "/"


def enregistrer() -> None:
    """Déclare la page auprès de NiceGUI."""

    @ui.page(CHEMIN, title=NOM_APPLICATION)
    def accueil() -> None:
        entete(CHEMIN)
