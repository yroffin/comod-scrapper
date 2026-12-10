"""Cas d'usage DemarrerCollecte, avec des fakes en mémoire."""

from __future__ import annotations

from datetime import timedelta

import pytest

from scrapper.catalogue.application.demarrer_collecte import DemarrerCollecte
from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import StatutCollecte
from tests.catalogue.fakes import (
    T0,
    CategoriesEnMemoire,
    CollectesEnMemoire,
    HorlogeFixe,
)


def preparer() -> tuple[DemarrerCollecte, CollectesEnMemoire, HorlogeFixe]:
    categories = CategoriesEnMemoire("sucre", "bio")
    collectes = CollectesEnMemoire(categories)
    horloge = HorlogeFixe()
    return DemarrerCollecte(collectes, categories, horloge), collectes, horloge


def test_demarre_une_collecte_en_cours() -> None:
    demarrer, collectes, _ = preparer()
    id = demarrer("sucre")
    en_cours = collectes.en_cours()
    assert en_cours is not None
    assert en_cours.id == id
    assert en_cours.statut is StatutCollecte.EN_COURS
    assert en_cours.debut == T0


def test_les_orphelines_sont_abandonnees_au_demarrage() -> None:
    demarrer, collectes, horloge = preparer()
    ancienne = collectes.demarrer("bio", T0 - timedelta(hours=3))
    nouvelle = demarrer("sucre")
    a = collectes.collectes[ancienne]
    assert a.statut is StatutCollecte.ERREUR
    assert a.fin == horloge.instant == collectes.collectes[nouvelle].debut
    assert [c.id for c in collectes.non_terminees()] == [nouvelle]


def test_categorie_inconnue_ne_modifie_rien() -> None:
    demarrer, collectes, _ = preparer()
    orpheline = collectes.demarrer("bio", T0 - timedelta(hours=1))
    with pytest.raises(ReferenceInconnue):
        demarrer("inconnue")
    assert list(collectes.collectes) == [orpheline]
    assert collectes.collectes[orpheline].statut is StatutCollecte.EN_COURS
