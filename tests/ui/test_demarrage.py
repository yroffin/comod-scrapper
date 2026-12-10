"""Démarrage de l'interface : connexion PocketBase (docs/specs/ui.md).

Aucun PocketBase réel : variables absentes, port fermé, ou connexion simulée.
"""

from __future__ import annotations

import pytest
from nicegui import ui

from scrapper import main
from scrapper.catalogue.infrastructure.pocketbase.config import (
    VAR_IDENTITE,
    VAR_MOT_DE_PASSE,
    VAR_URL,
    ConfigPocketBase,
)
from scrapper.catalogue.infrastructure.pocketbase.erreurs import (
    AuthentificationRefusee,
)

MOT_DE_PASSE_TEST = "valeur-de-test"  # noqa: S105 - factice, aucun serveur réel
URL_FERMEE = "http://127.0.0.1:9"  # port discard : connexion refusée


@pytest.fixture
def ui_run_interdit(monkeypatch: pytest.MonkeyPatch) -> None:
    def echec(*_: object, **__: object) -> None:
        pytest.fail("NiceGUI ne doit pas être lancé")

    monkeypatch.setattr(ui, "run", echec)


@pytest.fixture
def env_complet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR_URL, URL_FERMEE)
    monkeypatch.setenv(VAR_IDENTITE, "bot")
    monkeypatch.setenv(VAR_MOT_DE_PASSE, MOT_DE_PASSE_TEST)


def _demarrer_en_echec(capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as sortie:
        main.demarrer(dev=False)
    assert sortie.value.code == main.CODE_ECHEC_CONNEXION
    erreur = capsys.readouterr().err
    assert MOT_DE_PASSE_TEST not in erreur
    return erreur


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_variable_manquante(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(VAR_URL)
    assert VAR_URL in _demarrer_en_echec(capsys)


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_identifiants_refuses(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuser(config: ConfigPocketBase) -> None:
        raise AuthentificationRefusee(
            f"Authentification PocketBase refusée pour {config.identite!r}"
        )

    monkeypatch.setattr(main, "connecter", refuser)
    assert "identifiants refusés" in _demarrer_en_echec(capsys)


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_serveur_injoignable(capsys: pytest.CaptureFixture[str]) -> None:
    assert URL_FERMEE in _demarrer_en_echec(capsys)
