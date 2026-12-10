"""Conversions enregistrement PocketBase ↔ domaine.

Particularités de PocketBase (0.23 à 0.40) prises en compte :
- texte, date, select et relation vides valent "" (jamais null) → None ;
- nombre vide vaut 0 ; bool vide vaut false ;
- dates au format « 2026-12-10 10:00:00.123Z », précision milliseconde ;
- relation à valeur unique renvoyée comme chaîne (liste tolérée si ≤ 1).
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from scrapper.catalogue.domain.modeles import (
    CENTIME,
    Categorie,
    Collecte,
    CollecteId,
    Magasin,
    ModeDePrix,
    Produit,
    ReleveDePrix,
    StatutCollecte,
)
from scrapper.catalogue.infrastructure.pocketbase.client import Enregistrement
from scrapper.catalogue.infrastructure.pocketbase.erreurs import DonneeInvalide

MODES_DE_PRIX = {
    "à la pièce": ModeDePrix.A_LA_PIECE,
    "prix au kilo": ModeDePrix.AU_KILO,
}
LIBELLES_MODE = {mode: libelle for libelle, mode in MODES_DE_PRIX.items()}
STATUTS = {
    "ok": StatutCollecte.OK,
    "bloqué": StatutCollecte.BLOQUE,
    "erreur": StatutCollecte.ERREUR,
}
LIBELLES_STATUT = {statut: libelle for libelle, statut in STATUTS.items()}


# --- valeurs ---------------------------------------------------------------


def texte(rec: Enregistrement, champ: str) -> str | None:
    valeur = rec.get(champ, "")
    if valeur in ("", None):
        return None
    if not isinstance(valeur, str):
        raise DonneeInvalide(champ, valeur, "texte attendu")
    return valeur


def date_depuis_pb(rec: Enregistrement, champ: str) -> datetime | None:
    valeur = texte(rec, champ)
    if valeur is None:
        return None
    try:
        return datetime.fromisoformat(valeur.replace("Z", "+00:00")).astimezone(
            timezone.utc
        )
    except ValueError as e:
        raise DonneeInvalide(champ, valeur, "date illisible") from e


def tronquer_ms(d: datetime) -> datetime:
    return d.replace(microsecond=d.microsecond // 1000 * 1000)


def date_vers_pb(d: datetime | None) -> str:
    if d is None:
        return ""
    d = tronquer_ms(d.astimezone(timezone.utc))
    return f"{d:%Y-%m-%d %H:%M:%S}.{d.microsecond // 1000:03d}Z"


def relation(rec: Enregistrement, champ: str) -> str | None:
    """Identifiant de la relation à valeur unique, ou None."""
    valeur = rec.get(champ, "")
    if isinstance(valeur, list):
        if len(valeur) > 1:
            raise DonneeInvalide(
                champ, valeur, "plusieurs valeurs pour une relation unique"
            )
        valeur = valeur[0] if valeur else ""
    if not isinstance(valeur, str):
        raise DonneeInvalide(champ, valeur, "identifiant attendu")
    return valeur or None


def relation_developpee(rec: Enregistrement, champ: str) -> Enregistrement | None:
    """Enregistrement lié (paramètre expand) ; None si la relation est vide."""
    if relation(rec, champ) is None:
        return None
    lie = rec.get("expand", {}).get(champ)
    if isinstance(lie, list):
        lie = lie[0] if len(lie) == 1 else None
    if not isinstance(lie, dict):
        raise DonneeInvalide(champ, rec.get(champ), "relation non développée")
    return lie


def slug_lie(rec: Enregistrement, champ: str) -> str | None:
    lie = relation_developpee(rec, champ)
    return None if lie is None else texte(lie, "slug")


def select(rec: Enregistrement, champ: str, valeurs: dict[str, Any]) -> Any:
    valeur = rec.get(champ, "")
    if valeur in ("", None):
        return None
    if not isinstance(valeur, str) or valeur not in valeurs:
        raise DonneeInvalide(champ, valeur)
    return valeurs[valeur]


def prix_depuis_pb(rec: Enregistrement, champ: str = "price") -> Decimal:
    valeur = rec.get(champ)
    if isinstance(valeur, bool) or not isinstance(valeur, int | float):
        raise DonneeInvalide(champ, valeur, "nombre attendu")
    try:
        return Decimal(str(valeur)).quantize(CENTIME, rounding=ROUND_HALF_UP)
    except InvalidOperation as e:
        raise DonneeInvalide(champ, valeur, "nombre invalide") from e


def entier(rec: Enregistrement, champ: str) -> int:
    valeur = rec.get(champ, 0)
    if (
        isinstance(valeur, bool)
        or not isinstance(valeur, int | float)
        or valeur != int(valeur)
    ):
        raise DonneeInvalide(champ, valeur, "entier attendu")
    return int(valeur)


# --- entités ---------------------------------------------------------------


def magasin_depuis_pb(rec: Enregistrement) -> Magasin:
    return Magasin(
        store_id=str(rec["store_id"]),
        nom=texte(rec, "name"),
        slug=texte(rec, "slug"),
        ville=texte(rec, "city"),
    )


def categorie_depuis_pb(rec: Enregistrement) -> Categorie:
    return Categorie(
        slug=str(rec["slug"]), nom=texte(rec, "name"), parent=slug_lie(rec, "parent")
    )


def produit_depuis_pb(rec: Enregistrement) -> Produit:
    categorie = slug_lie(rec, "category")
    if categorie is None:
        raise DonneeInvalide("category", rec.get("category"), "catégorie absente")
    return Produit(
        product_id=str(rec["product_id"]),
        categorie=categorie,
        ean=texte(rec, "ean"),
        nom=texte(rec, "name"),
        marque=texte(rec, "brand"),
        url_image=texte(rec, "image_url"),
        mode_de_prix=select(rec, "unit_label", MODES_DE_PRIX),
        premiere_vue=date_depuis_pb(rec, "first_seen"),
        derniere_vue=date_depuis_pb(rec, "last_seen"),
    )


def releve_depuis_pb(
    rec: Enregistrement, product_id: str, store_id: str
) -> ReleveDePrix:
    date = date_depuis_pb(rec, "scraped_at")
    if date is None:
        raise DonneeInvalide("scraped_at", "", "date absente")
    run = relation(rec, "run")
    available = rec.get("available", False)
    if not isinstance(available, bool):
        raise DonneeInvalide("available", available, "booléen attendu")
    return ReleveDePrix(
        product_id=product_id,
        store_id=store_id,
        prix=prix_depuis_pb(rec),
        date=date,
        promo=texte(rec, "promo"),
        disponible=available,
        collecte=None if run is None else CollecteId(run),
        source_ref=texte(rec, "source_ref"),
    )


def _statut(rec: Enregistrement, fin: datetime | None) -> StatutCollecte:
    """EN_COURS tant que ended_at est vide ; sinon le statut est obligatoire."""
    if fin is None:
        return StatutCollecte.EN_COURS
    statut: StatutCollecte | None = select(rec, "status", STATUTS)
    if statut is None:
        raise DonneeInvalide(
            "status", rec.get("status"), "statut absent sur une collecte terminée"
        )
    return statut


def collecte_depuis_pb(rec: Enregistrement) -> Collecte:
    """Compteurs : PocketBase stocke 0 pour « vide ». Ils sont None pour une
    collecte en cours, et pour une collecte ERREUR dont les deux compteurs
    valent 0 (collecte abandonnée, option A de la spec)."""
    debut = date_depuis_pb(rec, "started_at")
    magasin = relation_developpee(rec, "store")
    if debut is None or magasin is None:
        raise DonneeInvalide(
            "started_at/store", rec.get("id"), "champ obligatoire absent"
        )
    fin = date_depuis_pb(rec, "ended_at")
    statut = _statut(rec, fin)
    pages, nb = entier(rec, "pages"), entier(rec, "products_count")
    vides = statut is StatutCollecte.EN_COURS or (
        statut is StatutCollecte.ERREUR and pages == 0 and nb == 0
    )
    return Collecte(
        id=CollecteId(str(rec["id"])),
        magasin=str(magasin["store_id"]),
        debut=debut,
        fin=fin,
        pages=None if vides else pages,
        nb_produits=None if vides else nb,
        statut=statut,
    )
