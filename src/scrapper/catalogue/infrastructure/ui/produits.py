"""Page `/catalogue/<slug>` (docs/specs/ui.md) : produits d'une catégorie et
de ses sous-catégories, avec leur dernier prix tous magasins confondus."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from nicegui import run, ui

from scrapper.catalogue.application.lister_produits_de_categorie import (
    ListerProduitsDeCategorie,
)
from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import ModeDePrix
from scrapper.catalogue.domain.produits import ProduitAvecPrix
from scrapper.catalogue.infrastructure.ui.catalogue import CHEMIN as CHEMIN_CATALOGUE
from scrapper.catalogue.infrastructure.ui.catalogue import TITRE as TITRE_CATALOGUE

CHEMIN = CHEMIN_CATALOGUE + "/{slug}"
RETOUR = "← Catalogue"
AUCUN_PRODUIT = "Aucun produit dans cette catégorie."
SANS_PRIX = "—"
LIGNES_PAR_PAGE = 50
FUSEAU_AFFICHAGE = ZoneInfo("Europe/Paris")
MARQUEUR_TABLEAU = "produits:tableau"
MARQUEUR_RETOUR = "produits:retour"

Ligne = dict[str, object]  # ligne de ui.table (vue d'infrastructure, ADR 0004)


def titre_onglet(libelle: str) -> str:
    return f"Scrapper — {libelle}"


def categorie_inconnue(slug: str) -> str:
    return f"Catégorie inconnue : {slug}."


def _colonne(name: str, label: str, align: str = "left") -> dict[str, object]:
    return {
        "name": name,
        "label": label,
        "field": name,
        "align": align,
        "sortable": True,
    }


COLONNES: list[dict[str, object]] = [
    {"name": "image", "label": "Image", "field": "image", "align": "left"},
    _colonne("libelle", "Produit"),
    _colonne("marque", "Marque"),
    _colonne("ean", "EAN"),
    _colonne("categorie", "Catégorie"),
    _colonne("prix", "Prix", "right"),
    _colonne("promo", "Promo"),
    _colonne("disponibilite", "Disponibilité"),
    _colonne("magasin", "Magasin"),
    _colonne("date", "Relevé le"),
]

# Le tri porte sur les champs `prix` (nombre) et `date` (ISO) ; l'affichage
# utilise leur version formatée.
CELLULE_IMAGE = r"""
<q-td :props="props">
    <img v-if="props.row.image" :src="props.row.image" :alt="props.row.libelle"
        loading="lazy" width="48" height="48" style="object-fit: contain" />
</q-td>
"""
CELLULE_PRIX = r"""
<q-td :props="props">{{ props.row.prix_affiche }}</q-td>
"""
CELLULE_DATE = r"""
<q-td :props="props">{{ props.row.date_affichee }}</q-td>
"""


def format_prix(prix: Decimal, mode: ModeDePrix | None) -> str:
    """« 2,49 € » à la pièce ou sans mode de prix ; « 12,90 €/kg » au kilo."""
    texte = f"{prix:.2f}".replace(".", ",") + " €"
    return texte + "/kg" if mode is ModeDePrix.AU_KILO else texte


def format_date(date: datetime) -> str:
    """JJ/MM/AAAA HH:MM, en heure de Paris."""
    return f"{date.astimezone(FUSEAU_AFFICHAGE):%d/%m/%Y %H:%M}"


def ligne(p: ProduitAvecPrix) -> Ligne:
    produit, releve = p.produit, p.releve
    valeurs: Ligne = {
        "product_id": produit.product_id,
        "image": produit.url_image or "",
        "libelle": p.libelle,
        "marque": produit.marque or "",
        "ean": produit.ean or "",
        "categorie": p.categorie.nom or p.categorie.slug,
        "prix": None,
        "prix_affiche": SANS_PRIX,
        "promo": "",
        "disponibilite": "",
        "magasin": "",
        "date": "",
        "date_affichee": "",
    }
    if releve is not None:
        valeurs |= {
            "prix": float(releve.prix),
            "prix_affiche": format_prix(releve.prix, produit.mode_de_prix),
            "promo": releve.promo or "",
            "disponibilite": "disponible" if releve.disponible else "indisponible",
            "magasin": (p.magasin.nom if p.magasin else None) or releve.store_id,
            "date": releve.date.isoformat(),
            "date_affichee": format_date(releve.date),
        }
    return valeurs


def compteur(nb: int) -> str:
    return f"{nb} produit" if nb == 1 else f"{nb} produits"


def enregistrer(
    lister_produits: ListerProduitsDeCategorie, entete: Callable[[str], None]
) -> None:
    """Déclare la page auprès de NiceGUI ; `entete` est injecté par main.py
    (contrat « Fonctionnalités indépendantes »)."""

    @ui.page(CHEMIN, title=TITRE_CATALOGUE)
    async def produits(slug: str) -> None:
        entete(CHEMIN_CATALOGUE)
        ui.link(RETOUR, CHEMIN_CATALOGUE).mark(MARQUEUR_RETOUR)
        chargement = ui.label("Chargement…")
        try:
            resultat = await run.io_bound(lister_produits, slug)
        except ReferenceInconnue:
            chargement.delete()
            ui.label(categorie_inconnue(slug))
            return
        chargement.delete()
        ui.page_title(titre_onglet(resultat.libelle))
        ui.label(resultat.libelle).classes("text-2xl font-bold")
        if not resultat.produits:
            ui.label(AUCUN_PRODUIT)
            return
        ui.label(compteur(len(resultat.produits)))
        tableau = ui.table(
            columns=COLONNES,
            rows=[ligne(p) for p in resultat.produits],
            row_key="product_id",
            pagination=LIGNES_PAR_PAGE,
        ).mark(MARQUEUR_TABLEAU)
        tableau.add_slot("body-cell-image", CELLULE_IMAGE)
        tableau.add_slot("body-cell-prix", CELLULE_PRIX)
        tableau.add_slot("body-cell-date", CELLULE_DATE)
