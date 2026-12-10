"""Critères « Prix » contre PocketBase réel."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import (
    Categorie,
    CollecteId,
    Magasin,
    Produit,
    ReleveDePrix,
)
from scrapper.catalogue.infrastructure.pocketbase.fabrique import DepotsPocketBase
from tests.catalogue.fakes import T0
from tests.catalogue.integration.conftest import InstancePocketBase

pytestmark = pytest.mark.integration


def preparer(depots: DepotsPocketBase) -> CollecteId:
    depots.categories.enregistrer(Categorie("sucre"))
    depots.produits.enregistrer(Produit("p1", "sucre"))
    depots.magasins.enregistrer(Magasin("s1"))
    return depots.collectes.demarrer("sucre", T0)


def releve(
    prix: str, minutes: int = 0, collecte: CollecteId | None = None
) -> ReleveDePrix:
    return ReleveDePrix(
        "p1",
        "s1",
        Decimal(prix),
        T0 + timedelta(minutes=minutes),
        promo="-34 %",
        disponible=True,
        collecte=collecte,
    )


def test_historique_et_dernier(depots: DepotsPocketBase) -> None:
    preparer(depots)
    depots.prix.ajouter(releve("1.50", minutes=0))
    depots.prix.ajouter(releve("1.70", minutes=10))
    historique = depots.prix.historique("p1", "s1")
    assert [r.prix for r in historique] == [Decimal("1.70"), Decimal("1.50")]
    assert depots.prix.dernier("p1", "s1") == releve("1.70", minutes=10)


def test_doublons_dans_une_collecte_conserves(depots: DepotsPocketBase) -> None:
    collecte = preparer(depots)
    depots.prix.ajouter(releve("2.00", collecte=collecte))
    depots.prix.ajouter(releve("2.00", collecte=collecte))
    assert depots.prix.historique("p1", "s1") == [
        releve("2.00", collecte=collecte),
        releve("2.00", collecte=collecte),
    ]


def test_prix_249_relu_en_decimal(depots: DepotsPocketBase) -> None:
    preparer(depots)
    depots.prix.ajouter(releve("2.49"))
    dernier = depots.prix.dernier("p1", "s1")
    assert dernier is not None
    assert dernier.prix == Decimal("2.49")


@pytest.mark.parametrize(
    ("product_id", "store_id", "collecte"),
    [("inconnu", "s1", None), ("p1", "inconnu", None), ("p1", "s1", "zzzzzzzzzzzzzzz")],
)
def test_reference_inconnue_aucun_releve_cree(
    depots: DepotsPocketBase,
    pocketbase: InstancePocketBase,
    product_id: str,
    store_id: str,
    collecte: str | None,
) -> None:
    preparer(depots)
    r = ReleveDePrix(
        product_id,
        store_id,
        Decimal("1"),
        T0,
        collecte=None if collecte is None else CollecteId(collecte),
    )
    with pytest.raises(ReferenceInconnue):
        depots.prix.ajouter(r)
    assert pocketbase.compter("courseu_prices") == 0


def test_lecture_sur_reference_inconnue(depots: DepotsPocketBase) -> None:
    assert depots.prix.dernier("x", "y") is None
    assert depots.prix.historique("x", "y") == []


def test_dernier_tous_magasins(depots: DepotsPocketBase) -> None:
    preparer(depots)
    depots.magasins.enregistrer(Magasin("s2"))
    depots.prix.ajouter(releve("1.50", minutes=0))
    plus_recent = ReleveDePrix("p1", "s2", Decimal("1.70"), T0 + timedelta(minutes=10))
    depots.prix.ajouter(plus_recent)
    assert depots.prix.dernier_tous_magasins("p1") == plus_recent


def test_dernier_tous_magasins_sans_releve(depots: DepotsPocketBase) -> None:
    preparer(depots)
    assert depots.prix.dernier_tous_magasins("p1") is None
    assert depots.prix.dernier_tous_magasins("inconnu") is None
