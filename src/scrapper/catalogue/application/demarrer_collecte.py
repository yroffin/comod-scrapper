"""Cas d'usage DemarrerCollecte (docs/specs/catalogue.md)."""

from __future__ import annotations

from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import CollecteId
from scrapper.catalogue.domain.ports import (
    CategorieRepository,
    CollecteRepository,
    Horloge,
)


class DemarrerCollecte:
    """Démarre la collecte d'une catégorie ; une seule collecte à la fois.

    1. La catégorie doit exister (sinon rien n'est modifié).
    2. Toute collecte non terminée est orpheline (arrêt brutal) : elle est
       abandonnée, avec pour fin le début de la nouvelle collecte.
    3. La nouvelle collecte est démarrée.
    """

    def __init__(
        self,
        collectes: CollecteRepository,
        categories: CategorieRepository,
        horloge: Horloge,
    ) -> None:
        self._collectes = collectes
        self._categories = categories
        self._horloge = horloge

    def __call__(self, slug_categorie: str) -> CollecteId:
        if self._categories.get(slug_categorie) is None:
            raise ReferenceInconnue("catégorie", slug_categorie)
        debut = self._horloge.maintenant()
        for orpheline in self._collectes.non_terminees():
            self._collectes.abandonner(orpheline.id, debut)
        return self._collectes.demarrer(slug_categorie, debut)
