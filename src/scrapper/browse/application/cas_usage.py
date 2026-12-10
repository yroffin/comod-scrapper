"""Cas d'usage du parcours de catalogue."""

from __future__ import annotations

from collections.abc import Iterator

from scrapper.browse.domain.modeles import Magasin, Produit, Rayon
from scrapper.browse.domain.ports import CatalogueMagasin, Journal
from scrapper.browse.domain.regles import nombre_pages, pages_a_lire


class ChoisirMagasin:
    def __init__(self, catalogue: CatalogueMagasin) -> None:
        self._catalogue = catalogue

    def __call__(self) -> Magasin:
        return self._catalogue.choisir_magasin()


class ListerRayons:
    def __init__(self, catalogue: CatalogueMagasin) -> None:
        self._catalogue = catalogue

    def __call__(self) -> list[Rayon]:
        return self._catalogue.rayons()


class ListerProduits:
    """Lit les pages d'un rayon jusqu'à la dernière page réelle, une page
    vide ou le nombre de pages demandé (plafonné)."""

    def __init__(self, catalogue: CatalogueMagasin, journal: Journal) -> None:
        self._catalogue = catalogue
        self._journal = journal

    def __call__(self, rayon: str, pages: int = 1) -> Iterator[Produit]:
        total_pages: int | None = None
        for p in range(1, pages_a_lire(pages) + 1):
            page = self._catalogue.page_rayon(rayon, p)
            if page.total and total_pages is None:
                total_pages = nombre_pages(page.total)
                self._journal.info(
                    f"{rayon} : {page.total} produits ({total_pages} pages)"
                )
            if not page.produits:
                break
            yield from page.produits
            if total_pages and p >= total_pages:
                break
