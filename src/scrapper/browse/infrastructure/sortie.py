"""Présentation des résultats : texte, JSON, CSV et messages de suivi."""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict, fields
from typing import TextIO

from scrapper.browse.domain.modeles import Magasin, Produit, Rayon


class JournalStderr:
    """Messages de suivi sur stderr, préfixés par « # »."""

    def __init__(self, flux: TextIO | None = None) -> None:
        self._flux = flux

    def info(self, message: str) -> None:
        print(f"# {message}", file=self._flux or sys.stderr)


def magasin_texte(m: Magasin) -> str:
    return f"{m.nom} (storeID {m.store_id or '?'})"


def rayon_texte(r: Rayon) -> str:
    return f"{r.slug}\t{r.libelle}"


def ligne_texte(p: Produit) -> str:
    prix = f"{p.prix:.2f} €" if p.prix is not None else "?"
    dispo = "dispo" if p.disponible else "indispo"
    extra = f"  [{p.promo}]" if p.promo else ""
    return f"{p.id}\t{prix:>9}\t{dispo}\t{p.nom}  ({p.prix_unite or ''}){extra}"


def produits_json(produits: list[Produit]) -> str:
    return json.dumps([asdict(p) for p in produits], ensure_ascii=False, indent=2)


def ecrire_csv(chemin: str, produits: list[Produit]) -> None:
    """En-tête = champs de Produit ; sans produit, seulement l'en-tête `id`."""
    entete = [f.name for f in fields(Produit)] if produits else ["id"]
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=entete)
        w.writeheader()
        w.writerows(asdict(p) for p in produits)
