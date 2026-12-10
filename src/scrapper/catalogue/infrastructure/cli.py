"""Commande `scrapper-import` : alimente le catalogue depuis Open Prices.

    scrapper-import --magasin ID [--magasin ID ...] [--depuis AAAA-MM-JJ]
    scrapper-import --lister-magasins [--marque "Super U"] [--ville TEXTE]

Données sur stdout, suivi sur stderr préfixé par `# `. Code de sortie 1 si
la connexion PocketBase échoue ou si au moins un magasin est en erreur.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date
from typing import TextIO

from scrapper.catalogue.application.importer_prix import (
    DepotsCatalogue,
    ImporterPrix,
    ListerLieux,
)
from scrapper.catalogue.domain.source import (
    BilanImport,
    SourceDePrix,
    SourceIndisponible,
)
from scrapper.catalogue.infrastructure.horloge import HorlogeSysteme
from scrapper.catalogue.infrastructure.openprices.client import OpenPricesHttp
from scrapper.catalogue.infrastructure.pocketbase.erreurs import ErreurInfrastructure
from scrapper.catalogue.infrastructure.pocketbase.fabrique import (
    DepotsPocketBase,
    connecter_depuis_environnement,
)

MARQUE_PAR_DEFAUT = "Super U"
CODE_ECHEC = 1


def analyser(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="scrapper-import",
        description="Importe dans PocketBase les prix Open Prices de magasins.",
    )
    p.add_argument(
        "--magasin",
        action="append",
        default=[],
        metavar="ID",
        help="location_id Open Prices (répétable)",
    )
    p.add_argument(
        "--depuis",
        type=date.fromisoformat,
        metavar="AAAA-MM-JJ",
        help="seulement les prix datés de ce jour ou après",
    )
    p.add_argument(
        "--lister-magasins",
        action="store_true",
        help="affiche les magasins de la marque, sans rien écrire",
    )
    p.add_argument("--marque", default=MARQUE_PAR_DEFAUT)
    p.add_argument("--ville", help="filtre sur la ville (contient)")
    args = p.parse_args(argv)
    if not args.lister_magasins and not args.magasin:
        p.error("--magasin est obligatoire (ou --lister-magasins)")
    return args


def afficher_bilan(bilan: BilanImport, err: TextIO) -> None:
    nom = f" {bilan.nom}" if bilan.nom else ""
    if bilan.erreur and not bilan.pages:
        print(f"# Magasin {bilan.store_id}{nom} : ERREUR {bilan.erreur}", file=err)
        return
    ignores = ", ".join(f"{m.value} {n}" for m, n in bilan.ignores.items())
    print(
        f"# Magasin {bilan.store_id}{nom} : {bilan.importes} prix importés, "
        f"{bilan.produits_crees} produits et {bilan.categories_creees} "
        f"catégories créés, {bilan.pages} pages lues",
        file=err,
    )
    if ignores:
        print(f"#   ignorés : {ignores}", file=err)
    if bilan.erreur:
        print(f"#   ERREUR : {bilan.erreur}", file=err)


def lister(source: SourceDePrix, marque: str, ville: str | None, out: TextIO) -> None:
    for lieu in ListerLieux(source)(marque, ville):
        print(
            f"{lieu.id}\t{lieu.nom or ''}\t{lieu.ville or ''}\t{lieu.nb_prix}",
            file=out,
        )


def importer(
    depots: DepotsPocketBase,
    source: SourceDePrix,
    magasins: Sequence[str],
    depuis: date | None,
    err: TextIO,
) -> bool:
    """Vrai si tous les magasins sont importés sans erreur."""
    catalogue = DepotsCatalogue(
        depots.magasins,
        depots.categories,
        depots.produits,
        depots.prix,
        depots.collectes,
    )
    cas = ImporterPrix(source, catalogue, HorlogeSysteme())
    ok = True
    for id in magasins:
        print(f"# Import du magasin {id}…", file=err)
        bilan = cas(id, depuis)
        afficher_bilan(bilan, err)
        ok = ok and bilan.erreur is None
    return ok


def main(argv: Sequence[str] | None = None) -> int:
    args = analyser(argv)
    source = OpenPricesHttp()
    try:
        if args.lister_magasins:
            lister(source, args.marque, args.ville, sys.stdout)
            return 0
        depots = connecter_depuis_environnement()
        ok = importer(depots, source, args.magasin, args.depuis, sys.stderr)
    except (SourceIndisponible, ErreurInfrastructure) as e:
        print(f"# Erreur : {e}", file=sys.stderr)
        return CODE_ECHEC
    return 0 if ok else CODE_ECHEC


if __name__ == "__main__":
    sys.exit(main())
