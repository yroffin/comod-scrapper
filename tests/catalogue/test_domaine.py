"""Règles de valeur du domaine du catalogue."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from scrapper.catalogue.domain.erreurs import TransitionInvalide, ValeurInvalide
from scrapper.catalogue.domain.modeles import (
    Collecte,
    CollecteId,
    Magasin,
    Produit,
    ReleveDePrix,
    StatutCollecte,
    verifier_statut_de_fin,
)
from scrapper.shared.erreurs import DomainError
from tests.catalogue.fakes import T0


def releve(prix: str, date: datetime = T0) -> ReleveDePrix:
    return ReleveDePrix("p1", "s1", Decimal(prix), date)


def test_produit_sans_categorie_est_refuse() -> None:
    with pytest.raises(ValeurInvalide, match="catégorie"):
        Produit("p1", "")


def test_identites_obligatoires() -> None:
    with pytest.raises(ValeurInvalide):
        Produit("", "sucre")
    with pytest.raises(ValeurInvalide):
        Magasin("")


@pytest.mark.parametrize("prix", ["0", "-1.00", "2.499"])
def test_prix_invalides(prix: str) -> None:
    with pytest.raises(ValeurInvalide):
        releve(prix)


def test_prix_valides() -> None:
    assert releve("2.49").prix == Decimal("2.49")
    assert releve("3").prix == Decimal("3")


@pytest.mark.parametrize(
    "date",
    [
        datetime(2026, 12, 10),
        datetime(2026, 12, 10, tzinfo=timezone(timedelta(hours=1))),
    ],
)
def test_dates_utc_avec_fuseau_obligatoires(date: datetime) -> None:
    with pytest.raises(ValeurInvalide, match="UTC"):
        releve("1", date)
    with pytest.raises(ValeurInvalide):
        Collecte(CollecteId("c"), "sucre", date)


def test_une_collecte_ne_se_termine_pas_en_cours() -> None:
    with pytest.raises(TransitionInvalide):
        verifier_statut_de_fin(StatutCollecte.EN_COURS)
    for statut in (StatutCollecte.OK, StatutCollecte.BLOQUE, StatutCollecte.ERREUR):
        verifier_statut_de_fin(statut)


def test_erreurs_du_domaine_sont_des_domain_error() -> None:
    assert issubclass(ValeurInvalide, DomainError)
    assert issubclass(TransitionInvalide, DomainError)
