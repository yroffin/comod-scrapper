"""Assemblage des dépôts PocketBase à partir de l'environnement.

À appeler au démarrage d'une application : une variable manquante
(ConfigurationManquante) ou une authentification refusée
(AuthentificationRefusee) arrête le démarrage, sans afficher le mot de passe.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import requests

from scrapper.catalogue.infrastructure.pocketbase.client import (
    PAR_PAGE,
    ClientPocketBase,
)
from scrapper.catalogue.infrastructure.pocketbase.config import (
    ConfigPocketBase,
    lire_config,
)
from scrapper.catalogue.infrastructure.pocketbase.depots import (
    CategoriePocketBase,
    CollectePocketBase,
    MagasinPocketBase,
    PrixPocketBase,
    ProduitPocketBase,
)


@dataclass(frozen=True)
class DepotsPocketBase:
    magasins: MagasinPocketBase
    categories: CategoriePocketBase
    produits: ProduitPocketBase
    prix: PrixPocketBase
    collectes: CollectePocketBase


def connecter(
    config: ConfigPocketBase,
    session: requests.Session | None = None,
    par_page: int = PAR_PAGE,
) -> DepotsPocketBase:
    client = ClientPocketBase(config, session=session, par_page=par_page)
    client.authentifier()
    return DepotsPocketBase(
        magasins=MagasinPocketBase(client),
        categories=CategoriePocketBase(client),
        produits=ProduitPocketBase(client),
        prix=PrixPocketBase(client),
        collectes=CollectePocketBase(client),
    )


def connecter_depuis_environnement(
    env: Mapping[str, str] | None = None,
) -> DepotsPocketBase:
    """Lit POCKETBASE_URL, POCKETBASE_BOT_IDENTITY, POCKETBASE_BOT_PASSWORD."""
    return connecter(lire_config(env))
