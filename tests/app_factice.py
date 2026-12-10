"""Fichier principal des tests d'interface (main_file de NiceGUI).

Enregistre les pages comme main.py, mais avec des dépôts factices : aucune
connexion à PocketBase sous pytest.
"""

from __future__ import annotations

from nicegui import ui

from scrapper.catalogue.application.lister_categories import ListerCategories
from scrapper.catalogue.application.lister_produits_de_categorie import (
    ListerProduitsDeCategorie,
)
from scrapper.main import enregistrer_pages
from tests.depot_ui import CATEGORIES, MAGASINS, PRIX, PRODUITS

enregistrer_pages(
    ListerCategories(CATEGORIES),
    ListerProduitsDeCategorie(CATEGORIES, PRODUITS, PRIX, MAGASINS),
)
ui.run()
