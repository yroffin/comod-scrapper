"""La commande produit exactement ce que produisait l'ancien script :
stdout, stderr, code de sortie, fichiers écrits et URL appelées.

Références : tests/browse/golden/, produites par scrapper/coursesu_produits.py
avant sa suppression (docs/changes/2026-12-migration-script-scrapper.md).
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from scrapper.browse.infrastructure.cli import main
from tests.browse.generer_golden import fichier_golden
from tests.browse.harnais import executer
from tests.browse.scenarios import SCENARIOS, Scenario


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.nom)
def test_sortie_identique_a_l_ancien_script(scenario: Scenario, tmp_path: Path) -> None:
    attendu = json.loads(fichier_golden(scenario).read_text(encoding="utf-8"))
    obtenu = asdict(executer(main, scenario.argv, scenario.routes, tmp_path))
    assert obtenu == attendu
