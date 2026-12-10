"""Plugin de test de NiceGUI (fixture `user`, ADR 0004)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.catalogue.fakes import CategoriesEnMemoire
from tests.depot_ui import CATEGORIES

pytest_plugins = ["nicegui.testing.user_plugin"]


@pytest.fixture
def categories_ui() -> Iterator[CategoriesEnMemoire]:
    """Dépôt lu par les pages ; vidé avant et après chaque test."""
    CATEGORIES.categories.clear()
    yield CATEGORIES
    CATEGORIES.categories.clear()
