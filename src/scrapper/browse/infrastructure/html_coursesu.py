"""Lecture des pages HTML de coursesu.com (structure décrite dans la spec)."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from scrapper.browse.domain.modeles import Magasin, PageRayon, Produit, Rayon

BASE = "https://www.coursesu.com"


def _attr(tag: Tag | None, nom: str) -> str | None:
    if tag is None:
        return None
    valeur = tag.get(nom)
    return valeur if isinstance(valeur, str) else None


def _texte(tag: Tag | None) -> str | None:
    return tag.get_text(" ", strip=True) if tag is not None else None


def _premier(racine: Tag, *selecteurs: str) -> Tag | None:
    for s in selecteurs:
        el = racine.select_one(s)
        if el is not None:
            return el
    return None


def _prix(txt: str | None) -> float | None:
    if not txt:
        return None
    try:
        return float(txt.replace(",", "."))
    except ValueError:
        return None


def parse_magasin(html: str, slug: str) -> Magasin:
    m = re.search(r"storeID=(\d+)", html)
    soup = BeautifulSoup(html, "html.parser")
    titre = soup.title.get_text(strip=True) if soup.title else ""
    nom = titre.split(" - ")[0].replace("Drive ", "Super U ", 1).strip()
    return Magasin(slug=slug, store_id=m.group(1) if m else None, nom=nom)


def parse_rayons(html: str) -> list[Rayon]:
    soup = BeautifulSoup(html, "html.parser")
    vus: set[str] = set()
    out: list[Rayon] = []
    for a in soup.select('a[href*="/c/"]'):
        m = re.search(r"/c/([a-z0-9-]+)$", _attr(a, "href") or "")
        if m and m.group(1) not in vus:
            vus.add(m.group(1))
            out.append(Rayon(m.group(1), a.get_text(" ", strip=True)))
    return out


def parse_produit(li: Tag) -> Produit:
    tile = li.select_one(".product-tile") or li
    href = _attr(li.select_one("a.product-tile-link"), "href") or ""
    m = re.search(r"/(\d+)\.html", href)
    pid = (
        _attr(li, "data-product-id")
        or _attr(tile, "data-itemid")
        or (m.group(1) if m else "")
    )
    bag = li.select_one(".product-button__bag")
    return Produit(
        id=pid,
        ean=_attr(tile, "data-item-ean"),
        nom=_texte(_premier(li, ".name-link", ".product-name")) or "",
        prix=_prix(_attr(li.select_one("[data-item-price]"), "data-item-price")),
        prix_unite=_texte(_premier(li, ".product-pricing .unit-info", ".unit-info")),
        promo=_texte(_premier(li, ".promotion-tooltip-first", ".promotion-block-info")),
        disponible=bag is not None and not bag.has_attr("disabled"),
        url=(BASE + href) if href.startswith("/") else href,
    )


def parse_page(html: str, avec_libelle: bool = False) -> PageRayon:
    soup = BeautifulSoup(html, "html.parser")
    total = None
    compteur = soup.select_one("p.plp-products-count")
    if compteur is not None:
        chiffres = re.sub(r"\D", "", compteur.get_text())
        total = int(chiffres) if chiffres else None
    produits = [
        parse_produit(li) for li in soup.select("#search-result-items li.grid-tile")
    ]
    libelle = _texte(soup.select_one("h1")) if avec_libelle else None
    return PageRayon(produits, total, libelle)
