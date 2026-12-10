"""Entités et valeurs du catalogue (docs/specs/catalogue.md).

Entités immuables ; prix en Decimal à 2 décimales ; dates en UTC avec fuseau.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum
from typing import NewType

from scrapper.catalogue.domain.erreurs import TransitionInvalide, ValeurInvalide

CollecteId = NewType("CollecteId", str)
"""Identifiant opaque d'une collecte, fourni par l'adaptateur de stockage."""

CENTIME = Decimal("0.01")


class ModeDePrix(Enum):
    """Comment lire le prix d'un relevé : prix de l'unité ou prix du kilo."""

    A_LA_PIECE = "A_LA_PIECE"
    AU_KILO = "AU_KILO"


class StatutCollecte(Enum):
    EN_COURS = "EN_COURS"
    OK = "OK"
    BLOQUE = "BLOQUE"
    ERREUR = "ERREUR"


def _obligatoire(valeur: str, champ: str) -> None:
    if not valeur:
        raise ValeurInvalide(f"{champ} est obligatoire")


def _utc(valeur: datetime | None, champ: str) -> None:
    if valeur is not None and valeur.utcoffset() != timedelta(0):
        raise ValeurInvalide(f"{champ} doit être une date UTC avec fuseau : {valeur!r}")


@dataclass(frozen=True)
class Magasin:
    store_id: str
    nom: str | None = None
    slug: str | None = None
    ville: str | None = None

    def __post_init__(self) -> None:
        _obligatoire(self.store_id, "store_id")


@dataclass(frozen=True)
class Categorie:
    slug: str
    nom: str | None = None
    parent: str | None = None  # slug de la catégorie parente

    def __post_init__(self) -> None:
        _obligatoire(self.slug, "slug")


@dataclass(frozen=True)
class Produit:
    product_id: str
    categorie: str  # slug de la catégorie
    ean: str | None = None
    nom: str | None = None
    marque: str | None = None
    url_image: str | None = None
    mode_de_prix: ModeDePrix | None = None
    premiere_vue: datetime | None = None
    derniere_vue: datetime | None = None

    def __post_init__(self) -> None:
        _obligatoire(self.product_id, "product_id")
        _obligatoire(self.categorie, "catégorie")
        _utc(self.premiere_vue, "première vue")
        _utc(self.derniere_vue, "dernière vue")


@dataclass(frozen=True)
class ReleveDePrix:
    """Prix relevé ; il s'interprète selon le mode de prix du produit."""

    product_id: str
    store_id: str
    prix: Decimal
    date: datetime
    promo: str | None = None
    disponible: bool = False
    collecte: CollecteId | None = None
    source_ref: str | None = None  # identifiant du prix dans la source

    def __post_init__(self) -> None:
        _obligatoire(self.product_id, "product_id")
        _obligatoire(self.store_id, "store_id")
        if self.prix <= 0:
            raise ValeurInvalide(f"le prix doit être positif : {self.prix}")
        if self.prix != self.prix.quantize(CENTIME):
            raise ValeurInvalide(f"le prix a plus de 2 décimales : {self.prix}")
        _utc(self.date, "date du relevé")


@dataclass(frozen=True)
class Collecte:
    id: CollecteId
    magasin: str  # store_id du magasin importé
    debut: datetime
    fin: datetime | None = None
    pages: int | None = None
    nb_produits: int | None = None
    statut: StatutCollecte = StatutCollecte.EN_COURS

    def __post_init__(self) -> None:
        _obligatoire(self.magasin, "magasin")
        _utc(self.debut, "début")
        _utc(self.fin, "fin")


def verifier_statut_de_fin(statut: StatutCollecte) -> None:
    """Une collecte se termine en OK, BLOQUE ou ERREUR, jamais en EN_COURS."""
    if statut is StatutCollecte.EN_COURS:
        raise TransitionInvalide("une collecte ne peut pas se terminer EN_COURS")
