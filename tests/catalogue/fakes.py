"""Fakes en mémoire des ports du catalogue (tests des cas d'usage)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import (
    Categorie,
    Collecte,
    CollecteId,
    StatutCollecte,
    verifier_statut_de_fin,
)

T0 = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)


class HorlogeFixe:
    def __init__(self, instant: datetime = T0) -> None:
        self.instant = instant

    def maintenant(self) -> datetime:
        return self.instant


class CategoriesEnMemoire:
    def __init__(self, *slugs: str) -> None:
        self.categories = {s: Categorie(s) for s in slugs}

    def get(self, slug: str) -> Categorie | None:
        return self.categories.get(slug)

    def lister(self) -> list[Categorie]:
        return list(self.categories.values())

    def enregistrer(self, categorie: Categorie) -> None:
        if categorie.parent and categorie.parent not in self.categories:
            raise ReferenceInconnue("catégorie parente", categorie.parent)
        self.categories[categorie.slug] = categorie


class CollectesEnMemoire:
    def __init__(self, categories: CategoriesEnMemoire) -> None:
        self._categories = categories
        self.collectes: dict[CollecteId, Collecte] = {}

    def demarrer(self, slug_categorie: str, debut: datetime) -> CollecteId:
        if self._categories.get(slug_categorie) is None:
            raise ReferenceInconnue("catégorie", slug_categorie)
        id = CollecteId(f"c{len(self.collectes)}")
        self.collectes[id] = Collecte(id, slug_categorie, debut)
        return id

    def terminer(
        self,
        id: CollecteId,
        fin: datetime,
        pages: int,
        nb_produits: int,
        statut: StatutCollecte,
    ) -> None:
        verifier_statut_de_fin(statut)
        c = self.collectes[id]
        self.collectes[id] = replace(
            c, fin=fin, pages=pages, nb_produits=nb_produits, statut=statut
        )

    def abandonner(self, id: CollecteId, fin: datetime) -> None:
        c = self.collectes[id]
        self.collectes[id] = replace(c, fin=fin, statut=StatutCollecte.ERREUR)

    def non_terminees(self) -> list[Collecte]:
        return [c for c in self.collectes.values() if c.fin is None]

    def derniere_terminee(self) -> Collecte | None:
        finies = [c for c in self.collectes.values() if c.fin is not None]
        return max(finies, key=lambda c: c.fin or c.debut) if finies else None

    def en_cours(self) -> Collecte | None:
        ouvertes = self.non_terminees()
        return max(ouvertes, key=lambda c: c.debut) if ouvertes else None

    def recentes(self, limite: int) -> list[Collecte]:
        return sorted(self.collectes.values(), key=lambda c: c.debut, reverse=True)[
            :limite
        ]
