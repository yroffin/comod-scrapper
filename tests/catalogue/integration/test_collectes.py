"""Critères « Collectes » et « Connexion » contre PocketBase réel."""

from __future__ import annotations

import socket
from datetime import timedelta

import pytest

from scrapper.catalogue.application.demarrer_collecte import DemarrerCollecte
from scrapper.catalogue.domain.erreurs import ReferenceInconnue, TransitionInvalide
from scrapper.catalogue.domain.modeles import Categorie, StatutCollecte
from scrapper.catalogue.infrastructure.pocketbase.config import ConfigPocketBase
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    ConfigurationManquante,
    DepotIndisponible,
    JetonRefuse,
)
from scrapper.catalogue.infrastructure.pocketbase.fabrique import (
    DepotsPocketBase,
    connecter,
    connecter_depuis_environnement,
)
from tests.catalogue.fakes import T0, HorlogeFixe
from tests.catalogue.integration.conftest import InstancePocketBase
from tests.catalogue.jetons import jeton_factice

pytestmark = pytest.mark.integration


def test_categorie_inconnue_aucune_collecte(
    depots: DepotsPocketBase, pocketbase: InstancePocketBase
) -> None:
    with pytest.raises(ReferenceInconnue):
        depots.collectes.demarrer("inconnue", T0)
    assert pocketbase.compter("courseu_scrape_runs") == 0


def test_demarrer_puis_terminer(depots: DepotsPocketBase) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    id = depots.collectes.demarrer("sucre", T0)
    en_cours = depots.collectes.en_cours()
    assert en_cours is not None
    assert (en_cours.id, en_cours.statut, en_cours.debut) == (
        id,
        StatutCollecte.EN_COURS,
        T0,
    )

    fin = T0 + timedelta(minutes=5)
    depots.collectes.terminer(
        id, fin, pages=3, nb_produits=40, statut=StatutCollecte.OK
    )
    terminee = depots.collectes.derniere_terminee()
    assert terminee is not None
    assert (terminee.id, terminee.statut, terminee.fin) == (id, StatutCollecte.OK, fin)
    assert (terminee.pages, terminee.nb_produits) == (3, 40)
    assert depots.collectes.en_cours() is None


def test_terminer_en_cours_refuse_sans_modification(depots: DepotsPocketBase) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    id = depots.collectes.demarrer("sucre", T0)
    with pytest.raises(TransitionInvalide):
        depots.collectes.terminer(id, T0, 1, 1, StatutCollecte.EN_COURS)
    en_cours = depots.collectes.en_cours()
    assert en_cours is not None
    assert (en_cours.id, en_cours.fin, en_cours.statut) == (
        id,
        None,
        StatutCollecte.EN_COURS,
    )


def test_orpheline_abandonnee_au_demarrage(depots: DepotsPocketBase) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    depots.categories.enregistrer(Categorie("bio"))
    ancienne = depots.collectes.demarrer("bio", T0 - timedelta(hours=2))
    horloge = HorlogeFixe(T0)
    nouvelle = DemarrerCollecte(depots.collectes, depots.categories, horloge)("sucre")

    assert [c.id for c in depots.collectes.non_terminees()] == [nouvelle]
    recentes = {c.id: c for c in depots.collectes.recentes(10)}
    assert recentes[ancienne].statut is StatutCollecte.ERREUR
    assert recentes[ancienne].fin == T0 == recentes[nouvelle].debut
    assert recentes[nouvelle].statut is StatutCollecte.EN_COURS


def test_collecte_abandonnee_compteurs_vides(depots: DepotsPocketBase) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    id = depots.collectes.demarrer("sucre", T0)
    depots.collectes.abandonner(id, T0 + timedelta(minutes=1))
    c = depots.collectes.derniere_terminee()
    assert c is not None
    assert (c.statut, c.pages, c.nb_produits) == (StatutCollecte.ERREUR, None, None)


def test_recentes_de_la_plus_recente_a_la_plus_ancienne(
    depots: DepotsPocketBase,
) -> None:
    depots.categories.enregistrer(Categorie("sucre"))
    ids = [
        depots.collectes.demarrer("sucre", T0 + timedelta(minutes=i)) for i in range(3)
    ]
    assert [c.id for c in depots.collectes.recentes(2)] == [ids[2], ids[1]]
    en_cours = depots.collectes.en_cours()
    assert en_cours is not None
    assert en_cours.id == ids[2]


# --- Connexion ---------------------------------------------------------------


def _port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_pocketbase_arrete_depot_indisponible() -> None:
    config = ConfigPocketBase(f"http://127.0.0.1:{_port_libre()}", jeton_factice())
    with pytest.raises(DepotIndisponible):
        connecter(config)


def test_jeton_absent_demarrage_impossible(pocketbase: InstancePocketBase) -> None:
    env = {"POCKETBASE_URL": pocketbase.url}
    with pytest.raises(ConfigurationManquante, match="POCKETBASE_BOT_TOKEN"):
        connecter_depuis_environnement(env)


def test_jeton_impersonate_valide(pocketbase: InstancePocketBase) -> None:
    """auth-refresh accepte un jeton non renouvelable (PocketBase >= 0.29)."""
    depots = connecter(pocketbase.bot)
    assert depots.categories.lister() is not None


def test_jeton_revoque_par_changement_de_mot_de_passe(
    pocketbase: InstancePocketBase,
) -> None:
    bot_id = pocketbase.creer_bot()  # bot dédié : celui des autres tests reste valide
    jeton = pocketbase.jeton(bot_id)
    pocketbase.changer_mot_de_passe(bot_id)
    with pytest.raises(JetonRefuse) as e:
        connecter(ConfigPocketBase(pocketbase.url, jeton))
    assert jeton not in str(e.value)


def test_jeton_superutilisateur_refuse(pocketbase: InstancePocketBase) -> None:
    jeton_admin = str(pocketbase.admin.headers["Authorization"])
    with pytest.raises(JetonRefuse):
        connecter(ConfigPocketBase(pocketbase.url, jeton_admin))


def test_jeton_signe_par_une_autre_instance_refuse(
    pocketbase: InstancePocketBase,
) -> None:
    with pytest.raises(JetonRefuse):
        connecter(ConfigPocketBase(pocketbase.url, jeton_factice()))
