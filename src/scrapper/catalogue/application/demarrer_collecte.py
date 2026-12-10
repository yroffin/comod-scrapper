"""Cas d'usage DemarrerCollecte (docs/specs/catalogue.md)."""

from __future__ import annotations

from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import CollecteId
from scrapper.catalogue.domain.ports import (
    CollecteRepository,
    Horloge,
    MagasinRepository,
)


class DemarrerCollecte:
    """Démarre la collecte d'un magasin ; une seule collecte à la fois.

    1. Le magasin doit exister (sinon rien n'est modifié).
    2. Toute collecte non terminée est orpheline (arrêt brutal) : elle est
       abandonnée, avec pour fin le début de la nouvelle collecte.
    3. La nouvelle collecte est démarrée.
    """

    def __init__(
        self,
        collectes: CollecteRepository,
        magasins: MagasinRepository,
        horloge: Horloge,
    ) -> None:
        self._collectes = collectes
        self._magasins = magasins
        self._horloge = horloge

    def __call__(self, store_id: str) -> CollecteId:
        if self._magasins.get(store_id) is None:
            raise ReferenceInconnue("magasin", store_id)
        debut = self._horloge.maintenant()
        for orpheline in self._collectes.non_terminees():
            self._collectes.abandonner(orpheline.id, debut)
        return self._collectes.demarrer(store_id, debut)
