"""Adaptateurs PocketBase des dépôts du catalogue.

Les identifiants PocketBase ne sortent pas d'ici : les entités sont désignées
par leur identité métier, et l'adaptateur résout les relations. Les
références sont vérifiées avant toute écriture (ReferenceInconnue).
"""

from __future__ import annotations

import re
from datetime import datetime

from scrapper.catalogue.domain.erreurs import ReferenceInconnue
from scrapper.catalogue.domain.modeles import (
    Categorie,
    Collecte,
    CollecteId,
    Magasin,
    Produit,
    ReleveDePrix,
    StatutCollecte,
    verifier_statut_de_fin,
)
from scrapper.catalogue.infrastructure.pocketbase.client import (
    ClientPocketBase,
    Enregistrement,
    litteral,
)
from scrapper.catalogue.infrastructure.pocketbase.conversions import (
    LIBELLES_MODE,
    LIBELLES_STATUT,
    categorie_depuis_pb,
    collecte_depuis_pb,
    date_vers_pb,
    magasin_depuis_pb,
    produit_depuis_pb,
    relation_developpee,
    releve_depuis_pb,
)
from scrapper.catalogue.infrastructure.pocketbase.erreurs import DonneeInvalide

MAGASINS = "catalog_stores"
CATEGORIES = "catalog_categories"
PRODUITS = "catalog_products"
PRIX = "catalog_prices"
COLLECTES = "catalog_scrape_runs"

ID_POCKETBASE = re.compile(r"[a-z0-9]{15}")
PLUS_RECENT_RELEVE = "-scraped_at,-created"
PLUS_RECENTE_COLLECTE = "-started_at,-created"
NON_TERMINEE = 'ended_at = ""'


class _DepotPocketBase:
    def __init__(self, client: ClientPocketBase) -> None:
        self._client = client

    def _trouver(
        self, collection: str, champ: str, valeur: str
    ) -> Enregistrement | None:
        return self._client.premier(collection, f"{champ} = {litteral(valeur)}")

    def _id(self, collection: str, champ: str, valeur: str, entite: str) -> str:
        """Identifiant PocketBase d'une référence ; ReferenceInconnue si absente."""
        rec = self._trouver(collection, champ, valeur)
        if rec is None:
            raise ReferenceInconnue(entite, valeur)
        return str(rec["id"])

    def _enregistrer(
        self,
        collection: str,
        existant: Enregistrement | None,
        donnees: Enregistrement,
    ) -> None:
        if existant is None:
            self._client.creer(collection, donnees)
        else:
            self._client.modifier(collection, str(existant["id"]), donnees)


class MagasinPocketBase(_DepotPocketBase):
    def get(self, store_id: str) -> Magasin | None:
        rec = self._trouver(MAGASINS, "store_id", store_id)
        return None if rec is None else magasin_depuis_pb(rec)

    def enregistrer(self, magasin: Magasin) -> None:
        donnees: Enregistrement = {
            "store_id": magasin.store_id,
            "name": magasin.nom or "",
            "slug": magasin.slug or "",
            "city": magasin.ville or "",
        }
        existant = self._trouver(MAGASINS, "store_id", magasin.store_id)
        self._enregistrer(MAGASINS, existant, donnees)


class CategoriePocketBase(_DepotPocketBase):
    def get(self, slug: str) -> Categorie | None:
        rec = self._client.premier(
            CATEGORIES, f"slug = {litteral(slug)}", expand="parent"
        )
        return None if rec is None else categorie_depuis_pb(rec)

    def lister(self) -> list[Categorie]:
        recs = self._client.lister(CATEGORIES, tri="slug", expand="parent")
        return [categorie_depuis_pb(r) for r in recs]

    def enregistrer(self, categorie: Categorie) -> None:
        parent = ""
        if categorie.parent:
            parent = self._id(CATEGORIES, "slug", categorie.parent, "catégorie parente")
        donnees: Enregistrement = {
            "slug": categorie.slug,
            "name": categorie.nom or "",
            "parent": parent,
        }
        existant = self._trouver(CATEGORIES, "slug", categorie.slug)
        self._enregistrer(CATEGORIES, existant, donnees)


class ProduitPocketBase(_DepotPocketBase):
    def get(self, product_id: str) -> Produit | None:
        filtre = f"product_id = {litteral(product_id)}"
        rec = self._client.premier(PRODUITS, filtre, expand="category")
        return None if rec is None else produit_depuis_pb(rec)

    def lister_par_categorie(self, slug: str) -> list[Produit]:
        recs = self._client.lister(
            PRODUITS,
            f"category.slug = {litteral(slug)}",
            tri="product_id",
            expand="category",
        )
        return [produit_depuis_pb(r) for r in recs]

    def enregistrer(self, produit: Produit) -> None:
        """Conserve la première vue d'origine ; met à jour tout le reste."""
        categorie = self._id(CATEGORIES, "slug", produit.categorie, "catégorie")
        existant = self._trouver(PRODUITS, "product_id", produit.product_id)
        donnees: Enregistrement = {
            "product_id": produit.product_id,
            "category": categorie,
            "ean": produit.ean or "",
            "name": produit.nom or "",
            "brand": produit.marque or "",
            "image_url": produit.url_image or "",
            "unit_label": LIBELLES_MODE[produit.mode_de_prix]
            if produit.mode_de_prix
            else "",
            "last_seen": date_vers_pb(produit.derniere_vue),
        }
        if existant is None or not existant.get("first_seen"):
            donnees["first_seen"] = date_vers_pb(produit.premiere_vue)
        self._enregistrer(PRODUITS, existant, donnees)

    def compter(self) -> int:
        return self._client.compter(PRODUITS)


class PrixPocketBase(_DepotPocketBase):
    def ajouter(self, releve: ReleveDePrix) -> None:
        produit = self._id(PRODUITS, "product_id", releve.product_id, "produit")
        magasin = self._id(MAGASINS, "store_id", releve.store_id, "magasin")
        if releve.collecte is not None and not _collecte_existe(
            self._client, releve.collecte
        ):
            raise ReferenceInconnue("collecte", releve.collecte)
        self._client.creer(
            PRIX,
            {
                "product": produit,
                "store": magasin,
                "price": float(releve.prix),
                "promo": releve.promo or "",
                "available": releve.disponible,
                "scraped_at": date_vers_pb(releve.date),
                "run": releve.collecte or "",
                "source_ref": releve.source_ref or "",
            },
        )

    def _filtre(self, product_id: str, store_id: str) -> str | None:
        """Filtre sur les identifiants PocketBase (index product, store, scraped_at)."""
        produit = self._trouver(PRODUITS, "product_id", product_id)
        magasin = self._trouver(MAGASINS, "store_id", store_id)
        if produit is None or magasin is None:
            return None
        return (
            f"product = {litteral(produit['id'])} && store = {litteral(magasin['id'])}"
        )

    def dernier(self, product_id: str, store_id: str) -> ReleveDePrix | None:
        filtre = self._filtre(product_id, store_id)
        rec = (
            None
            if filtre is None
            else self._client.premier(PRIX, filtre, PLUS_RECENT_RELEVE)
        )
        return None if rec is None else releve_depuis_pb(rec, product_id, store_id)

    def dernier_tous_magasins(self, product_id: str) -> ReleveDePrix | None:
        rec = self._client.premier(
            PRIX,
            f"product.product_id = {litteral(product_id)}",
            PLUS_RECENT_RELEVE,
            expand="store",
        )
        if rec is None:
            return None
        magasin = relation_developpee(rec, "store")
        if magasin is None:
            raise DonneeInvalide("store", rec.get("store"), "magasin absent")
        return releve_depuis_pb(rec, product_id, str(magasin["store_id"]))

    def historique(self, product_id: str, store_id: str) -> list[ReleveDePrix]:
        filtre = self._filtre(product_id, store_id)
        if filtre is None:
            return []
        recs = self._client.lister(PRIX, filtre, PLUS_RECENT_RELEVE)
        return [releve_depuis_pb(r, product_id, store_id) for r in recs]

    def references_source(self, store_id: str) -> set[str]:
        magasin = self._trouver(MAGASINS, "store_id", store_id)
        if magasin is None:
            return set()
        filtre = f'store = {litteral(magasin["id"])} && source_ref != ""'
        return {str(r["source_ref"]) for r in self._client.lister(PRIX, filtre)}


def _collecte_existe(client: ClientPocketBase, id: str) -> bool:
    return bool(ID_POCKETBASE.fullmatch(id)) and client.voir(COLLECTES, id) is not None


class CollectePocketBase(_DepotPocketBase):
    def _verifier(self, id: CollecteId) -> None:
        if not _collecte_existe(self._client, id):
            raise ReferenceInconnue("collecte", id)

    def demarrer(self, store_id: str, debut: datetime) -> CollecteId:
        magasin = self._id(MAGASINS, "store_id", store_id, "magasin")
        rec = self._client.creer(
            COLLECTES, {"store": magasin, "started_at": date_vers_pb(debut)}
        )
        return CollecteId(str(rec["id"]))

    def terminer(
        self,
        id: CollecteId,
        fin: datetime,
        pages: int,
        nb_produits: int,
        statut: StatutCollecte,
    ) -> None:
        verifier_statut_de_fin(statut)
        self._verifier(id)
        self._client.modifier(
            COLLECTES,
            id,
            {
                "ended_at": date_vers_pb(fin),
                "pages": pages,
                "products_count": nb_produits,
                "status": LIBELLES_STATUT[statut],
            },
        )

    def abandonner(self, id: CollecteId, fin: datetime) -> None:
        self._verifier(id)
        statut = LIBELLES_STATUT[StatutCollecte.ERREUR]
        self._client.modifier(
            COLLECTES, id, {"ended_at": date_vers_pb(fin), "status": statut}
        )

    def non_terminees(self) -> list[Collecte]:
        recs = self._client.lister(
            COLLECTES, NON_TERMINEE, PLUS_RECENTE_COLLECTE, "store"
        )
        return [collecte_depuis_pb(r) for r in recs]

    def derniere_terminee(self) -> Collecte | None:
        rec = self._client.premier(
            COLLECTES, 'ended_at != ""', "-ended_at,-created", "store"
        )
        return None if rec is None else collecte_depuis_pb(rec)

    def en_cours(self) -> Collecte | None:
        rec = self._client.premier(
            COLLECTES, NON_TERMINEE, PLUS_RECENTE_COLLECTE, "store"
        )
        return None if rec is None else collecte_depuis_pb(rec)

    def recentes(self, limite: int) -> list[Collecte]:
        if limite <= 0:
            return []
        recs = self._client.page(
            COLLECTES, limite, tri=PLUS_RECENTE_COLLECTE, expand="store"
        )
        return [collecte_depuis_pb(r) for r in recs]
