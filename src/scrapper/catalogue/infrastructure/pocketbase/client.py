"""Client HTTP minimal de l'API PocketBase (records + validation du jeton).

Authentification par jeton « impersonate » du bot, fourni par la
configuration et non renouvelable. PocketBase traite une requête avec un
jeton expiré, invalide ou révoqué comme anonyme : une liste renvoie 200 et
zéro résultat, sans erreur. D'où :
- `valider_jeton()` au démarrage : jeton lisible, pas expiré, puis accepté par
  le serveur (`auth-refresh`, qui accepte les jetons non renouvelables depuis
  PocketBase v0.29.0 et renvoie le même jeton) ;
- avant chaque requête, l'expiration (champ `exp` du JWT) est comparée à
  l'heure courante : jeton expiré, la requête n'est pas envoyée ;
- une réponse 401 lève JetonRefuse, sans nouvelle tentative.
"""

from __future__ import annotations

import base64
import binascii
import json
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import requests

from scrapper.catalogue.infrastructure.pocketbase.config import ConfigPocketBase
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    DepotIndisponible,
    EcritureRefusee,
    JetonExpire,
    JetonRefuse,
)

Enregistrement = dict[str, Any]  # enregistrement PocketBase brut (JSON)

COLLECTION_BOTS = "courseu_bots"
PAR_PAGE = 500
TIMEOUT_S = 10
HTTP_NON_AUTORISE = 401
HTTP_INTROUVABLE = 404
HTTP_ERREUR_SERVEUR = 500
HTTP_ERREUR_CLIENT = 400


def litteral(valeur: str) -> str:
    """Chaîne utilisable dans un filtre PocketBase (guillemets échappés)."""
    return '"' + valeur.replace("\\", "\\\\").replace('"', '\\"') + '"'


def expiration_jeton(jeton: str) -> float:
    """Date d'expiration (epoch) lue dans le JWT ; 0 si illisible."""
    try:
        charge = jeton.split(".")[1]
        charge += "=" * (-len(charge) % 4)
        return float(json.loads(base64.urlsafe_b64decode(charge))["exp"])
    except (IndexError, KeyError, ValueError, TypeError, binascii.Error):
        return 0.0


class ClientPocketBase:
    def __init__(
        self,
        config: ConfigPocketBase,
        session: requests.Session | None = None,
        par_page: int = PAR_PAGE,
        horloge: Callable[[], float] = time.time,
    ) -> None:
        self._config = config
        self._session = session or requests.Session()
        self._par_page = par_page
        self._horloge = horloge
        self._expiration = expiration_jeton(config.jeton)

    # --- jeton ----------------------------------------------------------------

    def expiration(self) -> datetime:
        """Date d'expiration du jeton, en UTC."""
        return datetime.fromtimestamp(self._expiration, tz=timezone.utc)

    def _verifier_expiration(self) -> None:
        if self._horloge() >= self._expiration:
            raise JetonExpire(self.expiration())

    def valider_jeton(self) -> None:
        """Contrôles du démarrage ; le premier échec lève une erreur."""
        if self._expiration <= 0:
            raise JetonRefuse("jeton PocketBase illisible (JWT sans champ exp)")
        self._verifier_expiration()
        chemin = f"/api/collections/{COLLECTION_BOTS}/auth-refresh"
        r = self._envoyer("POST", chemin)
        if r.status_code >= HTTP_ERREUR_SERVEUR:
            raise DepotIndisponible(f"PocketBase en erreur (HTTP {r.status_code})")
        if r.status_code >= HTTP_ERREUR_CLIENT:
            raise JetonRefuse(
                f"jeton PocketBase refusé pour la collection {COLLECTION_BOTS} "
                f"(HTTP {r.status_code})"
            )

    # --- transport ------------------------------------------------------------

    def _envoyer(
        self,
        methode: str,
        chemin: str,
        *,
        params: dict[str, str | int] | None = None,
        json: object = None,
    ) -> requests.Response:
        try:
            return self._session.request(
                methode,
                self._config.url + chemin,
                params=params,
                json=json,
                headers={"Authorization": self._config.jeton},
                timeout=TIMEOUT_S,
            )
        except requests.RequestException as e:
            raise DepotIndisponible(
                f"PocketBase injoignable ({self._config.url}) : {type(e).__name__}"
            ) from e

    def _requete(
        self,
        methode: str,
        chemin: str,
        *,
        params: dict[str, str | int] | None = None,
        json: object = None,
        accepter_404: bool = False,
    ) -> Any:
        self._verifier_expiration()
        r = self._envoyer(methode, chemin, params=params, json=json)
        if r.status_code == HTTP_NON_AUTORISE:
            raise JetonRefuse(
                f"{methode} {chemin} : jeton PocketBase refusé (HTTP 401)"
            )
        if accepter_404 and r.status_code == HTTP_INTROUVABLE:
            return None
        if r.status_code >= HTTP_ERREUR_SERVEUR:
            raise DepotIndisponible(
                f"PocketBase en erreur : {methode} {chemin} (HTTP {r.status_code})"
            )
        if r.status_code >= HTTP_ERREUR_CLIENT:
            raise EcritureRefusee(
                f"{methode} {chemin} refusé (HTTP {r.status_code}) : {r.text}"
            )
        return r.json() if r.content else None

    # --- enregistrements ------------------------------------------------------

    @staticmethod
    def _records(collection: str) -> str:
        return f"/api/collections/{collection}/records"

    def voir(self, collection: str, id: str) -> Enregistrement | None:
        resultat: Enregistrement | None = self._requete(
            "GET", f"{self._records(collection)}/{id}", accepter_404=True
        )
        return resultat

    def _lire_page(
        self, collection: str, params: dict[str, str | int]
    ) -> list[Enregistrement]:
        reponse = self._requete("GET", self._records(collection), params=params)
        items: list[Enregistrement] = reponse["items"]
        return items

    @staticmethod
    def _params(
        taille: int, filtre: str, tri: str, expand: str
    ) -> dict[str, str | int]:
        params: dict[str, str | int] = {"page": 1, "perPage": taille, "skipTotal": 1}
        options = (("filter", filtre), ("sort", tri), ("expand", expand))
        params.update({cle: valeur for cle, valeur in options if valeur})
        return params

    def page(
        self,
        collection: str,
        taille: int,
        filtre: str = "",
        tri: str = "",
        expand: str = "",
    ) -> list[Enregistrement]:
        """La première page de `taille` résultats."""
        return self._lire_page(collection, self._params(taille, filtre, tri, expand))

    def premier(
        self, collection: str, filtre: str, tri: str = "", expand: str = ""
    ) -> Enregistrement | None:
        items = self.page(collection, 1, filtre, tri, expand)
        return items[0] if items else None

    def lister(
        self, collection: str, filtre: str = "", tri: str = "", expand: str = ""
    ) -> list[Enregistrement]:
        """Tous les résultats : parcourt les pages jusqu'à une page incomplète."""
        params = self._params(self._par_page, filtre, tri, expand)
        tous: list[Enregistrement] = []
        while True:
            items = self._lire_page(collection, params)
            tous.extend(items)
            if len(items) < self._par_page:
                return tous
            params["page"] = int(params["page"]) + 1

    def compter(self, collection: str, filtre: str = "") -> int:
        params: dict[str, str | int] = {"page": 1, "perPage": 1}
        if filtre:
            params["filter"] = filtre
        return int(
            self._requete("GET", self._records(collection), params=params)["totalItems"]
        )

    def creer(self, collection: str, donnees: Enregistrement) -> Enregistrement:
        resultat: Enregistrement = self._requete(
            "POST", self._records(collection), json=donnees
        )
        return resultat

    def modifier(
        self, collection: str, id: str, donnees: Enregistrement
    ) -> Enregistrement:
        resultat: Enregistrement = self._requete(
            "PATCH", f"{self._records(collection)}/{id}", json=donnees
        )
        return resultat
