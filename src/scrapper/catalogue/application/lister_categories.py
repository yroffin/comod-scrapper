"""Cas d'usage ListerCategories (docs/specs/catalogue.md)."""

from __future__ import annotations

from scrapper.catalogue.domain.arborescence import (
    NoeudCategorie,
    construire_arborescence,
)
from scrapper.catalogue.domain.ports import CategorieRepository


class ListerCategories:
    """Renvoie les catégories du catalogue rangées en arborescence triée."""

    def __init__(self, categories: CategorieRepository) -> None:
        self._categories = categories

    def __call__(self) -> list[NoeudCategorie]:
        return construire_arborescence(self._categories.lister())
