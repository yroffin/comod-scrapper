"""Cas d'usage ListerCategories (docs/specs/catalogue.md)."""

from __future__ import annotations

from scrapper.catalogue.application.lister_categories import ListerCategories
from scrapper.catalogue.domain.modeles import Categorie
from tests.catalogue.fakes import CategoriesEnMemoire


def test_renvoie_l_arborescence_du_depot() -> None:
    depot = CategoriesEnMemoire("a")
    depot.enregistrer(Categorie("b", parent="a"))
    (a,) = ListerCategories(depot)()
    assert a.categorie.slug == "a"
    assert [n.categorie.slug for n in a.enfants] == ["b"]


def test_depot_vide() -> None:
    assert ListerCategories(CategoriesEnMemoire())() == []
