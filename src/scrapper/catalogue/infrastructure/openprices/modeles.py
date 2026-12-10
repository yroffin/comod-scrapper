"""Réponses de l'API Open Prices (v1) lues avec Pydantic, puis converties
vers les types de la source du domaine. Champs inconnus ignorés."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from scrapper.catalogue.domain.source import LieuSource, PrixSource, ProduitSource


class _Modele(BaseModel):
    model_config = ConfigDict(extra="ignore")


class LieuApi(_Modele):
    id: int
    osm_name: str | None = None
    osm_address_city: str | None = None
    osm_brand: str | None = None
    price_count: int | None = 0

    def vers_domaine(self) -> LieuSource:
        return LieuSource(
            id=str(self.id),
            nom=self.osm_name or None,
            ville=self.osm_address_city or None,
            marque=self.osm_brand or None,
            nb_prix=self.price_count or 0,
        )


class ProduitApi(_Modele):
    product_name: str | None = None
    brands: str | None = None
    image_url: str | None = None
    categories_tags: list[str] | None = None

    def vers_domaine(self) -> ProduitSource:
        return ProduitSource(
            nom=self.product_name or None,
            marque=self.brands or None,
            url_image=self.image_url or None,
            categories=tuple(t for t in self.categories_tags or [] if t),
        )


class PrixApi(_Modele):
    id: int
    type: str
    product_code: str | None = None
    product_name: str | None = None
    price: Decimal | None = None
    currency: str | None = None
    jour: dt.date = Field(alias="date")
    price_is_discounted: bool | None = False
    price_without_discount: Decimal | None = None
    discount_type: str | None = None
    duplicate_of: int | None = None
    product: ProduitApi | None = None

    def vers_domaine(self) -> PrixSource:
        return PrixSource(
            id=str(self.id),
            type=self.type,
            code=self.product_code or None,
            prix=self.price,
            devise=self.currency,
            jour=self.jour,
            nom=self.product_name or None,
            en_remise=bool(self.price_is_discounted),
            prix_sans_remise=self.price_without_discount,
            type_remise=self.discount_type or None,
            doublon_de=None if self.duplicate_of is None else str(self.duplicate_of),
            produit=None if self.product is None else self.product.vers_domaine(),
        )


class PageApi(_Modele):
    items: list[dict[str, object]]
    page: int
    pages: int
