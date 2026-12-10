"""Commande `coursesu-produits` : liste les produits d'un rayon d'un drive Coursesu.

Spec : docs/specs/scrapper.md. Usage personnel et faible volume uniquement.
"""

from __future__ import annotations

import argparse
import sys

from scrapper.browse.application.cas_usage import (
    ChoisirMagasin,
    ListerProduits,
    ListerRayons,
)
from scrapper.browse.domain.modeles import Bloque, Produit
from scrapper.browse.domain.ports import Journal
from scrapper.browse.domain.regles import (
    PAGES_MAX,
    PAR_PAGE,
    aucun_prix,
    filtrer_par_id,
)
from scrapper.browse.infrastructure.client_coursesu import CoursesuHttp
from scrapper.browse.infrastructure.sortie import (
    JournalStderr,
    ecrire_csv,
    ligne_texte,
    magasin_texte,
    produits_json,
    rayon_texte,
)

DESCRIPTION = (
    "Liste les produits d'un drive Coursesu (Super U) avec nom, prix et disponibilité."
)
MAGASIN_SLUG = "drive-superu-saintaubindaubigne"


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=DESCRIPTION)
    ap.add_argument("rayon", nargs="?", help="slug du rayon, ex. epicerie-sucree")
    ap.add_argument("--rayons", action="store_true", help="lister les rayons")
    ap.add_argument(
        "--pages",
        type=int,
        default=1,
        help=f"pages de {PAR_PAGE} produits (max {PAGES_MAX})",
    )
    ap.add_argument("--magasin", default=MAGASIN_SLUG, help="slug de la page drive")
    ap.add_argument("--csv", help="écrire en CSV dans ce fichier")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    ap.add_argument("--produit", help="ne garder que ce produit (id), ex. 5043016")
    return ap.parse_args(argv)


def _sortir(a: argparse.Namespace, prods: list[Produit], journal: Journal) -> None:
    if a.produit:
        prods = filtrer_par_id(prods, a.produit)
    if aucun_prix(prods):
        journal.info("Attention : aucun prix, le magasin n'a pas été pris en compte.")
    if a.csv:
        ecrire_csv(a.csv, prods)
        journal.info(f"{len(prods)} produits écrits dans {a.csv}")
    elif a.json:
        print(produits_json(prods))
    else:
        for p in prods:
            print(ligne_texte(p))


def main(argv: list[str] | None = None) -> None:
    a = _arguments(argv)
    journal = JournalStderr()
    catalogue = CoursesuHttp(a.magasin)
    try:
        journal.info("Magasin : " + magasin_texte(ChoisirMagasin(catalogue)()))
        if a.rayons or not a.rayon:
            for r in ListerRayons(catalogue)():
                print(rayon_texte(r))
            return
        prods = list(ListerProduits(catalogue, journal)(a.rayon, a.pages))
    except Bloque as e:
        sys.exit(
            f"Bloqué : {e} Le site refuse ce client ;"
            " ce script ne contourne pas la protection."
        )
    _sortir(a, prods, journal)
