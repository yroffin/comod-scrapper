"""Critères d'acceptation de la page catalogue (docs/specs/ui.md).

Le contenu des lignes est rendu par le navigateur (gabarit Vue) : on vérifie
les lignes du tableau, pas le texte affiché.
"""

from __future__ import annotations

from nicegui import ui
from nicegui.testing import User

from scrapper.catalogue.domain.modeles import Categorie
from scrapper.catalogue.infrastructure.ui.catalogue import (
    AUCUNE_CATEGORIE,
    MARQUEUR_TABLEAU,
    chemin_produits,
)
from scrapper.ui.infrastructure.ui.entete import marqueur_menu
from tests.catalogue.fakes import CategoriesEnMemoire


async def test_le_menu_propose_accueil_et_catalogue(
    user: User, categories_ui: CategoriesEnMemoire
) -> None:
    await user.open("/")
    await user.should_see(kind=ui.link, content="Accueil")
    await user.should_see(kind=ui.link, content="Catalogue")


async def test_le_menu_catalogue_ouvre_la_page_et_est_mis_en_evidence(
    user: User, categories_ui: CategoriesEnMemoire
) -> None:
    await user.open("/")
    user.find(marker=marqueur_menu("/catalogue")).click()
    await user.should_see("Catégories")
    (catalogue,) = user.find(marker=marqueur_menu("/catalogue")).elements
    (accueil,) = user.find(marker=marqueur_menu("/")).elements
    assert catalogue.props.get("aria-current") == "page"
    assert "aria-current" not in accueil.props


async def test_affiche_les_categories_en_arborescence(
    user: User, categories_ui: CategoriesEnMemoire
) -> None:
    categories_ui.enregistrer(Categorie("a", nom="Alimentation"))
    categories_ui.enregistrer(Categorie("b", nom="Boissons", parent="a"))
    categories_ui.enregistrer(Categorie("c", parent="b"))
    await user.open("/catalogue")
    await user.should_see("3 catégories")
    (tableau,) = user.find(marker=MARQUEUR_TABLEAU).elements
    assert isinstance(tableau, ui.table)
    (ligne,) = tableau.rows
    assert ligne["libelle"] == "Alimentation"
    assert ligne["nb_sous_categories"] == 2
    assert ligne["descendants"] == [
        {"slug": "b", "libelle": "Boissons", "niveau": 1, "lien": "/catalogue/b"},
        {"slug": "c", "libelle": "c", "niveau": 2, "lien": "/catalogue/c"},
    ]


async def test_catalogue_vide(user: User, categories_ui: CategoriesEnMemoire) -> None:
    await user.open("/catalogue")
    await user.should_see(AUCUNE_CATEGORIE)
    await user.should_not_see(marker=MARQUEUR_TABLEAU)


async def test_chaque_categorie_est_un_lien_vers_ses_produits(
    user: User, categories_ui: CategoriesEnMemoire
) -> None:
    categories_ui.enregistrer(Categorie("a"))
    categories_ui.enregistrer(Categorie("b", parent="a"))
    await user.open("/catalogue")
    await user.should_see("2 catégories")
    (tableau,) = user.find(marker=MARQUEUR_TABLEAU).elements
    assert isinstance(tableau, ui.table)
    (ligne,) = tableau.rows
    assert ligne["lien"] == "/catalogue/a"
    assert [d["lien"] for d in ligne["descendants"]] == ["/catalogue/b"]


def test_le_slug_est_encode_dans_le_lien() -> None:
    assert (
        chemin_produits("fruits & légumes") == "/catalogue/fruits%20%26%20l%C3%A9gumes"
    )
