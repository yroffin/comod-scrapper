"""Règles du domaine et cas d'usage ListerProduits, avec un faux catalogue."""

from __future__ import annotations

from scrapper.browse.application.cas_usage import ListerProduits
from scrapper.browse.domain.modeles import Magasin, PageRayon, Produit, Rayon
from scrapper.browse.domain.regles import (
    aucun_prix,
    filtrer_par_id,
    nombre_pages,
    pages_a_lire,
)


def produit(id_: str, prix: float | None = 1.0) -> Produit:
    return Produit(id_, None, f"P{id_}", prix, None, None, True, "")


class FauxCatalogue:
    def __init__(self, pages: list[PageRayon]) -> None:
        self.pages = pages
        self.lues: list[int] = []

    def choisir_magasin(self) -> Magasin:
        return Magasin("m", None, "M")

    def rayons(self) -> list[Rayon]:
        return []

    def page_rayon(self, rayon: str, page: int) -> PageRayon:
        self.lues.append(page)
        return self.pages[page - 1] if page <= len(self.pages) else PageRayon([], None)


class JournalMemoire:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def info(self, message: str) -> None:
        self.messages.append(message)


def test_regles_de_pagination() -> None:
    assert nombre_pages(3761) == 209
    assert nombre_pages(36) == 2
    assert nombre_pages(37) == 3
    assert pages_a_lire(25) == 20
    assert pages_a_lire(3) == 3


def test_aucun_prix() -> None:
    assert aucun_prix([produit("1", None)])
    assert not aucun_prix([produit("1", None), produit("2", 2.0)])
    assert not aucun_prix([])


def test_filtrer_par_id() -> None:
    assert filtrer_par_id([produit("1"), produit("2")], "2") == [produit("2")]


def test_s_arrete_a_la_derniere_page_reelle() -> None:
    pleine = PageRayon([produit(str(i)) for i in range(18)], 20)
    cat = FauxCatalogue([pleine, PageRayon([produit("a"), produit("b")], 20), pleine])
    journal = JournalMemoire()
    prods = list(ListerProduits(cat, journal)("r", pages=10))
    assert len(prods) == 20
    assert cat.lues == [1, 2]
    assert journal.messages == ["r : 20 produits (2 pages)"]


def test_s_arrete_sur_page_vide_sans_total() -> None:
    cat = FauxCatalogue([PageRayon([produit("1")], None), PageRayon([], None)])
    journal = JournalMemoire()
    assert len(list(ListerProduits(cat, journal)("r", pages=5))) == 1
    assert cat.lues == [1, 2]
    assert journal.messages == []


def test_plafond_de_pages() -> None:
    cat = FauxCatalogue([PageRayon([produit(str(p))], 1000) for p in range(30)])
    list(ListerProduits(cat, JournalMemoire())("r", pages=25))
    assert cat.lues == list(range(1, 21))
