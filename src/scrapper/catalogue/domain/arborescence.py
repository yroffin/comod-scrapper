"""Arborescence des catégories pour l'affichage (docs/specs/catalogue.md).

Chaque catégorie est rangée sous son parent ; une catégorie sans parent, ou
dont le parent est absent de la liste, est à la racine. À chaque niveau, les
catégories sont triées sur leur libellé, sans tenir compte de la casse ni
des accents.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from scrapper.catalogue.domain.modeles import Categorie


def libelle(categorie: Categorie) -> str:
    """Nom de la catégorie ; à défaut, son slug."""
    return categorie.nom or categorie.slug


def cle_de_tri(texte: str) -> str:
    """Texte sans accents et sans casse : « Épicerie » et « epicerie » sont égaux."""
    decompose = unicodedata.normalize("NFKD", texte)
    sans_accents = "".join(c for c in decompose if not unicodedata.combining(c))
    return sans_accents.casefold()


@dataclass(frozen=True)
class NoeudCategorie:
    categorie: Categorie
    enfants: tuple[NoeudCategorie, ...] = ()

    @property
    def libelle(self) -> str:
        return libelle(self.categorie)

    def descendants(self) -> Iterator[tuple[int, NoeudCategorie]]:
        """(niveau, nœud) de tous les descendants, en profondeur, dans l'ordre
        d'affichage ; les enfants directs sont au niveau 1."""
        for enfant in self.enfants:
            yield 1, enfant
            for niveau, petit_enfant in enfant.descendants():
                yield niveau + 1, petit_enfant

    @property
    def nb_descendants(self) -> int:
        return sum(1 for _ in self.descendants())

    def sous_arbre(self) -> Iterator[Categorie]:
        """La catégorie du nœud puis tous ses descendants."""
        yield self.categorie
        for _, d in self.descendants():
            yield d.categorie


def trouver(arborescence: Iterable[NoeudCategorie], slug: str) -> NoeudCategorie | None:
    """Le nœud de la catégorie `slug`, à n'importe quel niveau ; None si absent."""
    for racine in arborescence:
        if racine.categorie.slug == slug:
            return racine
        for _, d in racine.descendants():
            if d.categorie.slug == slug:
                return d
    return None


def _trier(categories: Iterable[Categorie]) -> list[Categorie]:
    return sorted(categories, key=lambda c: (cle_de_tri(libelle(c)), c.slug))


def construire_arborescence(categories: Iterable[Categorie]) -> list[NoeudCategorie]:
    """Racines triées de l'arborescence ; aucune catégorie n'est perdue.

    Une boucle de parents (A parent de B, B parent de A) n'a pas de racine :
    la première catégorie de la boucle non encore placée devient une racine.
    """
    par_slug = {c.slug: c for c in categories}
    enfants: dict[str, list[Categorie]] = {}
    for c in par_slug.values():
        if c.parent is not None and c.parent in par_slug:
            enfants.setdefault(c.parent, []).append(c)
    places: set[str] = set()

    def noeud(categorie: Categorie) -> NoeudCategorie:
        places.add(categorie.slug)
        fils = [f for f in enfants.get(categorie.slug, []) if f.slug not in places]
        return NoeudCategorie(categorie, tuple(noeud(f) for f in _trier(fils)))

    racines = [
        c for c in par_slug.values() if c.parent is None or c.parent not in par_slug
    ]
    arbre = [noeud(c) for c in _trier(racines)]
    for c in _trier(par_slug.values()):
        if c.slug not in places:
            arbre.append(noeud(c))
    return sorted(arbre, key=lambda n: (cle_de_tri(n.libelle), n.categorie.slug))
