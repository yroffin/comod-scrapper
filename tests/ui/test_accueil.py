"""Critères d'acceptation de la page d'accueil (docs/specs/ui.md)."""

from __future__ import annotations

from nicegui import ui
from nicegui.testing import User

from scrapper.ui.infrastructure.ui.entete import marqueur_menu


async def test_ouvrir_la_racine_affiche_l_accueil(user: User) -> None:
    await user.open("/")
    await user.should_see("Scrapper")
    await user.should_see(kind=ui.link, content="Accueil")


async def test_l_entree_accueil_est_mise_en_evidence(user: User) -> None:
    await user.open("/")
    (lien,) = user.find(marker=marqueur_menu("/")).elements
    assert lien.props.get("aria-current") == "page"
