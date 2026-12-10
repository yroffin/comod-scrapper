"""Dépôts factices partagés entre les tests de page et tests/app_factice.py
(exécuté par la fixture `user` de NiceGUI)."""

from __future__ import annotations

from tests.catalogue.fakes import (
    CategoriesEnMemoire,
    MagasinsEnMemoire,
    PrixEnMemoire,
    ProduitsEnMemoire,
)

CATEGORIES = CategoriesEnMemoire()
PRODUITS = ProduitsEnMemoire()
PRIX = PrixEnMemoire()
MAGASINS = MagasinsEnMemoire()


def vider() -> None:
    CATEGORIES.categories.clear()
    PRODUITS.produits.clear()
    PRIX.releves.clear()
    MAGASINS.magasins.clear()
    MAGASINS.lectures.clear()
