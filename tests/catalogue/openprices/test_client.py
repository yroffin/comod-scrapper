"""Client Open Prices, hors ligne : session HTTP factice rejouant des réponses
enregistrées depuis l'API (reponses/)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import requests

from scrapper.catalogue.domain.source import SourceIndisponible
from scrapper.catalogue.infrastructure.openprices.client import (
    ATTENTES_S,
    PAUSE_S,
    OpenPricesHttp,
)

REPONSES = Path(__file__).parent / "reponses"


def enregistree(nom: str) -> Any:
    return json.loads((REPONSES / nom).read_text(encoding="utf-8"))


def reponse(statut: int, corps: Any = None) -> requests.Response:
    r = requests.Response()
    r.status_code = statut
    r._content = json.dumps(corps).encode() if corps is not None else b""
    return r


@dataclass
class HorlogeFactice:
    t: float = 0.0
    attentes: list[float] = field(default_factory=list)
    instants: list[float] = field(default_factory=list)

    def monotonic(self) -> float:
        return self.t

    def sleep(self, secondes: float) -> None:
        self.attentes.append(secondes)
        self.t += secondes


class SessionFactice(requests.Session):
    def __init__(self, horloge: HorlogeFactice, *reponses: requests.Response) -> None:
        super().__init__()
        self.horloge = horloge
        self.reponses = list(reponses)
        self.appels: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str | bytes, **kwargs: Any) -> requests.Response:
        self.horloge.instants.append(self.horloge.t)
        self.appels.append((str(url), dict(kwargs.get("params") or {})))
        r = self.reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def client(*reponses: requests.Response) -> tuple[OpenPricesHttp, SessionFactice]:
    horloge = HorlogeFactice()
    session = SessionFactice(horloge, *reponses)
    return OpenPricesHttp(session=session, horloge=horloge), session


def test_lieu_lu_depuis_l_api() -> None:
    c, session = client(reponse(200, enregistree("lieu_11.json")))
    lieu = c.lieu("11")
    assert lieu is not None
    assert (lieu.id, lieu.nom, lieu.ville) == ("11", "Super U", "Grenoble")
    assert session.appels[0][0].endswith("/locations/11")
    assert str(session.headers["User-Agent"]).startswith("comod-scrapper/")


def test_lieu_inconnu() -> None:
    c, _ = client(reponse(404, {"detail": "Not Found"}))
    assert c.lieu("999") is None


def test_prix_convertis() -> None:
    c, session = client(reponse(200, enregistree("prix_11.json")))
    (page,) = list(c.pages_de_prix("11", date(2026, 1, 1)))
    assert len(page) == 3
    premier = page[0]
    assert premier.type == "PRODUCT"
    assert premier.code == "3017760819121"
    assert premier.prix == Decimal("1.55")
    assert premier.produit is not None
    assert premier.produit.categories[-1] == "en:filled-biscuits"
    params = session.appels[0][1]
    assert params["location_id"] == "11"
    assert params["date__gte"] == "2026-01-01"
    assert params["order_by"] == "date"


def test_pagination_jusqu_a_la_derniere_page() -> None:
    vide = {"items": [], "page": 1, "pages": 2, "size": 100, "total": 0}
    c, session = client(reponse(200, vide), reponse(200, {**vide, "page": 2}))
    assert len(list(c.pages_de_prix("11"))) == 2
    assert [a[1]["page"] for a in session.appels] == [1, 2]


def test_pause_entre_deux_requetes() -> None:
    c, session = client(reponse(404), reponse(404))
    c.lieu("1")
    c.lieu("2")
    i = session.horloge.instants
    assert i[1] - i[0] >= PAUSE_S


def test_429_puis_200_reessaye() -> None:
    c, session = client(reponse(429), reponse(200, enregistree("lieu_11.json")))
    assert c.lieu("11") is not None
    assert ATTENTES_S[0] in session.horloge.attentes


def test_erreur_reseau_reessayee() -> None:
    erreur: Any = requests.ConnectionError("coupure")
    c, _ = client(erreur, reponse(200, enregistree("lieu_11.json")))
    assert c.lieu("11") is not None


def test_5xx_persistant_source_indisponible() -> None:
    c, session = client(*[reponse(503)] * (len(ATTENTES_S) + 1))
    with pytest.raises(SourceIndisponible):
        c.lieu("11")
    assert len(session.appels) == len(ATTENTES_S) + 1


def test_reponse_inattendue_source_indisponible() -> None:
    c, _ = client(reponse(200, {"pas": "une page"}))
    with pytest.raises(SourceIndisponible):
        list(c.pages_de_prix("11"))
