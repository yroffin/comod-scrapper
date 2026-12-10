"""(Re)génère les sorties de référence de tests/browse/golden/.

Usage : python -m tests.browse.generer_golden [module:fonction]
Par défaut la commande actuelle (scrapper.browse.infrastructure.cli:main).
À ne relancer que pour un changement de comportement voulu et documenté.
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import cast

from tests.browse.harnais import executer
from tests.browse.scenarios import SCENARIOS, Scenario

GOLDEN = Path(__file__).parent / "golden"
CIBLE = "scrapper.browse.infrastructure.cli:main"


def fichier_golden(s: Scenario) -> Path:
    return GOLDEN / f"{s.nom}.json"


def main() -> None:
    module, fonction = (sys.argv[1] if len(sys.argv) > 1 else CIBLE).split(":")
    commande = getattr(importlib.import_module(module), fonction)
    GOLDEN.mkdir(exist_ok=True)
    for s in SCENARIOS:
        with tempfile.TemporaryDirectory() as d:
            r = executer(commande, s.argv, s.routes, Path(d))
        contenu = cast(dict[str, object], asdict(r))
        fichier_golden(s).write_text(
            json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"{s.nom}: code {r.code}, {len(r.urls)} requêtes")


if __name__ == "__main__":
    main()
