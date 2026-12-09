"""Tests des critères d'acceptation de docs/specs/scrapper.md (hors ligne)."""
import re

import pytest

import coursesu_produits as cp


def tuile(contenu: str, attrs: str = "") -> str:
    return f'<li class="grid-tile" {attrs}><div class="product-tile">{contenu}</div></li>'


def page(*tuiles: str, total: str | None = None) -> str:
    compteur = f'<p class="plp-products-count">{total}</p>' if total else ""
    return f'<h1>Rayon</h1>{compteur}<ul id="search-result-items">{"".join(tuiles)}</ul>'


class FausseReponse:
    def __init__(self, text: str, status_code: int = 200):
        self.text = text
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FausseSession:
    """Remplace requests.Session : enregistre les URL et rejoue des pages."""

    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.urls: list[str] = []

    def get(self, url, timeout=None):
        self.urls.append(url)
        return FausseReponse(self.pages.get(url, page()))


class FausseHorloge:
    """time.monotonic / time.sleep simulés : le test ne dort pas."""

    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += s


@pytest.fixture
def horloge(monkeypatch):
    h = FausseHorloge()
    monkeypatch.setattr(cp.time, "monotonic", h.monotonic)
    monkeypatch.setattr(cp.time, "sleep", h.sleep)
    return h


def client(pages: dict[str, str]) -> cp.Coursesu:
    cu = cp.Coursesu("drive-test")
    cu.s = FausseSession({cp.BASE + k: v for k, v in pages.items()})
    return cu


# --- Extraction -------------------------------------------------------------

def test_prix_avec_virgule():
    prods, _ = cp.parse_page(page(tuile('<span data-item-price="2,49"></span>')))
    assert prods[0].prix == 2.49


def test_prix_absent_ou_invalide_donne_none():
    prods, _ = cp.parse_page(page(
        tuile(""),
        tuile('<span data-item-price="n/a"></span>'),
    ))
    assert [p.prix for p in prods] == [None, None]


@pytest.mark.parametrize("bouton, attendu", [
    ("", False),
    ('<button class="product-button__bag" disabled></button>', False),
    ('<button class="product-button__bag"></button>', True),
])
def test_disponibilite(bouton, attendu):
    prods, _ = cp.parse_page(page(tuile(bouton)))
    assert prods[0].disponible is attendu


def test_total_produits_avec_separateur_de_milliers():
    for espace in (" ", " ", " "):
        _, total = cp.parse_page(page(total=f"3{espace}761 produits"))
        assert total == 3761


# --- Réseau -----------------------------------------------------------------

def test_pause_entre_deux_requetes(horloge):
    instants = []
    cu = client({"/drive-test": "<title>Drive Test - x</title>"})
    get = cu.s.get

    def get_horodate(url, timeout=None):
        instants.append(horloge.t)
        return get(url, timeout)

    cu.s.get = get_horodate
    cu._get("/drive-test")
    cu._get("/drive-test")
    cu._get("/c/r")
    assert len(instants) == 3
    for avant, apres in zip(instants, instants[1:]):
        assert apres - avant >= cp.PAUSE_S


def test_rayons_sans_doublon(horloge):
    html = ('<a href="/c/epicerie">Épicerie</a>'
            '<a href="https://www.coursesu.com/c/epicerie">Épicerie</a>'
            '<a href="/c/boissons">Boissons</a>'
            '<a href="/c/boissons?page=2">Boissons p2</a>')
    cu = client({"/drive-test": html})
    slugs = [s for s, _ in cu.rayons()]
    assert slugs == ["epicerie", "boissons"]


INTERDITS = re.compile(r"/on/demandware\.store/|/recherche|[?&](q|start|format)=")


def test_aucune_url_interdite_par_robots(horloge):
    produit = tuile('<span data-item-price="1"></span>')
    cu = client({
        "/drive-test": '<title>Drive Test - x</title><a href="/c/r">R</a>',
        "/c/r": page(*[produit] * 18, total="40 produits"),
        "/c/r?page=2": page(*[produit] * 18),
        "/c/r?page=3": page(*[produit] * 4),
    })
    cu.choisir_magasin()
    cu.rayons()
    prods = list(cu.produits("r", pages=cp.PAGES_MAX))
    assert len(prods) == 40
    assert len(cu.s.urls) == 5
    for url in cu.s.urls:
        assert url.startswith(cp.BASE + "/")
        assert not INTERDITS.search(url), url


def test_blocage_cloudflare(horloge):
    cu = client({})
    cu.s.get = lambda url, timeout=None: FausseReponse("", 403)
    with pytest.raises(cp.Bloque):
        cu.choisir_magasin()
