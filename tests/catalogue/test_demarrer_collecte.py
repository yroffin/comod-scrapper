"""Cas d'usage DemarrerCollecte, avec des fakes en mémoire."""

from __future__ import annotations

from datetime import timedelta

import pytest

from scrapper.catalogue.application.demarrer_collecte import DemarrerCollecte
from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import Magasin, StatutCollecte
from tests.catalogue.fakes import (
    T0,
    CollectesEnMemoire,
    HorlogeFixe,
    MagasinsEnMemoire,
)


def preparer() -> tuple[DemarrerCollecte, CollectesEnMemoire, HorlogeFixe]:
    magasins = MagasinsEnMemoire()
    for store_id in ("s1", "s2"):
        magasins.enregistrer(Magasin(store_id))
    collectes = CollectesEnMemoire(magasins)
    horloge = HorlogeFixe()
    return DemarrerCollecte(collectes, magasins, horloge), collectes, horloge


def test_demarre_une_collecte_en_cours() -> None:
    demarrer, collectes, _ = preparer()
    id = demarrer("s1")
    en_cours = collectes.en_cours()
    assert en_cours is not None
    assert en_cours.id == id
    assert en_cours.statut is StatutCollecte.EN_COURS
    assert en_cours.debut == T0


def test_les_orphelines_sont_abandonnees_au_demarrage() -> None:
    demarrer, collectes, horloge = preparer()
    ancienne = collectes.demarrer("s2", T0 - timedelta(hours=3))
    nouvelle = demarrer("s1")
    a = collectes.collectes[ancienne]
    assert a.statut is StatutCollecte.ERREUR
    assert a.fin == horloge.instant == collectes.collectes[nouvelle].debut
    assert [c.id for c in collectes.non_terminees()] == [nouvelle]


def test_magasin_inconnu_ne_modifie_rien() -> None:
    demarrer, collectes, _ = preparer()
    orpheline = collectes.demarrer("s2", T0 - timedelta(hours=1))
    with pytest.raises(ReferenceInconnue):
        demarrer("inconnue")
    assert list(collectes.collectes) == [orpheline]
    assert collectes.collectes[orpheline].statut is StatutCollecte.EN_COURS
