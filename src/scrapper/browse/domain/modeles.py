"""Entités du catalogue d'un drive : magasin, rayon, produit."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Magasin:
    slug: str
    store_id: str | None
    nom: str


@dataclass(frozen=True)
class Rayon:
    slug: str
    libelle: str


@dataclass(frozen=True)
class Produit:
    id: str
    ean: str | None
    nom: str
    prix: float | None
    prix_unite: str | None
    promo: str | None
    disponible: bool
    url: str


@dataclass(frozen=True)
class PageRayon:
    """Une page d'un rayon. `total` : nombre de produits annoncé par le site."""

    produits: list[Produit]
    total: int | None
    libelle_rayon: str | None = None


class Bloque(RuntimeError):  # noqa: N818 - nom fixé par la spec
    """Le site refuse le client (protection anti-bot). Rien n'est contourné."""
