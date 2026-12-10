"""Configuration et client PocketBase, avec une fausse session HTTP."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import pytest
import requests

from scrapper.catalogue.infrastructure.pocketbase.client import ClientPocketBase
from scrapper.catalogue.infrastructure.pocketbase.config import (
    ConfigPocketBase,
    lire_config,
)
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    ConfigurationManquante,
    DepotIndisponible,
    EcritureRefusee,
    JetonExpire,
    JetonRefuse,
)
from tests.catalogue.jetons import jeton_factice

EXP = 10_000  # expiration (epoch) du jeton de test
JETON = jeton_factice(EXP)
CONFIG = ConfigPocketBase("http://pb.test", JETON)


def reponse(statut: int, corps: object = None) -> requests.Response:
    r = requests.Response()
    r.status_code = statut
    r._content = b"" if corps is None else json.dumps(corps).encode()
    return r


class FausseSession(requests.Session):
    """Rejoue une file de réponses ; enregistre (méthode, chemin, jeton)."""

    def __init__(self, *reponses: requests.Response | Exception) -> None:
        super().__init__()
        self.file = list(reponses)
        self.appels: list[tuple[str, str, str | None]] = []

    def request(  # type: ignore[override]
        self, method: str, url: str, **kwargs: Any
    ) -> requests.Response:
        chemin = url.removeprefix(CONFIG.url)
        self.appels.append(
            (method, chemin, kwargs.get("headers", {}).get("Authorization"))
        )
        suivante = self.file.pop(0)
        if isinstance(suivante, Exception):
            raise suivante
        return suivante


def refresh_ok() -> requests.Response:
    return reponse(200, {"token": JETON})


def liste(*ids: str) -> requests.Response:
    return reponse(200, {"items": [{"id": i} for i in ids]})


def client(
    *reponses: requests.Response | Exception,
    maintenant: float = 0,
    config: ConfigPocketBase = CONFIG,
) -> tuple[ClientPocketBase, FausseSession]:
    session = FausseSession(*reponses)
    return ClientPocketBase(
        config, session, par_page=2, horloge=lambda: maintenant
    ), session


# --- configuration -----------------------------------------------------------


def test_jeton_absent_nomme_la_variable() -> None:
    with pytest.raises(ConfigurationManquante, match="POCKETBASE_BOT_TOKEN"):
        lire_config({"POCKETBASE_URL": "http://x"})


def test_le_jeton_n_apparait_pas_dans_la_configuration() -> None:
    config = lire_config({"POCKETBASE_URL": "http://x/", "POCKETBASE_BOT_TOKEN": JETON})
    assert config.url == "http://x"
    assert config.jeton == JETON
    assert JETON not in repr(config)


# --- validation du jeton au démarrage ----------------------------------------


def test_jeton_valide_accepte_par_le_serveur() -> None:
    c, session = client(refresh_ok())
    c.valider_jeton()
    assert session.appels == [
        ("POST", "/api/collections/courseu_bots/auth-refresh", JETON)
    ]
    assert c.expiration() == datetime.fromtimestamp(EXP, tz=timezone.utc)


def test_jeton_illisible_refuse_sans_appel_serveur() -> None:
    c, session = client(config=ConfigPocketBase("http://pb.test", "pas-un-jwt"))
    with pytest.raises(JetonRefuse, match="illisible"):
        c.valider_jeton()
    assert session.appels == []


def test_jeton_expire_refuse_sans_appel_serveur() -> None:
    c, session = client(maintenant=EXP)
    with pytest.raises(JetonExpire) as e:
        c.valider_jeton()
    assert e.value.expiration == datetime.fromtimestamp(EXP, tz=timezone.utc)
    assert "1970-01-01 02:46 UTC" in str(e.value)
    assert session.appels == []


@pytest.mark.parametrize("statut", [401, 403])
def test_jeton_refuse_par_le_serveur(statut: int) -> None:
    c, _ = client(reponse(statut, {"message": "refusé"}))
    with pytest.raises(JetonRefuse) as e:
        c.valider_jeton()
    assert JETON not in str(e.value)


def test_validation_serveur_injoignable() -> None:
    c, _ = client(requests.ConnectionError("refus"))
    with pytest.raises(DepotIndisponible):
        c.valider_jeton()


def test_validation_serveur_en_erreur() -> None:
    c, _ = client(reponse(503))
    with pytest.raises(DepotIndisponible):
        c.valider_jeton()


# --- jeton pendant le fonctionnement -----------------------------------------


def test_jeton_expire_en_cours_de_route_requete_non_envoyee() -> None:
    """PocketBase renverrait 200 et une liste vide : la requête n'est pas
    envoyée et JetonExpire est levée."""
    c, session = client(liste("a"))
    assert c.premier("x", "") == {"id": "a"}
    c._horloge = lambda: EXP
    with pytest.raises(JetonExpire):
        c.premier("x", "")
    assert len(session.appels) == 1


def test_401_donne_jeton_refuse_sans_nouvelle_tentative() -> None:
    c, session = client(reponse(401), liste("a"))
    with pytest.raises(JetonRefuse):
        c.premier("x", "")
    assert len(session.appels) == 1


def test_chaque_requete_porte_le_jeton() -> None:
    c, session = client(liste("a"))
    c.premier("x", "")
    assert session.appels[0][2] == JETON


# --- transport ---------------------------------------------------------------


def test_injoignable_donne_depot_indisponible() -> None:
    c, _ = client(requests.ConnectionError("refus"))
    with pytest.raises(DepotIndisponible):
        c.voir("x", "a" * 15)


def test_erreur_5xx_donne_depot_indisponible() -> None:
    c, _ = client(reponse(503))
    with pytest.raises(DepotIndisponible):
        c.voir("x", "a" * 15)


def test_400_donne_ecriture_refusee() -> None:
    c, _ = client(reponse(400, {"message": "Failed to create record."}))
    with pytest.raises(EcritureRefusee, match="Failed to create record"):
        c.creer("x", {})


def test_404_sur_voir_donne_none() -> None:
    c, _ = client(reponse(404, {"message": "not found"}))
    assert c.voir("x", "a" * 15) is None


# --- pagination --------------------------------------------------------------


def test_lister_parcourt_toutes_les_pages() -> None:
    c, session = client(liste("a", "b"), liste("c", "d"), liste("e"))
    assert [r["id"] for r in c.lister("x")] == ["a", "b", "c", "d", "e"]
    assert len(session.appels) == 3
