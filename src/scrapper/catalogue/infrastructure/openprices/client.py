"""Adaptateur HTTP de l'API Open Prices (implémente SourceDePrix).

Lecture seule, sans authentification. Au moins PAUSE_S entre deux requêtes ;
réponses 429 et 5xx (ou erreur réseau) réessayées avec attente croissante,
puis SourceIndisponible.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from datetime import date
from importlib.metadata import PackageNotFoundError, version
from typing import Protocol, TypeVar

import requests
from pydantic import ValidationError

from scrapper.catalogue.domain.source import (
    LieuSource,
    PrixSource,
    SourceIndisponible,
)
from scrapper.catalogue.infrastructure.openprices.modeles import (
    LieuApi,
    PageApi,
    PrixApi,
)

BASE = "https://prices.openfoodfacts.org/api/v1"
PAUSE_S = 0.5
TIMEOUT_S = 30
ATTENTES_S = (2.0, 4.0, 8.0)  # avant chaque nouvelle tentative
PAR_PAGE = 100
HTTP_INTROUVABLE = 404
HTTP_TROP_DE_REQUETES = 429
HTTP_ERREUR_SERVEUR = 500


def user_agent() -> str:
    try:
        v = version("comod-scrapper")
    except PackageNotFoundError:
        v = "dev"
    return f"comod-scrapper/{v}"


class Horloge(Protocol):
    def monotonic(self) -> float: ...

    def sleep(self, secondes: float) -> None: ...


class HorlogeSysteme:
    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, secondes: float) -> None:
        time.sleep(secondes)


Params = dict[str, str | int]


class OpenPricesHttp:
    def __init__(
        self,
        session: requests.Session | None = None,
        horloge: Horloge | None = None,
        pause: float = PAUSE_S,
        base: str = BASE,
    ) -> None:
        self.session = session or requests.Session()
        self.session.headers.update(
            {"User-Agent": user_agent(), "Accept": "application/json"}
        )
        self.horloge = horloge or HorlogeSysteme()
        self.pause = pause
        self.base = base
        self._dernier = float("-inf")

    def _une_requete(self, chemin: str, params: Params) -> requests.Response | None:
        """La réponse, ou None si elle mérite une nouvelle tentative."""
        attente = self.pause - (self.horloge.monotonic() - self._dernier)
        if attente > 0:
            self.horloge.sleep(attente)
        try:
            r = self.session.get(self.base + chemin, params=params, timeout=TIMEOUT_S)
        except requests.RequestException:
            return None
        finally:
            self._dernier = self.horloge.monotonic()
        if (
            r.status_code == HTTP_TROP_DE_REQUETES
            or r.status_code >= HTTP_ERREUR_SERVEUR
        ):
            return None
        return r

    def _reponse(self, chemin: str, params: Params) -> requests.Response:
        for attente in ATTENTES_S:
            r = self._une_requete(chemin, params)
            if r is not None:
                return r
            self.horloge.sleep(attente)
        r = self._une_requete(chemin, params)
        if r is None:
            raise SourceIndisponible(f"Open Prices indisponible : {chemin}")
        return r

    def _get(self, chemin: str, params: Params | None = None) -> object | None:
        """JSON de la réponse ; None si 404."""
        r = self._reponse(chemin, params or {})
        if r.status_code == HTTP_INTROUVABLE:
            return None
        if not r.ok:
            raise SourceIndisponible(f"Open Prices : HTTP {r.status_code} sur {chemin}")
        try:
            donnees: object = r.json()
        except ValueError as e:
            raise SourceIndisponible(
                f"Open Prices : JSON illisible sur {chemin}"
            ) from e
        return donnees

    def _page(self, chemin: str, params: Params) -> PageApi:
        donnees = self._get(chemin, params)
        try:
            return PageApi.model_validate(donnees)
        except ValidationError as e:
            raise SourceIndisponible(
                f"Open Prices : réponse inattendue sur {chemin}"
            ) from e

    def _pages(self, chemin: str, params: Params) -> Iterator[PageApi]:
        numero = 1
        while True:
            page = self._page(chemin, {**params, "page": numero, "size": PAR_PAGE})
            yield page
            if numero >= page.pages:
                return
            numero += 1

    def lieu(self, id: str) -> LieuSource | None:
        donnees = self._get(f"/locations/{id}")
        if donnees is None:
            return None
        try:
            return LieuApi.model_validate(donnees).vers_domaine()
        except ValidationError as e:
            raise SourceIndisponible(f"Open Prices : lieu {id} illisible") from e

    def lieux(self, marque: str, ville: str | None = None) -> list[LieuSource]:
        params: Params = {"osm_brand": marque, "order_by": "-price_count"}
        if ville:
            params["osm_address_city__like"] = ville
        return [
            _valider(LieuApi, item).vers_domaine()
            for page in self._pages("/locations", params)
            for item in page.items
        ]

    def pages_de_prix(
        self, lieu_id: str, depuis: date | None = None
    ) -> Iterator[list[PrixSource]]:
        params: Params = {"location_id": lieu_id, "order_by": "date"}
        if depuis is not None:
            params["date__gte"] = depuis.isoformat()
        for page in self._pages("/prices", params):
            yield [_valider(PrixApi, item).vers_domaine() for item in page.items]


M = TypeVar("M", LieuApi, PrixApi)


def _valider(modele: type[M], item: dict[str, object]) -> M:
    try:
        return modele.model_validate(item)
    except ValidationError as e:
        raise SourceIndisponible(
            f"Open Prices : {modele.__name__} illisible ({item.get('id')!r})"
        ) from e
