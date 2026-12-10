"""Jetons JWT factices (non signés) : seul le champ `exp` est lu par le client."""

from __future__ import annotations

import base64
import json

EXP_LOINTAINE = 4_102_444_800  # 2100-01-01 UTC


def jeton_factice(exp: float = EXP_LOINTAINE) -> str:
    charge = (
        base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    )
    return f"entete.{charge}.signature"
