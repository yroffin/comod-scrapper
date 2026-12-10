"""Critères d'acceptation de docs/specs/scrapper.md, hors ligne."""

from __future__ import annotations

import re
from typing import Any

import pytest
import requests

from scrapper.browse.application.cas_usage import ListerProduits
from scrapper.browse.domain.modeles import Bloque
from scrapper.browse.domain.regles import PAGES_MAX
from scrapper.browse.infrastructure.client_coursesu import PAUSE_S, CoursesuHttp
from scrapper.browse.infrastructure.html_coursesu import BASE, parse_page
from tests.browse.harnais import Route, _reponse


def tuile(contenu: str) -> str:
    return f'<li class="grid-tile"><div class="product-tile">{contenu}</div></li>'


def page(*tuiles: str, total: str | None = None) -> str:
    compteur = f'<p class="plp-products-count">{total}</p>' if total else ""
    return (
        f'<h1>Rayon</h1>{compteur}<ul id="search-result-items">{"".join(tuiles)}</ul>'
    )


class FausseHorloge:
    """Le temps n'avance que par sleep : le test ne dort pas."""

    def __init__(self) -> None:
        self.t = 1000.0

    def monotonic(self) -> float:
        return self.t

    def sleep(self, secondes: float) -> None:
        self.t += secondes


class FausseSession(requests.Session):
    """Enregistre les URL et l'instant de chaque requête, rejoue des pages."""

    def __init__(self, routes: dict[str, Route], horloge: FausseHorloge) -> None:
        super().__init__()
        self.routes = routes
        self.horloge = horloge
        self.urls: list[str] = []
        self.instants: list[float] = []

    def get(self, url: str | bytes, **_kwargs: Any) -> requests.Response:
        url = url.decode() if isinstance(url, bytes) else url
        self.urls.append(url)
        self.instants.append(self.horloge.monotonic())
        return _reponse(url, self.routes.get(url.removeprefix(BASE), page()))


class JournalMuet:
    def info(self, message: str) -> None:
        pass


def client(routes: dict[str, Route]) -> tuple[CoursesuHttp, FausseSession]:
    horloge = FausseHorloge()
    session = FausseSession(routes, horloge)
    return CoursesuHttp("drive-test", session=session, horloge=horloge), session


# --- Extraction -------------------------------------------------------------


def test_prix_avec_virgule() -> None:
    prods = parse_page(page(tuile('<span data-item-price="2,49"></span>'))).produits
    assert prods[0].prix == 2.49


def test_prix_absent_ou_invalide_donne_none() -> None:
    html = page(tuile(""), tuile('<span data-item-price="n/a"></span>'))
    assert [p.prix for p in parse_page(html).produits] == [None, None]


@pytest.mark.parametrize(
    ("bouton", "attendu"),
    [
        ("", False),
        ('<button class="product-button__bag" disabled></button>', False),
        ('<button class="product-button__bag"></button>', True),
    ],
)
def test_disponibilite(bouton: str, attendu: bool) -> None:
    assert parse_page(page(tuile(bouton))).produits[0].disponible is attendu


@pytest.mark.parametrize("espace", [" ", " ", " "])
def test_total_produits_avec_separateur_de_milliers(espace: str) -> None:
    assert parse_page(page(total=f"3{espace}761 produits")).total == 3761


# --- Réseau -----------------------------------------------------------------


def test_pause_entre_deux_requetes() -> None:
    cu, session = client({"/drive-test": "<title>Drive Test - x</title>"})
    cu.choisir_magasin()
    cu.rayons()
    cu.page_rayon("r", 1)
    assert len(session.instants) == 3
    for avant, apres in zip(session.instants, session.instants[1:], strict=False):
        assert apres - avant >= PAUSE_S


def test_rayons_sans_doublon() -> None:
    html = (
        '<a href="/c/epicerie">Épicerie</a>'
        '<a href="https://www.coursesu.com/c/epicerie">Épicerie</a>'
        '<a href="/c/boissons">Boissons</a>'
        '<a href="/c/boissons?page=2">Boissons p2</a>'
    )
    cu, _ = client({"/drive-test": html})
    assert [r.slug for r in cu.rayons()] == ["epicerie", "boissons"]


INTERDITS = re.compile(r"/on/demandware\.store/|/recherche|[?&](q|start|format)=")


def test_aucune_url_interdite_par_robots() -> None:
    produit = tuile('<span data-item-price="1"></span>')
    cu, session = client(
        {
            "/drive-test": '<title>Drive Test - x</title><a href="/c/r">R</a>',
            "/c/r": page(*[produit] * 18, total="40 produits"),
            "/c/r?page=2": page(*[produit] * 18),
            "/c/r?page=3": page(*[produit] * 4),
        }
    )
    cu.choisir_magasin()
    cu.rayons()
    prods = list(ListerProduits(cu, JournalMuet())("r", pages=PAGES_MAX))
    assert len(prods) == 40
    assert len(session.urls) == 5
    for url in session.urls:
        assert url.startswith(BASE + "/")
        assert not INTERDITS.search(url), url


@pytest.mark.parametrize(
    "route", [(403, ""), (200, '<div id="cf-error-details"></div>')]
)
def test_blocage_cloudflare(route: Route) -> None:
    cu, _ = client({"/drive-test": route})
    with pytest.raises(Bloque):
        cu.choisir_magasin()
