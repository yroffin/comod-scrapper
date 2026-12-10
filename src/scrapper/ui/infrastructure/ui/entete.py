"""En-tête commun à toutes les pages : nom de l'application et menu."""

from __future__ import annotations

from nicegui import ui

NOM_APPLICATION = "Scrapper"

# (libellé, chemin) de chaque entrée du menu, dans l'ordre d'affichage.
MENU: list[tuple[str, str]] = [("Accueil", "/"), ("Catalogue", "/catalogue")]


def marqueur_menu(chemin: str) -> str:
    """Marqueur NiceGUI d'une entrée du menu (sert aux tests)."""
    return "menu:" + chemin


def entete(page_courante: str) -> None:
    """Affiche l'en-tête ; l'entrée `page_courante` est mise en évidence."""
    with ui.header().classes("items-center gap-6"):
        ui.label(NOM_APPLICATION).classes("text-xl font-bold")
        with ui.row().classes("gap-4"):
            for libelle, chemin in MENU:
                lien = ui.link(libelle, chemin).mark(marqueur_menu(chemin))
                lien.classes("text-white no-underline")
                if chemin == page_courante:
                    lien.classes("font-bold underline").props('aria-current="page"')
