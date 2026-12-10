"""Critères « Produits d'une catégorie » (docs/specs/catalogue.md)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from scrapper.catalogue.application.lister_produits_de_categorie import (
    ListerProduitsDeCategorie,
)
from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import (
    Categorie,
    Magasin,
    Produit,
    ReleveDePrix,
)
from tests.catalogue.fakes import (
    T0,
    CategoriesEnMemoire,
    MagasinsEnMemoire,
    PrixEnMemoire,
    ProduitsEnMemoire,
)


class Catalogue:
    def __init__(self) -> None:
        self.categories = CategoriesEnMemoire()
        self.produits = ProduitsEnMemoire()
        self.prix = PrixEnMemoire()
        self.magasins = MagasinsEnMemoire()
        self.lister = ListerProduitsDeCategorie(
            self.categories, self.produits, self.prix, self.magasins
        )

    def releve(self, product_id: str, store_id: str, prix: str, minutes: int) -> None:
        self.prix.ajouter(
            ReleveDePrix(
                product_id, store_id, Decimal(prix), T0 + timedelta(minutes=minutes)
            )
        )


@pytest.fixture
def catalogue() -> Catalogue:
    c = Catalogue()
    c.categories.enregistrer(Categorie("a", nom="Alimentation"))
    c.categories.enregistrer(Categorie("b", parent="a"))
    c.categories.enregistrer(Categorie("c", parent="b"))
    return c


def ids(c: Catalogue, slug: str) -> list[str]:
    return [p.produit.product_id for p in c.lister(slug).produits]


def test_produits_de_la_categorie_et_de_ses_descendants(catalogue: Catalogue) -> None:
    for pid, slug in [("pa", "a"), ("pb", "b"), ("pc", "c")]:
        catalogue.produits.enregistrer(Produit(pid, slug))
    assert ids(catalogue, "a") == ["pa", "pb", "pc"]
    assert ids(catalogue, "b") == ["pb", "pc"]
    resultat = catalogue.lister("a")
    assert resultat.categorie == Categorie("a", nom="Alimentation")
    assert resultat.libelle == "Alimentation"
    assert [p.categorie.slug for p in resultat.produits] == ["a", "b", "c"]


def test_slug_inconnu(catalogue: Catalogue) -> None:
    with pytest.raises(ReferenceInconnue):
        catalogue.lister("inconnu")


def test_aucun_produit(catalogue: Catalogue) -> None:
    assert catalogue.lister("a").produits == ()


def test_dernier_releve_et_son_magasin(catalogue: Catalogue) -> None:
    catalogue.produits.enregistrer(Produit("p1", "a"))
    catalogue.magasins.enregistrer(Magasin("s1", nom="Super U 1"))
    catalogue.magasins.enregistrer(Magasin("s2", nom="Super U 2"))
    catalogue.releve("p1", "s1", "1.50", minutes=0)
    catalogue.releve("p1", "s2", "1.70", minutes=10)
    (p,) = catalogue.lister("a").produits
    assert p.releve is not None
    assert p.releve.prix == Decimal("1.70")
    assert p.magasin == Magasin("s2", nom="Super U 2")


def test_produit_sans_releve(catalogue: Catalogue) -> None:
    catalogue.produits.enregistrer(Produit("p1", "a"))
    (p,) = catalogue.lister("a").produits
    assert p.releve is None
    assert p.magasin is None


def test_magasin_inconnu(catalogue: Catalogue) -> None:
    catalogue.produits.enregistrer(Produit("p1", "a"))
    catalogue.releve("p1", "s9", "1.00", minutes=0)
    (p,) = catalogue.lister("a").produits
    assert p.releve is not None
    assert p.magasin is None


def test_tri_sur_le_libelle_sans_casse_ni_accents(catalogue: Catalogue) -> None:
    catalogue.produits.enregistrer(Produit("p1", "a", nom="œufs"))
    catalogue.produits.enregistrer(Produit("p2", "a", nom="Beurre"))
    catalogue.produits.enregistrer(Produit("p3", "a", nom="éclairs"))
    catalogue.produits.enregistrer(Produit("d-sans-nom", "b"))
    libelles = [p.libelle for p in catalogue.lister("a").produits]
    assert libelles == ["Beurre", "d-sans-nom", "éclairs", "œufs"]


def test_magasin_lu_une_seule_fois(catalogue: Catalogue) -> None:
    catalogue.magasins.enregistrer(Magasin("s1"))
    for pid in ("p1", "p2", "p3"):
        catalogue.produits.enregistrer(Produit(pid, "a"))
        catalogue.releve(pid, "s1", "1.00", minutes=0)
    catalogue.lister("a")
    assert catalogue.magasins.lectures == ["s1"]
