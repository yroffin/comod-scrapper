"""Produits d'une catégorie avec leur dernier prix (docs/specs/catalogue.md,
« ListerProduitsDeCategorie »)."""

from __future__ import annotations

from dataclasses import dataclass

from scrapper.catalogue.domain.arborescence import cle_de_tri
from scrapper.catalogue.domain.modeles import (
    Categorie,
    Magasin,
    Produit,
    ReleveDePrix,
)


def libelle_produit(produit: Produit) -> str:
    """Nom du produit ; à défaut, son product_id."""
    return produit.nom or produit.product_id


@dataclass(frozen=True)
class ProduitAvecPrix:
    """Un produit, sa catégorie et son dernier relevé tous magasins confondus."""

    produit: Produit
    categorie: Categorie
    releve: ReleveDePrix | None = None
    magasin: Magasin | None = None

    @property
    def libelle(self) -> str:
        return libelle_produit(self.produit)


@dataclass(frozen=True)
class ProduitsDeCategorie:
    categorie: Categorie
    libelle: str
    produits: tuple[ProduitAvecPrix, ...]


def trier_produits(produits: list[ProduitAvecPrix]) -> tuple[ProduitAvecPrix, ...]:
    """Tri sur le libellé sans casse ni accents, puis sur product_id."""
    return tuple(
        sorted(produits, key=lambda p: (cle_de_tri(p.libelle), p.produit.product_id))
    )
