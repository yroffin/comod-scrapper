"""Arborescence des catégories (docs/specs/catalogue.md)."""

from __future__ import annotations

from scrapper.catalogue.domain.arborescence import (
    NoeudCategorie,
    construire_arborescence,
    trouver,
)
from scrapper.catalogue.domain.modeles import Categorie


def _slugs(noeuds: list[NoeudCategorie] | tuple[NoeudCategorie, ...]) -> list[str]:
    return [n.categorie.slug for n in noeuds]


def test_un_enfant_est_range_sous_son_parent() -> None:
    (a,) = construire_arborescence([Categorie("b", parent="a"), Categorie("a")])
    assert a.categorie.slug == "a"
    assert _slugs(a.enfants) == ["b"]


def test_un_parent_absent_place_la_categorie_a_la_racine() -> None:
    arbre = construire_arborescence([Categorie("b", parent="inconnu")])
    assert _slugs(arbre) == ["b"]


def test_sans_nom_le_libelle_est_le_slug() -> None:
    (noeud,) = construire_arborescence([Categorie("fruits-legumes")])
    assert noeud.libelle == "fruits-legumes"
    (noeud,) = construire_arborescence([Categorie("fl", nom="Fruits")])
    assert noeud.libelle == "Fruits"


def test_tri_sans_casse_ni_accents() -> None:
    arbre = construire_arborescence(
        [
            Categorie("e", nom="épicerie"),
            Categorie("b", nom="Boissons"),
            Categorie("c", nom="Crèmerie"),
        ]
    )
    assert [n.libelle for n in arbre] == ["Boissons", "Crèmerie", "épicerie"]


def test_les_soeurs_sont_triees_a_chaque_niveau() -> None:
    (a,) = construire_arborescence(
        [Categorie("a"), Categorie("z", parent="a"), Categorie("m", parent="a")]
    )
    assert _slugs(a.enfants) == ["m", "z"]


def test_descendants_en_profondeur_avec_niveau() -> None:
    (a,) = construire_arborescence(
        [
            Categorie("a"),
            Categorie("b", parent="a"),
            Categorie("c", parent="b"),
            Categorie("d", parent="a"),
        ]
    )
    assert [(niveau, n.categorie.slug) for niveau, n in a.descendants()] == [
        (1, "b"),
        (2, "c"),
        (1, "d"),
    ]
    assert a.nb_descendants == 3


def test_une_boucle_de_parents_ne_perd_aucune_categorie() -> None:
    arbre = construire_arborescence(
        [Categorie("a", parent="b"), Categorie("b", parent="a")]
    )
    tous = [n.categorie.slug for r in arbre for _, n in [(0, r), *r.descendants()]]
    assert sorted(tous) == ["a", "b"]


def test_trouver_un_noeud_a_tout_niveau_et_son_sous_arbre() -> None:
    arbre = construire_arborescence(
        [Categorie("a"), Categorie("b", parent="a"), Categorie("c", parent="b")]
    )
    b = trouver(arbre, "b")
    assert b is not None
    assert [c.slug for c in b.sous_arbre()] == ["b", "c"]
    assert trouver(arbre, "inconnu") is None
