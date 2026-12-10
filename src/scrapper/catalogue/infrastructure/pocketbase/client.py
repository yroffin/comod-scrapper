"""Client HTTP minimal de l'API PocketBase 0.23 (records + authentification).

Renouvellement du jeton : PocketBase ne renvoie pas 401 pour un jeton expiré
sur une liste ; les règles d'accès filtrent tout et la réponse est 200 avec
une liste vide. Le jeton est donc renouvelé AVANT son expiration (champ `exp`
du JWT, avec une marge), et un 401 éventuel déclenche une ré-authentification
puis une seule nouvelle tentative.
"""

from __future__ import annotations

import base64
import binascii
import json
import time
from collections.abc import Callable
from typing import Any

import requests

from scrapper.catalogue.infrastructure.pocketbase.config import ConfigPocketBase
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    AuthentificationRefusee,
    DepotIndisponible,
    EcritureRefusee,
)

Enregistrement = dict[str, Any]  # enregistrement PocketBase brut (JSON)

COLLECTION_BOTS = "courseu_bots"
PAR_PAGE = 500
TIMEOUT_S = 10
MARGE_JETON_S = 60  # renouvellement avant expiration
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
        self._jeton: str | None = None
        self._expiration = 0.0

    # --- authentification ---------------------------------------------------

    def authentifier(self) -> None:
        chemin = f"/api/collections/{COLLECTION_BOTS}/auth-with-password"
        identifiants = {
            "identity": self._config.identite,
            "password": self._config.mot_de_passe,
        }
        r = self._envoyer("POST", chemin, json=identifiants, avec_jeton=False)
        if r.status_code >= HTTP_ERREUR_SERVEUR:
            raise DepotIndisponible(f"PocketBase en erreur (HTTP {r.status_code})")
        if r.status_code >= HTTP_ERREUR_CLIENT:
            raise AuthentificationRefusee(
                f"Authentification PocketBase refusée pour {self._config.identite!r} "
                f"(HTTP {r.status_code})"
            )
        self._jeton = str(r.json()["token"])
        self._expiration = expiration_jeton(self._jeton)

    def _jeton_a_renouveler(self) -> bool:
        return (
            self._jeton is None or self._horloge() >= self._expiration - MARGE_JETON_S
        )

    # --- transport ------------------------------------------------------------

    def _envoyer(
        self,
        methode: str,
        chemin: str,
        *,
        params: dict[str, str | int] | None = None,
        json: object = None,
        avec_jeton: bool = True,
    ) -> requests.Response:
        entetes = {"Authorization": self._jeton} if avec_jeton and self._jeton else {}
        try:
            return self._session.request(
                methode,
                self._config.url + chemin,
                params=params,
                json=json,
                headers=entetes,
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
        if self._jeton_a_renouveler():
            self.authentifier()
        r = self._envoyer(methode, chemin, params=params, json=json)
        if r.status_code == HTTP_NON_AUTORISE:
            self.authentifier()
            r = self._envoyer(methode, chemin, params=params, json=json)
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
