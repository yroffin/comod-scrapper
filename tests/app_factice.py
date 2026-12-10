"""Fichier principal des tests d'interface (main_file de NiceGUI).

Enregistre les pages comme main.py, mais avec un dépôt factice : aucune
connexion à PocketBase sous pytest.
"""

from __future__ import annotations

from nicegui import ui

from scrapper.catalogue.application.lister_categories import ListerCategories
from scrapper.main import enregistrer_pages
from tests.depot_ui import CATEGORIES

enregistrer_pages(ListerCategories(CATEGORIES))
ui.run()
