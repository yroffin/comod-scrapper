"""Adaptateur HTTP du catalogue coursesu.com (implémente CatalogueMagasin).

Seules des URL autorisées par robots.txt sont appelées : /<slug-magasin>,
/c/<rayon> et ?page=N. Aucune protection anti-bot n'est contournée.
"""

from __future__ import annotations

import time
from typing import Protocol

import requests

from scrapper.browse.domain.modeles import Bloque, Magasin, PageRayon, Rayon
from scrapper.browse.infrastructure.html_coursesu import (
    BASE,
    parse_magasin,
    parse_page,
    parse_rayons,
)

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
PAUSE_S = 0.5  # pause minimale entre deux requêtes (spec : ≥ 500 ms)
TIMEOUT_S = 30  # délai par requête
HTTP_INTERDIT = 403


class Horloge(Protocol):
    def monotonic(self) -> float: ...

    def sleep(self, secondes: float) -> None: ...


class HorlogeSysteme:
    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, secondes: float) -> None:
        time.sleep(secondes)


class CoursesuHttp:
    def __init__(
        self,
        magasin_slug: str,
        session: requests.Session | None = None,
        horloge: Horloge | None = None,
        pause: float = PAUSE_S,
    ) -> None:
        self.magasin_slug = magasin_slug
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": UA,
                "Accept-Language": "fr-FR,fr;q=0.9",
                "Accept": "text/html,application/xhtml+xml",
            }
        )
        self.horloge = horloge or HorlogeSysteme()
        self.pause = pause
        self._dernier = float("-inf")

    def _get(self, path: str) -> str:
        attente = self.pause - (self.horloge.monotonic() - self._dernier)
        if attente > 0:
            self.horloge.sleep(attente)
        try:
            r = self.session.get(BASE + path, timeout=TIMEOUT_S)
        finally:
            self._dernier = self.horloge.monotonic()
        if r.status_code == HTTP_INTERDIT or "cf-error-details" in r.text[:20000]:
            raise Bloque(
                f"Accès refusé par Cloudflare sur {path} (HTTP {r.status_code})."
            )
        r.raise_for_status()
        return r.text

    def choisir_magasin(self) -> Magasin:
        """Ouvre la page du drive : le serveur fixe le magasin dans la session."""
        return parse_magasin(self._get("/" + self.magasin_slug), self.magasin_slug)

    def rayons(self) -> list[Rayon]:
        return parse_rayons(self._get("/" + self.magasin_slug))

    def page_rayon(self, rayon: str, page: int) -> PageRayon:
        path = f"/c/{rayon}" + (f"?page={page}" if page > 1 else "")
        return parse_page(self._get(path), avec_libelle=page == 1)
