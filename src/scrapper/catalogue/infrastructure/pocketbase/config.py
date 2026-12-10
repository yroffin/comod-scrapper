"""Configuration de la connexion PocketBase, lue dans l'environnement (ADR 0002)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from scrapper.catalogue.infrastructure.pocketbase.erreurs import ConfigurationManquante

VAR_URL = "POCKETBASE_URL"
VAR_JETON = "POCKETBASE_BOT_TOKEN"  # noqa: S105 - nom de variable, pas un secret


@dataclass(frozen=True)
class ConfigPocketBase:
    url: str
    jeton: str = field(repr=False)  # jamais affiché


def lire_config(env: Mapping[str, str] | None = None) -> ConfigPocketBase:
    """Lit les deux variables ; absente ou vide → ConfigurationManquante,
    dont le message nomme les variables mais jamais leurs valeurs."""
    source = os.environ if env is None else env
    noms = (VAR_URL, VAR_JETON)
    manquantes = [nom for nom in noms if not source.get(nom)]
    if manquantes:
        raise ConfigurationManquante(
            "Variable(s) d'environnement manquante(s) : " + ", ".join(manquantes)
        )
    return ConfigPocketBase(
        url=source[VAR_URL].rstrip("/"),
        jeton=source[VAR_JETON],
    )
