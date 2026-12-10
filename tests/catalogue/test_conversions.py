"""Conversions PocketBase → domaine, sur des enregistrements écrits à la main."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import pytest

from scrapper.catalogue.domain.modeles import ModeDePrix, StatutCollecte
from scrapper.catalogue.infrastructure.pocketbase.conversions import (
    categorie_depuis_pb,
    collecte_depuis_pb,
    date_vers_pb,
    magasin_depuis_pb,
    produit_depuis_pb,
    releve_depuis_pb,
)
from scrapper.catalogue.infrastructure.pocketbase.erreurs import DonneeInvalide

CAT = {"id": "cat000000000001", "slug": "sucre", "name": "", "parent": ""}
MAGASIN = {"id": "sto000000000001", "store_id": "s1"}


def produit(**champs: Any) -> dict[str, Any]:
    rec = {
        "id": "pro000000000001",
        "product_id": "5043016",
        "category": CAT["id"],
        "ean": "",
        "name": "Sucre",
        "brand": "",
        "image_url": "",
        "unit_label": "",
        "first_seen": "2026-12-10 10:00:00.123Z",
        "last_seen": "",
        "expand": {"category": CAT},
    }
    rec.update(champs)
    return rec


def collecte(**champs: Any) -> dict[str, Any]:
    rec = {
        "id": "run000000000001",
        "store": MAGASIN["id"],
        "started_at": "2026-12-10 10:00:00.000Z",
        "ended_at": "2026-12-10 10:05:00.000Z",
        "pages": 0,
        "products_count": 0,
        "status": "erreur",
        "expand": {"store": MAGASIN},
    }
    rec.update(champs)
    return rec


def releve(prix: object) -> dict[str, Any]:
    return {
        "price": prix,
        "promo": "",
        "available": True,
        "scraped_at": "2026-12-10 10:00:00.000Z",
        "run": "",
    }


def test_prix_249_donne_decimal() -> None:
    assert releve_depuis_pb(releve(2.49), "p", "s").prix == Decimal("2.49")
    assert releve_depuis_pb(releve(3), "p", "s").prix == Decimal("3.00")


def test_textes_vides_donnent_none() -> None:
    p = produit_depuis_pb(produit())
    assert (p.ean, p.marque, p.url_image, p.mode_de_prix, p.derniere_vue) == (
        None,
        None,
        None,
        None,
        None,
    )
    assert (
        magasin_depuis_pb({"store_id": "35134", "name": "", "slug": "", "city": ""}).nom
        is None
    )


def test_dates_utc_a_la_milliseconde() -> None:
    p = produit_depuis_pb(produit())
    assert p.premiere_vue == datetime(
        2026, 12, 10, 10, 0, 0, 123000, tzinfo=timezone.utc
    )
    d = datetime(2026, 12, 10, 10, 0, 0, 123456, tzinfo=timezone.utc)
    assert date_vers_pb(d) == "2026-12-10 10:00:00.123Z"
    assert date_vers_pb(None) == ""


def test_prix_au_kilo() -> None:
    assert (
        produit_depuis_pb(produit(unit_label="prix au kilo")).mode_de_prix
        is ModeDePrix.AU_KILO
    )
    assert (
        produit_depuis_pb(produit(unit_label="à la pièce")).mode_de_prix
        is ModeDePrix.A_LA_PIECE
    )


def test_unit_label_inconnu_nomme_le_champ_et_la_valeur() -> None:
    with pytest.raises(DonneeInvalide) as e:
        produit_depuis_pb(produit(unit_label="au litre"))
    assert e.value.champ == "unit_label"
    assert e.value.valeur == "au litre"
    assert "unit_label" in str(e.value)
    assert "au litre" in str(e.value)


def test_relation_a_plusieurs_valeurs() -> None:
    with pytest.raises(DonneeInvalide, match="category"):
        produit_depuis_pb(produit(category=["a" * 15, "b" * 15]))


def test_relation_en_liste_a_une_valeur_acceptee() -> None:
    assert produit_depuis_pb(produit(category=[CAT["id"]])).categorie == "sucre"


def test_parent_de_categorie() -> None:
    parent = {**CAT, "id": "par000000000001", "slug": "epicerie"}
    rec = {**CAT, "parent": parent["id"], "expand": {"parent": parent}}
    assert categorie_depuis_pb(rec).parent == "epicerie"
    assert categorie_depuis_pb(CAT).parent is None


def test_collecte_abandonnee_compteurs_vides() -> None:
    c = collecte_depuis_pb(collecte())
    assert c.statut is StatutCollecte.ERREUR
    assert (c.pages, c.nb_produits) == (None, None)


def test_collecte_terminee_compteurs() -> None:
    c = collecte_depuis_pb(collecte(status="ok", pages=3, products_count=40))
    assert (c.statut, c.pages, c.nb_produits) == (StatutCollecte.OK, 3, 40)
    c = collecte_depuis_pb(collecte(status="bloqué"))
    assert (c.statut, c.pages, c.nb_produits) == (StatutCollecte.BLOQUE, 0, 0)


def test_collecte_sans_fin_est_en_cours() -> None:
    c = collecte_depuis_pb(collecte(ended_at="", status=""))
    assert c.statut is StatutCollecte.EN_COURS
    assert c.fin is None
    assert (c.pages, c.nb_produits) == (None, None)


@pytest.mark.parametrize(
    ("status", "message"), [("", "statut absent"), ("annulé", "inconnue")]
)
def test_statut_invalide_sur_collecte_terminee(status: str, message: str) -> None:
    with pytest.raises(DonneeInvalide, match=message) as e:
        collecte_depuis_pb(collecte(status=status))
    assert e.value.champ == "status"
