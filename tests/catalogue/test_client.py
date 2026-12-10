"""Configuration et client PocketBase, avec une fausse session HTTP."""

from __future__ import annotations

import base64
import json
from typing import Any

import pytest
import requests

from scrapper.catalogue.infrastructure.pocketbase.client import ClientPocketBase
from scrapper.catalogue.infrastructure.pocketbase.config import (
    ConfigPocketBase,
    lire_config,
)
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    AuthentificationRefusee,
    ConfigurationManquante,
    DepotIndisponible,
    EcritureRefusee,
)

MDP = "valeur-de-test"  # noqa: S105 - valeur factice, jamais envoyée à un vrai serveur
CONFIG = ConfigPocketBase("http://pb.test", "bot@test", MDP)


def jeton(exp: float) -> str:
    charge = (
        base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    )
    return f"entete.{charge}.signature"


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


def auth(exp: float = 10_000) -> requests.Response:
    return reponse(200, {"token": jeton(exp)})


def liste(*ids: str) -> requests.Response:
    return reponse(200, {"items": [{"id": i} for i in ids]})


def client(
    *reponses: requests.Response | Exception, maintenant: float = 0
) -> tuple[ClientPocketBase, FausseSession]:
    session = FausseSession(*reponses)
    return ClientPocketBase(
        CONFIG, session, par_page=2, horloge=lambda: maintenant
    ), session


# --- configuration -----------------------------------------------------------


def test_mot_de_passe_absent_nomme_la_variable() -> None:
    env = {"POCKETBASE_URL": "http://x", "POCKETBASE_BOT_IDENTITY": "bot"}
    with pytest.raises(ConfigurationManquante, match="POCKETBASE_BOT_PASSWORD"):
        lire_config(env)


def test_le_mot_de_passe_n_apparait_jamais() -> None:
    env = {
        "POCKETBASE_URL": "http://x/",
        "POCKETBASE_BOT_IDENTITY": "bot",
        "POCKETBASE_BOT_PASSWORD": MDP,
    }
    config = lire_config(env)
    assert config.url == "http://x"
    assert MDP not in repr(config)
    c, _ = client(reponse(400, {"message": "Failed to authenticate."}))
    with pytest.raises(AuthentificationRefusee) as e:
        c.authentifier()
    assert MDP not in str(e.value)


# --- transport ---------------------------------------------------------------


def test_injoignable_donne_depot_indisponible() -> None:
    c, _ = client(requests.ConnectionError("refus"))
    with pytest.raises(DepotIndisponible):
        c.authentifier()


def test_erreur_5xx_donne_depot_indisponible() -> None:
    c, _ = client(auth(), reponse(503))
    with pytest.raises(DepotIndisponible):
        c.voir("x", "a" * 15)


def test_400_donne_ecriture_refusee() -> None:
    c, _ = client(auth(), reponse(400, {"message": "Failed to create record."}))
    with pytest.raises(EcritureRefusee, match="Failed to create record"):
        c.creer("x", {})


def test_404_sur_voir_donne_none() -> None:
    c, _ = client(auth(), reponse(404, {"message": "not found"}))
    assert c.voir("x", "a" * 15) is None


# --- jeton -------------------------------------------------------------------


def test_jeton_renouvele_avant_expiration() -> None:
    """PocketBase renvoie 200 et une liste vide pour un jeton expiré : il faut
    donc renouveler avant l'expiration, pas attendre un 401."""
    c, session = client(auth(exp=1000), liste("a"), auth(exp=5000), liste("b"))
    c.authentifier()
    c._horloge = lambda: 0
    assert c.premier("x", "") == {"id": "a"}
    c._horloge = lambda: 950  # dans la marge de 60 s avant expiration
    assert c.premier("x", "") == {"id": "b"}
    assert [a[1].rsplit("/", 1)[-1] for a in session.appels] == [
        "auth-with-password",
        "records",
        "auth-with-password",
        "records",
    ]


def test_401_reauthentifie_puis_une_seule_nouvelle_tentative() -> None:
    c, session = client(auth(), reponse(401), auth(), liste("a"))
    assert c.premier("x", "") == {"id": "a"}
    assert len(session.appels) == 4
    c2, _ = client(auth(), reponse(401), auth(), reponse(401))
    with pytest.raises(EcritureRefusee):
        c2.premier("x", "")


# --- pagination --------------------------------------------------------------


def test_lister_parcourt_toutes_les_pages() -> None:
    c, session = client(auth(), liste("a", "b"), liste("c", "d"), liste("e"))
    assert [r["id"] for r in c.lister("x")] == ["a", "b", "c", "d", "e"]
    assert len(session.appels) == 4
