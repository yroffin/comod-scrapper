"""Critères « Produits » (et magasins, catégories) contre PocketBase réel."""

from __future__ import annotations

from datetime import timedelta

import pytest
import requests

from scrapper.catalogue.domain.erreurs import ReferenceInconnue, ValeurInvalide
from scrapper.catalogue.domain.modeles import Categorie, Magasin, ModeDePrix, Produit
from scrapper.catalogue.infrastructure.pocketbase.erreurs import DonneeInvalide
from scrapper.catalogue.infrastructure.pocketbase.fabrique import DepotsPocketBase
from tests.catalogue.fakes import T0
from tests.catalogue.integration.conftest import PAR_PAGE_TEST, InstancePocketBase

pytestmark = pytest.mark.integration


def produit_complet() -> Produit:
    return Produit(
        product_id="5043016",
        categorie="sucre",
        ean="3256220000000",
        nom="Sucre en poudre",
        marque="U",
        url_image="https://img.test/5043016.jpg",
        mode_de_prix=ModeDePrix.AU_KILO,
        premiere_vue=T0,
        derniere_vue=T0 + timedelta(hours=1, microseconds=123456),
    )


def test_produit_inconnu_enregistre_puis_relu(depots: DepotsPocketBase) -> None:
    depots.categories.enregistrer(Categorie("sucre", "Sucre"))
    depots.produits.enregistrer(produit_complet())
    relu = depots.produits.get("5043016")
    attendu = produit_complet()
    # dates tronquées à la milliseconde par PocketBase
    assert relu == Produit(
        **{
            **attendu.__dict__,
            "derniere_vue": T0 + timedelta(hours=1, microseconds=123000),
        }
    )
    assert depots.produits.get("inconnu") is None


def test_deux_enregistrements_un_seul_produit_premiere_vue_conservee(
    depots: DepotsPocketBase,
) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    depots.produits.enregistrer(
        Produit("1", "sucre", nom="A", premiere_vue=T0, derniere_vue=T0)
    )
    plus_tard = T0 + timedelta(days=2)
    depots.produits.enregistrer(
        Produit("1", "sucre", nom="B", premiere_vue=plus_tard, derniere_vue=plus_tard)
    )
    assert depots.produits.compter() == 1
    relu = depots.produits.get("1")
    assert relu is not None
    assert (relu.nom, relu.premiere_vue, relu.derniere_vue) == ("B", T0, plus_tard)


def test_lister_par_categorie_renvoie_toutes_les_pages(
    depots: DepotsPocketBase,
) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    depots.categories.enregistrer(Categorie("bio"))
    n = PAR_PAGE_TEST * 2 + 1
    for i in range(n):
        depots.produits.enregistrer(Produit(f"s{i:02d}", "sucre"))
    depots.produits.enregistrer(Produit("b1", "bio"))
    ids = [p.product_id for p in depots.produits.lister_par_categorie("sucre")]
    assert ids == [f"s{i:02d}" for i in range(n)]
    assert depots.produits.compter() == n + 1


def test_categorie_inconnue_aucun_produit_cree(
    depots: DepotsPocketBase, pocketbase: InstancePocketBase
) -> None:
    with pytest.raises(ReferenceInconnue):
        depots.produits.enregistrer(Produit("1", "inconnue"))
    assert pocketbase.compter("courseu_products") == 0


def test_produit_sans_categorie_refuse(
    depots: DepotsPocketBase, pocketbase: InstancePocketBase
) -> None:
    with pytest.raises(ValeurInvalide):
        depots.produits.enregistrer(Produit("1", ""))
    assert pocketbase.compter("courseu_products") == 0


def test_prix_au_kilo(depots: DepotsPocketBase) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    depots.produits.enregistrer(Produit("1", "sucre", mode_de_prix=ModeDePrix.AU_KILO))
    relu = depots.produits.get("1")
    assert relu is not None
    assert relu.mode_de_prix is ModeDePrix.AU_KILO


def test_unit_label_inconnu_donnee_invalide(
    depots: DepotsPocketBase, pocketbase: InstancePocketBase
) -> None:
    """Une valeur hors liste ne peut venir que d'un schéma modifié : on ajoute
    temporairement la valeur au select, puis on rétablit le schéma."""
    depots.categories.enregistrer(Categorie("sucre"))
    depots.produits.enregistrer(Produit("1", "sucre"))
    url = f"{pocketbase.url}/api/collections/courseu_products"
    collection = pocketbase.admin.get(url).json()
    champ = next(f for f in collection["fields"] if f["name"] == "unit_label")
    origine = list(champ["values"])
    champ["values"] = [*origine, "au litre"]
    pocketbase.admin.patch(
        url, json={"fields": collection["fields"]}
    ).raise_for_status()
    try:
        enregistrements = f"{url}/records"
        rec = pocketbase.admin.get(
            enregistrements, params={"filter": 'product_id="1"'}
        ).json()
        id_pb = rec["items"][0]["id"]
        pocketbase.admin.patch(
            f"{enregistrements}/{id_pb}", json={"unit_label": "au litre"}
        ).raise_for_status()
        with pytest.raises(DonneeInvalide) as e:
            depots.produits.get("1")
        assert (e.value.champ, e.value.valeur) == ("unit_label", "au litre")
    finally:
        pocketbase.admin.patch(
            f"{url}/records/{id_pb}", json={"unit_label": ""}
        ).raise_for_status()
        champ["values"] = origine
        r = pocketbase.admin.patch(url, json={"fields": collection["fields"]})
        if not r.ok:
            raise requests.HTTPError(r.text)


def test_magasin_et_categorie_parente(depots: DepotsPocketBase) -> None:
    depots.magasins.enregistrer(Magasin("35134", "Super U", ville="Saint-Aubin"))
    depots.magasins.enregistrer(Magasin("35134", "Super U ST AUBIN"))
    assert depots.magasins.get("35134") == Magasin("35134", "Super U ST AUBIN")
    with pytest.raises(ReferenceInconnue):
        depots.categories.enregistrer(Categorie("bonbons", parent="sucre"))
    depots.categories.enregistrer(Categorie("sucre"))
    depots.categories.enregistrer(Categorie("bonbons", "Bonbons", parent="sucre"))
    assert depots.categories.lister() == [
        Categorie("bonbons", "Bonbons", "sucre"),
        Categorie("sucre"),
    ]
