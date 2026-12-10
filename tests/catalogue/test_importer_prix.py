"""Cas d'usage ImporterPrix, avec une source factice et des dépôts en mémoire."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from scrapper.catalogue.application.importer_prix import (
    DepotsCatalogue,
    ImporterPrix,
    ListerLieux,
)
from scrapper.catalogue.domain.modeles import Categorie, StatutCollecte
from scrapper.catalogue.domain.source import (
    BilanImport,
    LieuSource,
    Motif,
    PrixSource,
    ProduitSource,
    SourceIndisponible,
)
from tests.catalogue.fakes import (
    CategoriesEnMemoire,
    CollectesEnMemoire,
    HorlogeFixe,
    MagasinsEnMemoire,
    PrixEnMemoire,
    ProduitsEnMemoire,
)

LIEU = LieuSource("11", "Super U", "Grenoble", "Super U", 3)


def prix(id: str, code: str | None = "111", **champs: object) -> PrixSource:
    base = PrixSource(
        id=id,
        type="PRODUCT",
        code=code,
        prix=Decimal("1.50"),
        devise="EUR",
        jour=date(2026, 9, 1),
        produit=ProduitSource(nom="Biscuits", categories=("en:snacks", "en:biscuits")),
    )
    return replace(base, **champs)  # type: ignore[arg-type]


@dataclass
class SourceFactice:
    lieux_connus: dict[str, LieuSource] = field(default_factory=lambda: {"11": LIEU})
    pages: list[list[PrixSource]] = field(default_factory=list)
    panne_apres: int | None = None  # SourceIndisponible après N pages
    depuis_recu: list[date | None] = field(default_factory=list)

    def lieu(self, id: str) -> LieuSource | None:
        return self.lieux_connus.get(id)

    def lieux(self, marque: str, ville: str | None = None) -> list[LieuSource]:
        return [
            lieu
            for lieu in self.lieux_connus.values()
            if lieu.marque == marque and (not ville or ville in (lieu.ville or ""))
        ]

    def pages_de_prix(
        self, lieu_id: str, depuis: date | None = None
    ) -> Iterator[list[PrixSource]]:
        self.depuis_recu.append(depuis)
        for i, page in enumerate(self.pages):
            if self.panne_apres is not None and i >= self.panne_apres:
                raise SourceIndisponible("panne")
            yield page


@dataclass
class Monde:
    source: SourceFactice
    magasins: MagasinsEnMemoire
    categories: CategoriesEnMemoire
    produits: ProduitsEnMemoire
    prix: PrixEnMemoire
    collectes: CollectesEnMemoire

    def importer(self, lieu: str = "11", depuis: date | None = None) -> BilanImport:
        depots = DepotsCatalogue(
            self.magasins, self.categories, self.produits, self.prix, self.collectes
        )
        return ImporterPrix(self.source, depots, HorlogeFixe())(lieu, depuis)


def monde(*pages: list[PrixSource]) -> Monde:
    magasins = MagasinsEnMemoire()
    return Monde(
        SourceFactice(pages=list(pages)),
        magasins,
        CategoriesEnMemoire(),
        ProduitsEnMemoire(),
        PrixEnMemoire(),
        CollectesEnMemoire(magasins),
    )


def test_import_cree_magasin_categories_produit_et_releves() -> None:
    m = monde([prix("1"), prix("2", jour=date(2026, 9, 5))])
    bilan = m.importer()
    assert m.magasins.magasins["11"].nom == "Super U"
    assert m.categories.categories["en:biscuits"].parent == "en:snacks"
    produit = m.produits.produits["111"]
    assert produit.categorie == "en:biscuits"
    assert produit.derniere_vue is not None
    assert produit.derniere_vue.day == 5
    assert [r.source_ref for r in m.prix.releves] == ["1", "2"]
    assert {r.store_id for r in m.prix.releves} == {"11"}
    assert (bilan.importes, bilan.produits_crees, bilan.categories_creees) == (
        2,
        1,
        2,
    )
    (collecte,) = m.collectes.collectes.values()
    assert (collecte.magasin, collecte.statut) == ("11", StatutCollecte.OK)
    assert (collecte.pages, collecte.nb_produits) == (1, 2)


def test_reimport_sans_doublon() -> None:
    m = monde([prix("1"), prix("2")])
    m.importer()
    bilan = m.importer()
    assert len(m.prix.releves) == 2
    assert bilan.importes == 0
    assert bilan.ignores == {Motif.DEJA_PRESENT: 2}


def test_prix_exclus_comptes_par_motif() -> None:
    m = monde(
        [
            prix("1", type="CATEGORY", code=None),
            prix("2", devise="CHF"),
            prix("3", prix=Decimal("0")),
            prix("4", doublon_de="1"),
            prix("5"),
        ]
    )
    bilan = m.importer()
    assert [r.source_ref for r in m.prix.releves] == ["5"]
    assert bilan.ignores == {
        Motif.SANS_CODE_BARRES: 1,
        Motif.DEVISE: 1,
        Motif.PRIX_INVALIDE: 1,
        Motif.DOUBLON_SOURCE: 1,
    }


def test_produit_sans_categorie_non_classe_puis_classe() -> None:
    m = monde([prix("1", produit=ProduitSource()), prix("2")])
    m.importer()
    assert m.produits.produits["111"].categorie == "en:biscuits"
    assert "non-classe" in m.categories.categories


def test_categorie_existante_garde_son_parent() -> None:
    m = monde([prix("1")])
    m.categories.enregistrer(Categorie("autre-parent"))
    m.categories.enregistrer(Categorie("en:biscuits", None, "autre-parent"))
    m.importer()
    assert m.categories.categories["en:biscuits"].parent == "autre-parent"


def test_lieu_inconnu_aucune_ecriture() -> None:
    m = monde([prix("1")])
    bilan = m.importer("999")
    assert bilan.erreur is not None
    assert not m.magasins.magasins
    assert not m.collectes.collectes


def test_panne_source_collecte_en_erreur_releves_conserves() -> None:
    m = monde([prix("1")], [prix("2")])
    m.source.panne_apres = 1
    bilan = m.importer()
    assert bilan.erreur is not None
    assert [r.source_ref for r in m.prix.releves] == ["1"]
    (collecte,) = m.collectes.collectes.values()
    assert collecte.statut is StatutCollecte.ERREUR


def test_depuis_transmis_a_la_source() -> None:
    m = monde()
    m.importer(depuis=date(2026, 9, 1))
    assert m.source.depuis_recu == [date(2026, 9, 1)]


def test_lister_lieux_par_marque_et_ville() -> None:
    source = SourceFactice()
    assert ListerLieux(source)("Super U", "Gren") == [LIEU]
    assert ListerLieux(source)("Super U", "Rennes") == []
