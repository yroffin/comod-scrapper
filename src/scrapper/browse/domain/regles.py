"""Règles du parcours d'un rayon (docs/specs/scrapper.md)."""

from __future__ import annotations

from collections.abc import Iterable

from scrapper.browse.domain.modeles import Produit

PAR_PAGE = 18  # produits par page rayon
PAGES_MAX = 20  # garde-fou de politesse par rayon


def pages_a_lire(demandees: int) -> int:
    """Nombre de pages à lire au plus : la demande, plafonnée à PAGES_MAX."""
    return min(demandees, PAGES_MAX)


def nombre_pages(total: int) -> int:
    """Nombre de pages réel d'un rayon de `total` produits (arrondi supérieur)."""
    return -(-total // PAR_PAGE)


def filtrer_par_id(produits: Iterable[Produit], id_produit: str) -> list[Produit]:
    return [p for p in produits if p.id == id_produit]


def aucun_prix(produits: list[Produit]) -> bool:
    """Vrai s'il y a au moins un produit et qu'aucun n'a de prix."""
    return bool(produits) and all(p.prix is None for p in produits)
