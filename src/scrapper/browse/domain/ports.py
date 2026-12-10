"""Ports du parcours de catalogue."""

from __future__ import annotations

from typing import Protocol

from scrapper.browse.domain.modeles import Magasin, PageRayon, Rayon


class CatalogueMagasin(Protocol):
    """Catalogue d'un drive. `choisir_magasin` doit être appelé en premier :
    sans magasin choisi, les pages rayon n'ont pas de prix.

    Toutes les méthodes lèvent `Bloque` si le site refuse le client.
    """

    def choisir_magasin(self) -> Magasin: ...

    def rayons(self) -> list[Rayon]: ...

    def page_rayon(self, rayon: str, page: int) -> PageRayon: ...


class Journal(Protocol):
    """Messages de suivi destinés à l'utilisateur (pas les données)."""

    def info(self, message: str) -> None: ...
