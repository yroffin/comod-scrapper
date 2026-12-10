"""Scénarios de non-régression : arguments de la commande et pages servies.

Les pages sont synthétiques mais reprennent la structure HTML de coursesu.com
décrite dans docs/specs/scrapper.md. Les sorties de référence (golden/) ont été
produites par l'ancien script scrapper/coursesu_produits.py.
"""

from __future__ import annotations

from dataclasses import dataclass

from tests.browse.harnais import Route

NBSP = " "


@dataclass(frozen=True)
class Scenario:
    nom: str
    argv: list[str]
    routes: dict[str, Route]


def magasin(titre: str | None = "Drive Super U Test - Courses en ligne") -> str:
    entete = f"<title>{titre}</title>" if titre is not None else ""
    return (
        f"<html><head>{entete}</head><body>"
        '<script>var url = "/x?storeID=4242&amp;y=1";'
        ' var autre = "storeID=9999";</script>'
        '<nav><a href="/c/epicerie-sucree">Épicerie sucrée</a>'
        '<a href="https://www.coursesu.com/c/boissons">'
        " Boissons <span>&amp; jus</span></a>"
        '<a href="/c/epicerie-sucree">Doublon</a>'
        '<a href="/c/frais?page=2">Frais page 2</a>'
        '<a href="/c/surgeles/">Surgelés</a>'
        '<a href="/c/bebe-2">Bébé</a>'
        '<a href="/autre">Autre</a></nav></body></html>'
    )


def tuile(i: int) -> str:
    """Une tuile produit ; `i` fait varier toutes les sources de chaque champ."""
    variante = i % 6
    attrs_li = f' data-product-id="{5043000 + i}"' if variante in (0, 3) else ""
    attrs_tile = f' data-itemid="{7000 + i}"' if variante == 1 else ""
    if variante != 2:
        attrs_tile += f' data-item-ean="32{i:011d}"'
    href = {
        0: f"/p/produit-{i}/{8000 + i}.html",
        1: f"https://www.coursesu.com/p/produit-{i}/{8000 + i}.html",
        2: f"/p/produit-{i}/{5043000 + i}.html",
        3: "",
        4: "/p/sans-identifiant",
        5: f"/p/produit-{i}/{8000 + i}.html",
    }[variante]
    lien = f'<a class="product-tile-link" href="{href}">voir</a>' if href else ""
    nom = {
        0: f'<a class="name-link"> Biscuits « n°{i} », chocolat </a>',
        1: f'<div class="product-name">Confiture "fraise", {i} <b>bio</b></div>',
        2: f'<a class="name-link">Café moulu {i}</a>'
        '<div class="product-name">ignoré</div>',
        3: "",
        4: f'<div class="product-name">Thé vert {i}</div>',
        5: f'<a class="name-link">Sucre {i}kg</a>',
    }[variante]
    prix = {
        0: f'<span data-item-price="{i},49"></span>',
        1: f'<span data-item-price="{i}.5"></span>',
        2: "",
        3: '<span data-item-price="n/a"></span>',
        4: f'<span data-item-price="{i}"></span><span data-item-price="99,99"></span>',
        5: '<span data-item-price=""></span>',
    }[variante]
    unite = {
        0: '<div class="product-pricing">'
        '<span class="unit-info">2,49 € / kg</span></div>'
        '<span class="unit-info">ignoré</span>',
        1: '<span class="unit-info">1,10 € / L</span>',
        4: '<div class="product-pricing">'
        '<span class="unit-info"> 12 € / kg </span></div>',
    }.get(variante, "")
    promo = {
        0: '<div class="promotion-tooltip-first">-34 % <b>immédiat</b></div>'
        '<div class="promotion-block-info">ignoré</div>',
        2: '<div class="promotion-block-info">2ème à -50%</div>',
    }.get(variante, "")
    bouton = {
        0: '<button class="product-button__bag">Ajouter</button>',
        1: '<button class="product-button__bag" disabled>Indisponible</button>',
        2: '<button class="product-button__bag" disabled="disabled"></button>',
        4: '<button class="product-button__bag"></button>',
        5: '<button class="product-button__bag">+</button>',
    }.get(variante, "")
    contenu = lien + nom + prix + unite + promo + bouton
    if variante == 5:  # pas de .product-tile : la tuile est le li lui-même
        return (
            f'<li class="grid-tile" data-item-ean="ean-li-{i}"{attrs_li}>{contenu}</li>'
        )
    return (
        f'<li class="grid-tile"{attrs_li}>'
        f'<div class="product-tile"{attrs_tile}>{contenu}</div></li>'
    )


def tuile_sans_prix(i: int) -> str:
    return (
        f'<li class="grid-tile" data-product-id="{i}"><div class="product-tile">'
        f'<a class="name-link">Produit {i}</a></div></li>'
    )


def page(tuiles: list[str], total: str | None, titre: str = "Épicerie sucrée") -> str:
    compteur = f'<p class="plp-products-count">{total}</p>' if total is not None else ""
    hors_liste = '<li class="grid-tile"><a class="name-link">hors liste</a></li>'
    return (
        f"<html><body><h1> {titre} <small>rayon</small></h1>{compteur}"
        f"<ul>{hors_liste}</ul>"
        f'<ul id="search-result-items">{"".join(tuiles)}</ul></body></html>'
    )


def rayon_40(chemin: str = "/c/epicerie-sucree") -> dict[str, Route]:
    """40 produits : 18 + 18 + 4 sur trois pages."""
    total = f"40{NBSP}produits"
    return {
        chemin: page([tuile(i) for i in range(18)], total),
        f"{chemin}?page=2": page([tuile(i) for i in range(18, 36)], total),
        f"{chemin}?page=3": page([tuile(i) for i in range(36, 40)], total),
    }


def avec_magasin(
    routes: dict[str, Route], slug: str = "drive-superu-saintaubindaubigne"
) -> dict[str, Route]:
    return {f"/{slug}": magasin(), **routes}


def _long() -> dict[str, Route]:
    routes: dict[str, Route] = {}
    for p in range(1, 26):
        chemin = "/c/long" + (f"?page={p}" if p > 1 else "")
        routes[chemin] = page([tuile(p * 100 + i) for i in range(18)], "3 761 produits")
    return routes


def _sans_compteur() -> dict[str, Route]:
    return {
        "/c/sans-compteur": page([tuile(i) for i in range(18)], None),
        "/c/sans-compteur?page=2": page([tuile(i) for i in range(18, 23)], None),
        "/c/sans-compteur?page=3": page([], None),
        "/c/sans-compteur?page=4": page([tuile(99)], None),
    }


CF = (
    '<html><body><div id="cf-error-details">'
    "Sorry, you have been blocked</div></body></html>"
)

SCENARIOS: list[Scenario] = [
    Scenario("rayons", ["--rayons"], avec_magasin({})),
    Scenario("sans_argument", [], avec_magasin({})),
    Scenario(
        "rayon_et_option_rayons", ["epicerie-sucree", "--rayons"], avec_magasin({})
    ),
    Scenario(
        "autre_magasin",
        ["--magasin", "drive-autre"],
        {"/drive-autre": magasin("Drive Autre U - Drive - Super U")},
    ),
    Scenario("magasin_sans_titre", ["--magasin", "nu"], {"/nu": magasin(None)}),
    Scenario("texte_une_page", ["epicerie-sucree"], avec_magasin(rayon_40())),
    Scenario(
        "texte_toutes_pages",
        ["epicerie-sucree", "--pages", "5"],
        avec_magasin(rayon_40()),
    ),
    Scenario(
        "json", ["epicerie-sucree", "--pages", "2", "--json"], avec_magasin(rayon_40())
    ),
    Scenario(
        "csv",
        ["epicerie-sucree", "--pages", "3", "--csv", "out.csv"],
        avec_magasin(rayon_40()),
    ),
    Scenario(
        "csv_prioritaire_sur_json",
        ["epicerie-sucree", "--json", "--csv", "out.csv"],
        avec_magasin(rayon_40()),
    ),
    Scenario(
        "csv_vide",
        ["epicerie-sucree", "--produit", "inexistant", "--csv", "out.csv"],
        avec_magasin(rayon_40()),
    ),
    Scenario(
        "produit",
        ["epicerie-sucree", "--pages", "3", "--produit", "5043020"],
        avec_magasin(rayon_40()),
    ),
    Scenario(
        "produit_sans_prix",
        ["epicerie-sucree", "--produit", "5043003"],
        avec_magasin(rayon_40()),
    ),
    Scenario(
        "aucun_prix",
        ["sans-prix"],
        avec_magasin(
            {"/c/sans-prix": page([tuile_sans_prix(i) for i in range(3)], "3")}
        ),
    ),
    Scenario(
        "rayon_vide",
        ["vide", "--json"],
        avec_magasin({"/c/vide": page([], "0 produit")}),
    ),
    Scenario(
        "sans_compteur",
        ["sans-compteur", "--pages", "5"],
        avec_magasin(_sans_compteur()),
    ),
    Scenario("plafond_20_pages", ["long", "--pages", "25"], avec_magasin(_long())),
    Scenario(
        "pages_zero", ["epicerie-sucree", "--pages", "0"], avec_magasin(rayon_40())
    ),
    Scenario(
        "magasin_403",
        ["--rayons"],
        {"/drive-superu-saintaubindaubigne": (403, "Forbidden")},
    ),
    Scenario(
        "magasin_cloudflare",
        ["epicerie-sucree"],
        {"/drive-superu-saintaubindaubigne": (200, CF)},
    ),
    Scenario(
        "page2_403",
        ["epicerie-sucree", "--pages", "3"],
        avec_magasin({**rayon_40(), "/c/epicerie-sucree?page=2": (403, "")}),
    ),
    Scenario(
        "page1_cloudflare_503",
        ["epicerie-sucree"],
        avec_magasin({"/c/epicerie-sucree": (503, CF)}),
    ),
    Scenario(
        "page1_erreur_500",
        ["epicerie-sucree"],
        avec_magasin({"/c/epicerie-sucree": (500, "erreur")}),
    ),
    Scenario("magasin_410", [], {"/drive-superu-saintaubindaubigne": (410, "Gone")}),
    Scenario("rayon_404", ["inconnu"], avec_magasin({})),
    Scenario("aide", ["--help"], {}),
    Scenario("pages_invalide", ["epicerie-sucree", "--pages", "abc"], {}),
    Scenario("option_inconnue", ["--inconnue"], {}),
]
