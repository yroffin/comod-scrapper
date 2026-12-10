"""Cas d'usage ImporterPrix et ListerLieux (docs/specs/catalogue.md,
« Import Open Prices »)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from scrapper.catalogue.application.demarrer_collecte import DemarrerCollecte
from scrapper.catalogue.domain.modeles import (
    CollecteId,
    Produit,
    StatutCollecte,
)
from scrapper.catalogue.domain.ports import (
    CategorieRepository,
    CollecteRepository,
    Horloge,
    MagasinRepository,
    PrixRepository,
    ProduitRepository,
)
from scrapper.catalogue.domain.source import (
    NON_CLASSE,
    BilanImport,
    LieuSource,
    Motif,
    PrixSource,
    SourceDePrix,
    SourceIndisponible,
    categories_du_produit,
    magasin_depuis_lieu,
    motif_exclusion,
    produit_depuis_prix,
    releve_depuis_prix,
)


@dataclass(frozen=True)
class DepotsCatalogue:
    magasins: MagasinRepository
    categories: CategorieRepository
    produits: ProduitRepository
    prix: PrixRepository
    collectes: CollecteRepository


class ListerLieux:
    def __init__(self, source: SourceDePrix) -> None:
        self._source = source

    def __call__(self, marque: str, ville: str | None = None) -> list[LieuSource]:
        return self._source.lieux(marque, ville)


class _Import:
    """État d'un import de magasin : caches et bilan."""

    def __init__(
        self,
        importer: ImporterPrix,
        bilan: BilanImport,
        collecte: CollecteId,
    ) -> None:
        self.d = importer
        self.bilan = bilan
        self.collecte = collecte
        self.categories = {c.slug for c in importer.categories.lister()}
        self.references = importer.prix.references_source(bilan.store_id)
        self.produits: dict[str, Produit] = {}

    def categorie(self, prix: PrixSource) -> str:
        chaine = categories_du_produit(prix.produit)
        for categorie in chaine:
            if categorie.slug not in self.categories:
                self.d.categories.enregistrer(categorie)
                self.categories.add(categorie.slug)
                self.bilan.categories_creees += 1
        return chaine[-1].slug

    def produit(self, prix: PrixSource) -> str:
        code = prix.code or ""
        existant = self.produits.get(code) or self.d.produits.get(code)
        a_classer = existant is None or (
            existant.categorie == NON_CLASSE.slug
            and prix.produit is not None
            and bool(prix.produit.categories)
        )
        categorie = (
            self.categorie(prix) if a_classer or not existant else (existant.categorie)
        )
        produit = produit_depuis_prix(prix, categorie, existant)
        if produit != existant:
            self.d.produits.enregistrer(produit)
            if existant is None:
                self.bilan.produits_crees += 1
        self.produits[code] = produit
        return code

    def prix(self, prix: PrixSource) -> None:
        motif = motif_exclusion(prix)
        if motif is None and prix.id in self.references:
            motif = Motif.DEJA_PRESENT
        if motif is not None:
            self.bilan.ignorer(motif)
            return
        self.produit(prix)
        self.d.prix.ajouter(
            releve_depuis_prix(prix, self.bilan.store_id, self.collecte)
        )
        self.references.add(prix.id)
        self.bilan.importes += 1


class ImporterPrix:
    """Importe les prix d'un lieu de la source dans le catalogue.

    Lieu inconnu : aucune écriture, bilan en erreur. Sinon le magasin est
    enregistré, une collecte démarre, chaque prix retenu donne ses
    catégories, son produit et un relevé ; la collecte se termine OK, ou
    ERREUR si la source échoue (les relevés déjà ajoutés restent).
    """

    def __init__(
        self, source: SourceDePrix, depots: DepotsCatalogue, horloge: Horloge
    ) -> None:
        self.source = source
        self.magasins = depots.magasins
        self.categories = depots.categories
        self.produits = depots.produits
        self.prix = depots.prix
        self.collectes = depots.collectes
        self.horloge = horloge

    def __call__(self, lieu_id: str, depuis: date | None = None) -> BilanImport:
        bilan = BilanImport(lieu_id)
        try:
            lieu = self.source.lieu(lieu_id)
        except SourceIndisponible as e:
            bilan.erreur = str(e)
            return bilan
        if lieu is None:
            bilan.erreur = f"lieu {lieu_id} inconnu de la source"
            return bilan
        bilan.nom = lieu.nom
        self.magasins.enregistrer(magasin_depuis_lieu(lieu))
        collecte = DemarrerCollecte(self.collectes, self.magasins, self.horloge)(
            lieu_id
        )
        statut = StatutCollecte.ERREUR
        try:
            etat = _Import(self, bilan, collecte)
            for page in self.source.pages_de_prix(lieu_id, depuis):
                bilan.pages += 1
                for prix in page:
                    etat.prix(prix)
            statut = StatutCollecte.OK
        except SourceIndisponible as e:
            bilan.erreur = str(e)
        finally:
            self.collectes.terminer(
                collecte,
                self.horloge.maintenant(),
                bilan.pages,
                bilan.importes,
                statut,
            )
        return bilan
