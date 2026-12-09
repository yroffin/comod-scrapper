#!/usr/bin/env python3
"""
Liste les produits d'un drive Coursesu (Super U) avec nom, prix et disponibilité.

Spec : docs/specs/scrapper.md

Fonctionnement :
  1. GET /<slug-magasin>          -> le serveur fixe le magasin dans la session
     (cookies). Sans cette étape, les pages rayon n'affichent aucun prix.
  2. GET /c/<rayon>?page=N        -> page HTML de 18 produits
     (li.grid-tile dans #search-result-items). Le total est dans
     p.plp-products-count (« 3 761 produits »).
  Le prix est dans l'attribut data-item-price, l'EAN dans data-item-ean.

Limites volontaires :
  - Seules des URL autorisées par robots.txt sont appelées (/c/... et ?page=).
    Les endpoints /on/demandware.store/..., /recherche, ?q=, ?start=, ?format=
    sont interdits par robots.txt : ce script ne les utilise pas.
  - Les mentions légales du site interdisent l'extraction de leur base de
    données et toute reproduction à des fins autres que privées : usage
    personnel uniquement, faible volume (pause entre requêtes, pages limitées).
  - Aucune protection anti-bot n'est contournée : si Cloudflare bloque
    (HTTP 403), le script s'arrête.

Usage :
  pip install -r requirements.txt
  python coursesu_produits.py --magasin <slug> --rayons
  python coursesu_produits.py --magasin <slug> epicerie-sucree
  python coursesu_produits.py --magasin <slug> epicerie-sucree --pages 3 --csv sucre.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from dataclasses import asdict, dataclass

import requests
from bs4 import BeautifulSoup

BASE = "https://www.coursesu.com"
MAGASIN_SLUG = "drive-superu-foo"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
PAUSE_S = 0.5          # pause minimale entre deux requêtes (spec : ≥ 500 ms)
TIMEOUT_S = 30         # délai par requête
PAGES_MAX = 20         # garde-fou par rayon
PAR_PAGE = 18          # produits par page rayon


@dataclass
class Produit:
    id: str
    ean: str | None
    nom: str
    prix: float | None
    prix_unite: str | None
    promo: str | None
    disponible: bool
    url: str


class Bloque(RuntimeError):
    pass


class Coursesu:
    def __init__(self, magasin_slug: str = MAGASIN_SLUG, pause: float = PAUSE_S):
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": UA,
            "Accept-Language": "fr-FR,fr;q=0.9",
            "Accept": "text/html,application/xhtml+xml",
        })
        self.pause = pause
        self.magasin_slug = magasin_slug
        self._dernier = float("-inf")
        self.store_id: str | None = None
        self.nom_magasin: str | None = None
        self.nom_rayon: str | None = None

    def _get(self, path: str) -> str:
        attente = self.pause - (time.monotonic() - self._dernier)
        if attente > 0:
            time.sleep(attente)
        try:
            r = self.s.get(BASE + path, timeout=TIMEOUT_S)
        finally:
            self._dernier = time.monotonic()
        if r.status_code == 403 or "cf-error-details" in r.text[:20000]:
            raise Bloque(f"Accès refusé par Cloudflare sur {path} (HTTP {r.status_code}).")
        r.raise_for_status()
        return r.text

    def choisir_magasin(self) -> str:
        """Ouvre la page du drive pour fixer le magasin dans la session."""
        html = self._get("/" + self.magasin_slug)
        m = re.search(r"storeID=(\d+)", html)
        soup = BeautifulSoup(html, "html.parser")
        titre = soup.title.get_text(strip=True) if soup.title else ""
        self.store_id = m.group(1) if m else None
        self.nom_magasin = titre.split(" - ")[0].replace("Drive ", "Super U ", 1).strip()
        return f"{self.nom_magasin} (storeID {self.store_id or '?'})"

    def rayons(self) -> list[tuple[str, str]]:
        return parse_rayons(self._get("/" + self.magasin_slug))

    def page_rayon(self, rayon: str, page: int = 1) -> tuple[list[Produit], int | None]:
        path = f"/c/{rayon}" + (f"?page={page}" if page > 1 else "")
        html = self._get(path)
        if page == 1:
            h1 = BeautifulSoup(html, "html.parser").select_one("h1")
            self.nom_rayon = h1.get_text(" ", strip=True) if h1 else None
        return parse_page(html)

    def produits(self, rayon: str, pages: int = 1):
        total_pages = None
        for p in range(1, min(pages, PAGES_MAX) + 1):
            prods, total = self.page_rayon(rayon, p)
            if total and total_pages is None:
                total_pages = -(-total // PAR_PAGE)
                print(f"# {rayon} : {total} produits ({total_pages} pages)", file=sys.stderr)
            if not prods:
                break
            yield from prods
            if total_pages and p >= total_pages:
                break


def _prix(txt: str | None) -> float | None:
    if not txt:
        return None
    try:
        return float(txt.replace(",", "."))
    except ValueError:
        return None


def parse_rayons(html: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    vus, out = set(), []
    for a in soup.select('a[href*="/c/"]'):
        m = re.search(r"/c/([a-z0-9-]+)$", a.get("href", ""))
        if m and m.group(1) not in vus:
            vus.add(m.group(1))
            out.append((m.group(1), a.get_text(" ", strip=True)))
    return out


def parse_page(html: str) -> tuple[list[Produit], int | None]:
    soup = BeautifulSoup(html, "html.parser")
    total = None
    c = soup.select_one("p.plp-products-count")
    if c:
        chiffres = re.sub(r"\D", "", c.get_text())
        total = int(chiffres) if chiffres else None

    out = []
    for li in soup.select("#search-result-items li.grid-tile"):
        tile = li.select_one(".product-tile") or li
        nom_el = li.select_one(".name-link") or li.select_one(".product-name")
        lien = li.select_one("a.product-tile-link")
        prix_el = li.select_one("[data-item-price]")
        unite = li.select_one(".product-pricing .unit-info") or li.select_one(".unit-info")
        promo = li.select_one(".promotion-tooltip-first") or li.select_one(".promotion-block-info")
        bag = li.select_one(".product-button__bag")
        href = lien.get("href", "") if lien else ""
        m = re.search(r"/(\d+)\.html", href)
        pid = li.get("data-product-id") or tile.get("data-itemid") or (m.group(1) if m else "")
        out.append(Produit(
            id=pid,
            ean=tile.get("data-item-ean"),
            nom=nom_el.get_text(" ", strip=True) if nom_el else "",
            prix=_prix(prix_el.get("data-item-price")) if prix_el else None,
            prix_unite=unite.get_text(" ", strip=True) if unite else None,
            promo=promo.get_text(" ", strip=True) if promo else None,
            disponible=bool(bag) and not bag.has_attr("disabled"),
            url=(BASE + href) if href.startswith("/") else href,
        ))
    return out, total


def ligne_texte(p: Produit) -> str:
    prix = f"{p.prix:.2f} €" if p.prix is not None else "?"
    dispo = "dispo" if p.disponible else "indispo"
    extra = f"  [{p.promo}]" if p.promo else ""
    return f"{p.id}\t{prix:>9}\t{dispo}\t{p.nom}  ({p.prix_unite or ''}){extra}"


def main(argv: list[str] | None = None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("rayon", nargs="?", help="slug du rayon, ex. epicerie-sucree")
    ap.add_argument("--rayons", action="store_true", help="lister les rayons")
    ap.add_argument("--pages", type=int, default=1, help=f"pages de {PAR_PAGE} produits (max {PAGES_MAX})")
    ap.add_argument("--magasin", default=MAGASIN_SLUG, help="slug de la page drive")
    ap.add_argument("--csv", help="écrire en CSV dans ce fichier")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    ap.add_argument("--produit", help="ne garder que ce produit (id), ex. 5043016")
    a = ap.parse_args(argv)

    cu = Coursesu(a.magasin)
    try:
        print("# Magasin :", cu.choisir_magasin(), file=sys.stderr)
        if a.rayons or not a.rayon:
            for slug, nom in cu.rayons():
                print(f"{slug}\t{nom}")
            return
        prods = list(cu.produits(a.rayon, a.pages))
    except Bloque as e:
        sys.exit(f"Bloqué : {e} Le site refuse ce client ; ce script ne contourne pas la protection.")

    if a.produit:
        prods = [p for p in prods if p.id == a.produit]
    if prods and all(p.prix is None for p in prods):
        print("# Attention : aucun prix, le magasin n'a pas été pris en compte.", file=sys.stderr)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(asdict(prods[0]).keys()) if prods else ["id"])
            w.writeheader()
            w.writerows(asdict(p) for p in prods)
        print(f"# {len(prods)} produits écrits dans {a.csv}", file=sys.stderr)
    elif a.json:
        print(json.dumps([asdict(p) for p in prods], ensure_ascii=False, indent=2))
    else:
        for p in prods:
            print(ligne_texte(p))


if __name__ == "__main__":
    main()
