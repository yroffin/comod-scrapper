"""Source de prix externe (Open Prices) : types, port et règles de conversion.

Les règles transforment un prix de la source en entités du catalogue
(Magasin, Categorie, Produit, ReleveDePrix) ou en motif d'exclusion
(docs/specs/catalogue.md, « Import Open Prices »).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Protocol

from scrapper.catalogue.domain.erreurs import ValeurInvalide
from scrapper.catalogue.domain.modeles import (
    CENTIME,
    Categorie,
    CollecteId,
    Magasin,
    ModeDePrix,
    Produit,
    ReleveDePrix,
)
from scrapper.shared.erreurs import DomainError

DEVISE = "EUR"
NON_CLASSE = Categorie("non-classe", "Non classé")


class SourceIndisponible(DomainError):
    """La source ne répond pas, ou répond en erreur, après les nouvelles tentatives."""


@dataclass(frozen=True)
class LieuSource:
    id: str
    nom: str | None = None
    ville: str | None = None
    marque: str | None = None
    nb_prix: int = 0


@dataclass(frozen=True)
class ProduitSource:
    nom: str | None = None
    marque: str | None = None
    url_image: str | None = None
    categories: tuple[str, ...] = ()  # tags du plus général au plus précis


@dataclass(frozen=True)
class PrixSource:
    id: str
    type: str  # PRODUCT ou CATEGORY
    code: str | None  # EAN
    prix: Decimal | None
    devise: str | None
    jour: date
    nom: str | None = None  # nom saisi avec le prix
    en_remise: bool = False
    prix_sans_remise: Decimal | None = None
    type_remise: str | None = None
    doublon_de: str | None = None
    produit: ProduitSource | None = None


class SourceDePrix(Protocol):
    def lieu(self, id: str) -> LieuSource | None:
        """None si le lieu n'existe pas dans la source."""

    def lieux(self, marque: str, ville: str | None = None) -> list[LieuSource]: ...

    def pages_de_prix(
        self, lieu_id: str, depuis: date | None = None
    ) -> Iterator[list[PrixSource]]:
        """Les prix du lieu, page par page, du plus ancien au plus récent."""


class Motif(Enum):
    SANS_CODE_BARRES = "sans code-barres"
    DEVISE = "autre devise"
    PRIX_INVALIDE = "prix absent ou nul"
    DOUBLON_SOURCE = "doublon dans la source"
    DEJA_PRESENT = "déjà présent"


@dataclass
class BilanImport:
    store_id: str
    nom: str | None = None
    pages: int = 0
    importes: int = 0
    ignores: dict[Motif, int] = field(default_factory=dict)
    produits_crees: int = 0
    categories_creees: int = 0
    erreur: str | None = None

    def ignorer(self, motif: Motif) -> None:
        self.ignores[motif] = self.ignores.get(motif, 0) + 1


def magasin_depuis_lieu(lieu: LieuSource) -> Magasin:
    return Magasin(store_id=lieu.id, nom=lieu.nom, ville=lieu.ville)


def prix_en_centimes(prix: Decimal | None) -> Decimal | None:
    """Prix arrondi au centime ; None s'il est absent ou nul après arrondi."""
    if prix is None:
        return None
    arrondi = prix.quantize(CENTIME, rounding=ROUND_HALF_UP)
    return arrondi if arrondi > 0 else None


def motif_exclusion(prix: PrixSource) -> Motif | None:
    """Pourquoi un prix de la source n'est pas importé ; None s'il l'est."""
    controles = (
        (prix.type != "PRODUCT" or not prix.code, Motif.SANS_CODE_BARRES),
        (prix.devise != DEVISE, Motif.DEVISE),
        (prix_en_centimes(prix.prix) is None, Motif.PRIX_INVALIDE),
        (prix.doublon_de is not None, Motif.DOUBLON_SOURCE),
    )
    return next((motif for exclu, motif in controles if exclu), None)


def nom_de_tag(tag: str) -> str:
    """`en:meat-analogues` → `meat analogues`."""
    return tag.split(":", 1)[-1].replace("-", " ")


def categories_du_produit(produit: ProduitSource | None) -> list[Categorie]:
    """La chaîne de catégories, du plus général au plus précis ; chaque tag a
    pour parent le précédent. Sans tag : `non-classe`."""
    tags = list(dict.fromkeys(produit.categories)) if produit else []
    if not tags:
        return [NON_CLASSE]
    return [
        Categorie(tag, nom_de_tag(tag), tags[i - 1] if i else None)
        for i, tag in enumerate(tags)
    ]


def date_du_releve(jour: date) -> datetime:
    return datetime(jour.year, jour.month, jour.day, tzinfo=timezone.utc)


def promo(prix: PrixSource) -> str | None:
    if not prix.en_remise:
        return None
    texte = "remise"
    if prix.type_remise:
        texte += f" ({prix.type_remise})"
    barre = prix_en_centimes(prix.prix_sans_remise)
    if barre is not None:
        texte += f", prix barré {barre} €"
    return texte


def produit_depuis_prix(
    prix: PrixSource, categorie: str, existant: Produit | None
) -> Produit:
    """Le produit vu dans ce prix ; garde la première vue et la dernière vue
    la plus récente du produit existant."""
    vu = date_du_releve(prix.jour)
    source = prix.produit or ProduitSource()
    code = prix.code or ""
    premiere = vu
    derniere = vu
    if existant is not None:
        premiere = min(existant.premiere_vue or vu, vu)
        derniere = max(existant.derniere_vue or vu, vu)
    return Produit(
        product_id=code,
        categorie=categorie,
        ean=code,
        nom=source.nom or prix.nom,
        marque=source.marque,
        url_image=source.url_image,
        mode_de_prix=ModeDePrix.A_LA_PIECE,
        premiere_vue=premiere,
        derniere_vue=derniere,
    )


def releve_depuis_prix(
    prix: PrixSource, store_id: str, collecte: CollecteId | None
) -> ReleveDePrix:
    montant = prix_en_centimes(prix.prix)
    if montant is None or not prix.code:
        raise ValeurInvalide(f"prix non importable : {prix.id}")
    return ReleveDePrix(
        product_id=prix.code,
        store_id=store_id,
        prix=montant,
        date=date_du_releve(prix.jour),
        promo=promo(prix),
        disponible=True,
        collecte=collecte,
        source_ref=prix.id,
    )
