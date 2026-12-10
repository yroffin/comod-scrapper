"""Fakes en mémoire des ports du catalogue (tests des cas d'usage)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import (
    Categorie,
    Collecte,
    CollecteId,
    Magasin,
    Produit,
    ReleveDePrix,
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


class MagasinsEnMemoire:
    def __init__(self) -> None:
        self.magasins: dict[str, Magasin] = {}
        self.lectures: list[str] = []  # store_id lus par get, dans l'ordre

    def get(self, store_id: str) -> Magasin | None:
        self.lectures.append(store_id)
        return self.magasins.get(store_id)

    def enregistrer(self, magasin: Magasin) -> None:
        self.magasins[magasin.store_id] = magasin


class ProduitsEnMemoire:
    def __init__(self) -> None:
        self.produits: dict[str, Produit] = {}

    def get(self, product_id: str) -> Produit | None:
        return self.produits.get(product_id)

    def lister_par_categorie(self, slug: str) -> list[Produit]:
        return [p for p in self.produits.values() if p.categorie == slug]

    def enregistrer(self, produit: Produit) -> None:
        self.produits[produit.product_id] = produit

    def compter(self) -> int:
        return len(self.produits)


class PrixEnMemoire:
    def __init__(self) -> None:
        self.releves: list[ReleveDePrix] = []

    def ajouter(self, releve: ReleveDePrix) -> None:
        self.releves.append(releve)

    def _plus_recents(self, releves: list[ReleveDePrix]) -> list[ReleveDePrix]:
        # tri stable : à date égale, le dernier ajouté d'abord (date de création)
        return sorted(reversed(releves), key=lambda r: r.date, reverse=True)

    def dernier(self, product_id: str, store_id: str) -> ReleveDePrix | None:
        historique = self.historique(product_id, store_id)
        return historique[0] if historique else None

    def dernier_tous_magasins(self, product_id: str) -> ReleveDePrix | None:
        releves = self._plus_recents(
            [r for r in self.releves if r.product_id == product_id]
        )
        return releves[0] if releves else None

    def historique(self, product_id: str, store_id: str) -> list[ReleveDePrix]:
        return self._plus_recents(
            [
                r
                for r in self.releves
                if r.product_id == product_id and r.store_id == store_id
            ]
        )

    def references_source(self, store_id: str) -> set[str]:
        return {
            r.source_ref
            for r in self.releves
            if r.store_id == store_id and r.source_ref
        }


class CollectesEnMemoire:
    def __init__(self, magasins: MagasinsEnMemoire) -> None:
        self._magasins = magasins
        self.collectes: dict[CollecteId, Collecte] = {}

    def demarrer(self, store_id: str, debut: datetime) -> CollecteId:
        if store_id not in self._magasins.magasins:
            raise ReferenceInconnue("magasin", store_id)
        id = CollecteId(f"c{len(self.collectes)}")
        self.collectes[id] = Collecte(id, store_id, debut)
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
