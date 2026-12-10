"""Critères d'acceptation de la page produits (docs/specs/ui.md).

Les cellules sont rendues par le navigateur (gabarit Vue) : on vérifie les
lignes du tableau, pas le texte affiché.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from nicegui import ui
from nicegui.testing import User

from scrapper.catalogue.domain.modeles import (
    Categorie,
    Magasin,
    ModeDePrix,
    Produit,
    ReleveDePrix,
)
from scrapper.catalogue.infrastructure.ui.produits import (
    AUCUN_PRODUIT,
    MARQUEUR_RETOUR,
    MARQUEUR_TABLEAU,
    RETOUR,
    SANS_PRIX,
    categorie_inconnue,
    format_date,
)
from scrapper.ui.infrastructure.ui.entete import marqueur_menu
from tests.catalogue.fakes import T0
from tests.conftest import CatalogueUi


def releve(
    product_id: str, prix: str, store_id: str = "s1", minutes: int = 0
) -> ReleveDePrix:
    return ReleveDePrix(
        product_id, store_id, Decimal(prix), T0 + timedelta(minutes=minutes)
    )


async def lignes(user: User) -> list[dict[str, object]]:
    (tableau,) = user.find(marker=MARQUEUR_TABLEAU).elements
    assert isinstance(tableau, ui.table)
    return tableau.rows


async def test_produits_de_la_categorie_et_de_ses_sous_categories(
    user: User, catalogue_ui: CatalogueUi
) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a", nom="Alimentation"))
    catalogue_ui.categories.enregistrer(Categorie("b", nom="Boissons", parent="a"))
    catalogue_ui.produits.enregistrer(Produit("p1", "b", nom="Jus"))
    catalogue_ui.produits.enregistrer(Produit("p2", "a", nom="Beurre"))
    await user.open("/catalogue/a")
    await user.should_see("Alimentation")
    await user.should_see("2 produits")
    rows = await lignes(user)
    assert [r["libelle"] for r in rows] == ["Beurre", "Jus"]
    assert [r["categorie"] for r in rows] == ["Alimentation", "Boissons"]


async def test_format_du_prix_selon_le_mode(
    user: User, catalogue_ui: CatalogueUi
) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a"))
    catalogue_ui.produits.enregistrer(
        Produit("p1", "a", nom="A", mode_de_prix=ModeDePrix.A_LA_PIECE)
    )
    catalogue_ui.produits.enregistrer(
        Produit("p2", "a", nom="B", mode_de_prix=ModeDePrix.AU_KILO)
    )
    catalogue_ui.prix.ajouter(releve("p1", "2.49"))
    catalogue_ui.prix.ajouter(releve("p2", "12.9"))
    await user.open("/catalogue/a")
    await user.should_see("2 produits")
    rows = await lignes(user)
    assert [r["prix_affiche"] for r in rows] == ["2,49 €", "12,90 €/kg"]
    assert [r["prix"] for r in rows] == [2.49, 12.9]


async def test_le_releve_le_plus_recent_est_affiche(
    user: User, catalogue_ui: CatalogueUi
) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a"))
    catalogue_ui.magasins.enregistrer(Magasin("s2", nom="Super U 2"))
    catalogue_ui.produits.enregistrer(Produit("p1", "a"))
    catalogue_ui.prix.ajouter(releve("p1", "1.50", "s1", minutes=0))
    catalogue_ui.prix.ajouter(
        ReleveDePrix(
            "p1",
            "s2",
            Decimal("1.70"),
            T0 + timedelta(minutes=10),
            promo="-34 %",
            disponible=True,
        )
    )
    await user.open("/catalogue/a")
    await user.should_see("1 produit")
    (ligne,) = await lignes(user)
    assert ligne["prix_affiche"] == "1,70 €"
    assert ligne["magasin"] == "Super U 2"
    assert ligne["promo"] == "-34 %"
    assert ligne["disponibilite"] == "disponible"
    assert ligne["date_affichee"] == format_date(T0 + timedelta(minutes=10))


async def test_produit_sans_releve(user: User, catalogue_ui: CatalogueUi) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a"))
    catalogue_ui.produits.enregistrer(Produit("p1", "a"))
    await user.open("/catalogue/a")
    await user.should_see("1 produit")
    (ligne,) = await lignes(user)
    assert ligne["prix_affiche"] == SANS_PRIX
    assert ligne["magasin"] == ""
    assert ligne["date_affichee"] == ""


async def test_categorie_sans_produit(user: User, catalogue_ui: CatalogueUi) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a"))
    await user.open("/catalogue/a")
    await user.should_see(AUCUN_PRODUIT)
    await user.should_not_see(marker=MARQUEUR_TABLEAU)


async def test_categorie_inconnue(user: User, catalogue_ui: CatalogueUi) -> None:
    await user.open("/catalogue/inconnue")
    await user.should_see(categorie_inconnue("inconnue"))
    await user.should_see(kind=ui.link, content=RETOUR)
    await user.should_not_see(marker=MARQUEUR_TABLEAU)


async def test_le_menu_catalogue_est_mis_en_evidence(
    user: User, catalogue_ui: CatalogueUi
) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a"))
    await user.open("/catalogue/a")
    (lien,) = user.find(marker=marqueur_menu("/catalogue")).elements
    assert lien.props.get("aria-current") == "page"


async def test_le_lien_retour_ouvre_le_catalogue(
    user: User, catalogue_ui: CatalogueUi
) -> None:
    catalogue_ui.categories.enregistrer(Categorie("a"))
    await user.open("/catalogue/a")
    user.find(marker=MARQUEUR_RETOUR).click()
    await user.should_see("Catégories")


def test_format_date_en_heure_de_paris() -> None:
    assert format_date(T0) == "10/12/2026 09:00"  # 08:00 UTC, heure d'hiver
