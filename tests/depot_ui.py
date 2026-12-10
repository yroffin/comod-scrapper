"""Dépôt de catégories factice partagé entre les tests de page et
tests/app_factice.py (exécuté par la fixture `user` de NiceGUI)."""

from __future__ import annotations

from tests.catalogue.fakes import CategoriesEnMemoire

CATEGORIES = CategoriesEnMemoire()
