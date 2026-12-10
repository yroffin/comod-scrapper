"""Plugin de test de NiceGUI (fixture `user`, ADR 0004)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import pytest

from tests import depot_ui
from tests.catalogue.fakes import (
    CategoriesEnMemoire,
    MagasinsEnMemoire,
    PrixEnMemoire,
    ProduitsEnMemoire,
)

pytest_plugins = ["nicegui.testing.user_plugin"]


@dataclass(frozen=True)
class CatalogueUi:
    categories: CategoriesEnMemoire
    produits: ProduitsEnMemoire
    prix: PrixEnMemoire
    magasins: MagasinsEnMemoire


@pytest.fixture
def catalogue_ui() -> Iterator[CatalogueUi]:
    """Dépôts lus par les pages ; vidés avant et après chaque test."""
    depot_ui.vider()
    yield CatalogueUi(
        depot_ui.CATEGORIES, depot_ui.PRODUITS, depot_ui.PRIX, depot_ui.MAGASINS
    )
    depot_ui.vider()


@pytest.fixture
def categories_ui(catalogue_ui: CatalogueUi) -> CategoriesEnMemoire:
    return catalogue_ui.categories
