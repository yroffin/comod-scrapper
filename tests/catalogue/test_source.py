"""Règles de conversion d'un prix de la source vers le catalogue."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from scrapper.catalogue.domain.modeles import Categorie, ModeDePrix, Produit
from scrapper.catalogue.domain.source import (
    NON_CLASSE,
    Motif,
    PrixSource,
    ProduitSource,
    categories_du_produit,
    motif_exclusion,
    nom_de_tag,
    produit_depuis_prix,
    promo,
    releve_depuis_prix,
)

JOUR = date(2026, 9, 26)
MINUIT = datetime(2026, 9, 26, tzinfo=timezone.utc)


def prix(**champs: object) -> PrixSource:
    base = PrixSource(
        id="336261",
        type="PRODUCT",
        code="3302740087103",
        prix=Decimal("2.39"),
        devise="EUR",
        jour=JOUR,
        nom="TR HARICOTS BLANCS",
        produit=ProduitSource(nom="Haricots blancs", marque="U", categories=("a", "b")),
    )
    return replace(base, **champs)  # type: ignore[arg-type]


def test_prix_importable() -> None:
    assert motif_exclusion(prix()) is None


@pytest.mark.parametrize(
    ("champs", "motif"),
    [
        ({"type": "CATEGORY", "code": None}, Motif.SANS_CODE_BARRES),
        ({"code": None}, Motif.SANS_CODE_BARRES),
        ({"devise": "CHF"}, Motif.DEVISE),
        ({"prix": None}, Motif.PRIX_INVALIDE),
        ({"prix": Decimal("0")}, Motif.PRIX_INVALIDE),
        ({"prix": Decimal("0.004")}, Motif.PRIX_INVALIDE),
        ({"doublon_de": "12"}, Motif.DOUBLON_SOURCE),
    ],
)
def test_prix_exclus(champs: dict[str, object], motif: Motif) -> None:
    assert motif_exclusion(prix(**champs)) is motif


def test_releve_ean_magasin_date_minuit_utc() -> None:
    r = releve_depuis_prix(prix(prix=Decimal("2.385")), "11", None)
    assert (r.product_id, r.store_id, r.date) == ("3302740087103", "11", MINUIT)
    assert r.prix == Decimal("2.39")
    assert r.source_ref == "336261"
    assert r.disponible
    assert r.promo is None


def test_promo_avec_type_et_prix_barre() -> None:
    p = prix(en_remise=True, type_remise="QUANTITY", prix_sans_remise=Decimal("3.1"))
    texte = promo(p)
    assert texte is not None
    assert texte.startswith("remise")
    assert "QUANTITY" in texte
    assert "3.10" in texte


def test_promo_sans_details() -> None:
    assert promo(prix(en_remise=True)) == "remise"


def test_chaine_de_categories() -> None:
    chaine = categories_du_produit(ProduitSource(categories=("en:a", "en:b", "c")))
    assert chaine == [
        Categorie("en:a", "a", None),
        Categorie("en:b", "b", "en:a"),
        Categorie("c", "c", "en:b"),
    ]


def test_sans_categorie_non_classe() -> None:
    assert categories_du_produit(ProduitSource()) == [NON_CLASSE]
    assert categories_du_produit(None) == [NON_CLASSE]


def test_tags_en_double_ignores() -> None:
    chaine = categories_du_produit(ProduitSource(categories=("a", "b", "a")))
    assert [c.slug for c in chaine] == ["a", "b"]


def test_nom_de_tag() -> None:
    assert nom_de_tag("en:meat-analogues") == "meat analogues"
    assert nom_de_tag("sans-prefixe") == "sans prefixe"


def test_produit_nouveau() -> None:
    p = produit_depuis_prix(prix(), "b", None)
    assert (p.product_id, p.ean, p.categorie) == ("3302740087103",) * 2 + ("b",)
    assert (p.nom, p.marque) == ("Haricots blancs", "U")
    assert p.mode_de_prix is ModeDePrix.A_LA_PIECE
    assert p.premiere_vue == p.derniere_vue == MINUIT


def test_produit_sans_fiche_prend_le_nom_du_prix() -> None:
    assert produit_depuis_prix(prix(produit=None), "b", None).nom == (
        "TR HARICOTS BLANCS"
    )


def test_produit_existant_garde_ses_bornes_de_dates() -> None:
    avant = datetime(2026, 1, 1, tzinfo=timezone.utc)
    apres = datetime(2026, 12, 1, tzinfo=timezone.utc)
    existant = Produit("3302740087103", "b", premiere_vue=avant, derniere_vue=apres)
    p = produit_depuis_prix(prix(), "b", existant)
    assert (p.premiere_vue, p.derniere_vue) == (avant, apres)
