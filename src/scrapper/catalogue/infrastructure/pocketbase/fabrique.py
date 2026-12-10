"""Assemblage des dépôts PocketBase à partir de l'environnement.

À appeler au démarrage d'une application : une variable manquante
(ConfigurationManquante), un jeton refusé (JetonRefuse) ou expiré
(JetonExpire), ou un serveur injoignable (DepotIndisponible) arrête le
démarrage, sans afficher le jeton.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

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

SEUIL_EXPIRATION_PROCHE = timedelta(days=7)


def expire_bientot(expiration: datetime, maintenant: datetime) -> bool:
    """Vrai si le jeton expire dans moins de SEUIL_EXPIRATION_PROCHE."""
    return expiration - maintenant < SEUIL_EXPIRATION_PROCHE


@dataclass(frozen=True)
class DepotsPocketBase:
    magasins: MagasinPocketBase
    categories: CategoriePocketBase
    produits: ProduitPocketBase
    prix: PrixPocketBase
    collectes: CollectePocketBase
    expiration_jeton: datetime  # UTC


def connecter(
    config: ConfigPocketBase,
    session: requests.Session | None = None,
    par_page: int = PAR_PAGE,
) -> DepotsPocketBase:
    client = ClientPocketBase(config, session=session, par_page=par_page)
    client.valider_jeton()
    return DepotsPocketBase(
        magasins=MagasinPocketBase(client),
        categories=CategoriePocketBase(client),
        produits=ProduitPocketBase(client),
        prix=PrixPocketBase(client),
        collectes=CollectePocketBase(client),
        expiration_jeton=client.expiration(),
    )


def connecter_depuis_environnement(
    env: Mapping[str, str] | None = None,
) -> DepotsPocketBase:
    """Lit POCKETBASE_URL et POCKETBASE_BOT_TOKEN."""
    return connecter(lire_config(env))
