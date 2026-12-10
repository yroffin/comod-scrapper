"""Commande scrapper-import : arguments, mode liste, code de sortie."""

from __future__ import annotations

import io

import pytest

from scrapper.catalogue.domain.source import BilanImport, Motif
from scrapper.catalogue.infrastructure import cli
from tests.catalogue.test_importer_prix import SourceFactice


def test_magasin_obligatoire_hors_liste() -> None:
    with pytest.raises(SystemExit):
        cli.analyser([])


def test_options() -> None:
    args = cli.analyser(
        ["--magasin", "11", "--magasin", "77", "--depuis", "2026-09-01"]
    )
    assert args.magasin == ["11", "77"]
    assert str(args.depuis) == "2026-09-01"


def test_lister_n_ecrit_pas_dans_pocketbase(monkeypatch: pytest.MonkeyPatch) -> None:
    def interdit() -> None:
        raise AssertionError("PocketBase ne doit pas être appelé")

    monkeypatch.setattr(cli, "connecter_depuis_environnement", interdit)
    monkeypatch.setattr(cli, "OpenPricesHttp", SourceFactice)
    sortie = io.StringIO()
    monkeypatch.setattr("sys.stdout", sortie)
    assert cli.main(["--lister-magasins", "--ville", "Gren"]) == 0
    assert sortie.getvalue() == "11\tSuper U\tGrenoble\t3\n"


def test_bilan_affiche_les_motifs() -> None:
    bilan = BilanImport("11", "Super U", pages=1, importes=2)
    bilan.ignorer(Motif.DEVISE)
    err = io.StringIO()
    cli.afficher_bilan(bilan, err)
    assert "2 prix importés" in err.getvalue()
    assert "autre devise 1" in err.getvalue()


def test_bilan_en_erreur() -> None:
    err = io.StringIO()
    cli.afficher_bilan(BilanImport("999", erreur="lieu 999 inconnu"), err)
    assert "ERREUR" in err.getvalue()
