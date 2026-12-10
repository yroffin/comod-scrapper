"""Cas d'usage ListerProduitsDeCategorie (docs/specs/catalogue.md)."""

from __future__ import annotations

from scrapper.catalogue.domain.arborescence import construire_arborescence, trouver
from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import Magasin
from scrapper.catalogue.domain.ports import (
    CategorieRepository,
    MagasinRepository,
    PrixRepository,
    ProduitRepository,
)
from scrapper.catalogue.domain.produits import (
    ProduitAvecPrix,
    ProduitsDeCategorie,
    trier_produits,
)


class ListerProduitsDeCategorie:
    """Produits d'une catégorie et de ses descendants, avec leur dernier prix
    tous magasins confondus."""

    def __init__(
        self,
        categories: CategorieRepository,
        produits: ProduitRepository,
        prix: PrixRepository,
        magasins: MagasinRepository,
    ) -> None:
        self._categories = categories
        self._produits = produits
        self._prix = prix
        self._magasins = magasins

    def __call__(self, slug: str) -> ProduitsDeCategorie:
        noeud = trouver(construire_arborescence(self._categories.lister()), slug)
        if noeud is None:
            raise ReferenceInconnue("catégorie", slug)
        magasins: dict[str, Magasin | None] = {}
        resultat: list[ProduitAvecPrix] = []
        for categorie in noeud.sous_arbre():
            for produit in self._produits.lister_par_categorie(categorie.slug):
                releve = self._prix.dernier_tous_magasins(produit.product_id)
                magasin = None
                if releve is not None:
                    if releve.store_id not in magasins:
                        magasins[releve.store_id] = self._magasins.get(releve.store_id)
                    magasin = magasins[releve.store_id]
                resultat.append(ProduitAvecPrix(produit, categorie, releve, magasin))
        return ProduitsDeCategorie(
            noeud.categorie, noeud.libelle, trier_produits(resultat)
        )
