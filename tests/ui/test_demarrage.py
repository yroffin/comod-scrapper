"""Démarrage de l'interface : connexion PocketBase (docs/specs/ui.md).

Aucun PocketBase réel : variable absente, port fermé, jeton factice ou
connexion simulée.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from nicegui import ui

from scrapper import main
from scrapper.catalogue.infrastructure.pocketbase.config import (
    VAR_JETON,
    VAR_URL,
    ConfigPocketBase,
)
from scrapper.catalogue.infrastructure.pocketbase.erreurs import JetonRefuse
from tests.catalogue.fakes import (
    CategoriesEnMemoire,
    MagasinsEnMemoire,
    PrixEnMemoire,
    ProduitsEnMemoire,
)
from tests.catalogue.jetons import jeton_factice

JETON_TEST = jeton_factice()
URL_FERMEE = "http://127.0.0.1:9"  # port discard : connexion refusée


@pytest.fixture
def ui_run_interdit(monkeypatch: pytest.MonkeyPatch) -> None:
    def echec(*_: object, **__: object) -> None:
        pytest.fail("NiceGUI ne doit pas être lancé")

    monkeypatch.setattr(ui, "run", echec)


@pytest.fixture
def env_complet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR_URL, URL_FERMEE)
    monkeypatch.setenv(VAR_JETON, JETON_TEST)


def _demarrer_en_echec(capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as sortie:
        main.demarrer(dev=False)
    assert sortie.value.code == main.CODE_ECHEC_CONNEXION
    erreur = capsys.readouterr().err
    assert JETON_TEST not in erreur
    return erreur


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_variable_manquante(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(VAR_JETON)
    assert VAR_JETON in _demarrer_en_echec(capsys)


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_jeton_refuse(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuser(_: ConfigPocketBase) -> None:
        raise JetonRefuse("jeton PocketBase refusé (HTTP 401)")

    monkeypatch.setattr(main, "connecter", refuser)
    assert "jeton refusé" in _demarrer_en_echec(capsys)


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_jeton_expire(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    jeton = jeton_factice(exp=time.time() - 60)
    monkeypatch.setenv(VAR_JETON, jeton)
    erreur = _demarrer_en_echec(capsys)
    assert "jeton PocketBase expiré le" in erreur
    assert jeton not in erreur


@pytest.mark.usefixtures("ui_run_interdit", "env_complet")
def test_serveur_injoignable(capsys: pytest.CaptureFixture[str]) -> None:
    assert URL_FERMEE in _demarrer_en_echec(capsys)


@pytest.mark.usefixtures("env_complet")
def test_jeton_qui_expire_bientot_avertit_et_demarre(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    expiration = datetime.now(timezone.utc) + timedelta(days=3)

    def connecter(_: ConfigPocketBase) -> SimpleNamespace:
        return SimpleNamespace(
            categories=CategoriesEnMemoire(),
            produits=ProduitsEnMemoire(),
            prix=PrixEnMemoire(),
            magasins=MagasinsEnMemoire(),
            expiration_jeton=expiration,
        )

    lancements: list[bool] = []
    monkeypatch.setattr(main, "connecter", connecter)
    monkeypatch.setattr(main, "enregistrer_pages", lambda *_: None)
    monkeypatch.setattr(ui, "run", lambda **_: lancements.append(True))
    main.demarrer(dev=False)
    assert lancements == [True]
    erreur = capsys.readouterr().err
    assert f"le jeton PocketBase expire le {expiration:%Y-%m-%d %H:%M} UTC" in erreur


@pytest.mark.usefixtures("env_complet")
def test_jeton_lointain_sans_avertissement(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    expiration = datetime.now(timezone.utc) + timedelta(days=30)

    def connecter(_: ConfigPocketBase) -> SimpleNamespace:
        return SimpleNamespace(
            categories=CategoriesEnMemoire(),
            produits=ProduitsEnMemoire(),
            prix=PrixEnMemoire(),
            magasins=MagasinsEnMemoire(),
            expiration_jeton=expiration,
        )

    monkeypatch.setattr(main, "connecter", connecter)
    monkeypatch.setattr(main, "enregistrer_pages", lambda *_: None)
    monkeypatch.setattr(ui, "run", lambda **_: None)
    main.demarrer(dev=False)
    assert "expire" not in capsys.readouterr().err
