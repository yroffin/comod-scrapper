"""Configuration de la connexion PocketBase, lue dans l'environnement (ADR 0002)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from scrapper.catalogue.infrastructure.pocketbase.erreurs import ConfigurationManquante

VAR_URL = "POCKETBASE_URL"
VAR_IDENTITE = "POCKETBASE_BOT_IDENTITY"
VAR_MOT_DE_PASSE = "POCKETBASE_BOT_PASSWORD"  # noqa: S105 - nom de variable, pas un secret


@dataclass(frozen=True)
class ConfigPocketBase:
    url: str
    identite: str
    mot_de_passe: str = field(repr=False)  # jamais affiché


def lire_config(env: Mapping[str, str] | None = None) -> ConfigPocketBase:
    """Lit les trois variables ; absente ou vide → ConfigurationManquante,
    dont le message nomme les variables mais jamais leurs valeurs."""
    source = os.environ if env is None else env
    noms = (VAR_URL, VAR_IDENTITE, VAR_MOT_DE_PASSE)
    manquantes = [nom for nom in noms if not source.get(nom)]
    if manquantes:
        raise ConfigurationManquante(
            "Variable(s) d'environnement manquante(s) : " + ", ".join(manquantes)
        )
    return ConfigPocketBase(
        url=source[VAR_URL].rstrip("/"),
        identite=source[VAR_IDENTITE],
        mot_de_passe=source[VAR_MOT_DE_PASSE],
    )
