"""Ports du catalogue : opérations de stockage et horloge.

Les dépôts désignent les entités par leur identité métier (store_id, slug,
product_id) ; une collecte par son CollecteId opaque. Aucune suppression.
Les écritures lèvent ReferenceInconnue si une référence n'existe pas, et
n'écrivent alors rien.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from scrapper.catalogue.domain.modeles import (
    Categorie,
    Collecte,
    CollecteId,
    Magasin,
    Produit,
    ReleveDePrix,
    StatutCollecte,
)


class MagasinRepository(Protocol):
    def get(self, store_id: str) -> Magasin | None: ...

    def enregistrer(self, magasin: Magasin) -> None:
        """Crée ou met à jour selon store_id."""


class CategorieRepository(Protocol):
    def get(self, slug: str) -> Categorie | None: ...

    def lister(self) -> list[Categorie]: ...

    def enregistrer(self, categorie: Categorie) -> None:
        """Crée ou met à jour selon slug ; le parent doit exister."""


class ProduitRepository(Protocol):
    def get(self, product_id: str) -> Produit | None: ...

    def lister_par_categorie(self, slug: str) -> list[Produit]: ...

    def enregistrer(self, produit: Produit) -> None:
        """Crée ou met à jour selon product_id ; conserve la première vue."""

    def compter(self) -> int: ...


class PrixRepository(Protocol):
    def ajouter(self, releve: ReleveDePrix) -> None:
        """Ajoute toujours un nouveau relevé, ne modifie jamais l'existant."""

    def dernier(self, product_id: str, store_id: str) -> ReleveDePrix | None: ...

    def dernier_tous_magasins(self, product_id: str) -> ReleveDePrix | None:
        """Le relevé le plus récent du produit, quel que soit le magasin."""

    def historique(self, product_id: str, store_id: str) -> list[ReleveDePrix]:
        """Du plus récent au plus ancien, doublons compris."""

    def references_source(self, store_id: str) -> set[str]:
        """Les source_ref non vides des relevés du magasin."""


class CollecteRepository(Protocol):
    def demarrer(self, store_id: str, debut: datetime) -> CollecteId:
        """Le magasin doit exister."""

    def terminer(
        self,
        id: CollecteId,
        fin: datetime,
        pages: int,
        nb_produits: int,
        statut: StatutCollecte,
    ) -> None:
        """Statut parmi OK, BLOQUE, ERREUR ; EN_COURS lève TransitionInvalide."""

    def abandonner(self, id: CollecteId, fin: datetime) -> None:
        """Statut ERREUR, compteurs laissés vides."""

    def non_terminees(self) -> list[Collecte]: ...

    def derniere_terminee(self) -> Collecte | None: ...

    def en_cours(self) -> Collecte | None:
        """La plus récente des collectes non terminées."""

    def recentes(self, limite: int) -> list[Collecte]:
        """De la plus récente à la plus ancienne (date de début)."""


class Horloge(Protocol):
    def maintenant(self) -> datetime:
        """Date courante, UTC avec fuseau."""
