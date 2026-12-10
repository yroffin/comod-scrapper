"""Page `/catalogue` (docs/specs/ui.md) : catégories du catalogue.

Tableau à lignes dépliables : une ligne par catégorie racine ; la ligne
dépliée liste tous ses descendants, avec un retrait par niveau.
"""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import quote

from nicegui import run, ui

from scrapper.catalogue.application.lister_categories import ListerCategories
from scrapper.catalogue.domain.arborescence import NoeudCategorie

CHEMIN = "/catalogue"
TITRE = "Scrapper — Catalogue"
AUCUNE_CATEGORIE = "Aucune catégorie dans le catalogue."
MARQUEUR_TABLEAU = "catalogue:categories"

Ligne = dict[str, object]  # ligne de ui.table (vue d'infrastructure, ADR 0004)


def chemin_produits(slug: str) -> str:
    """Adresse de la page produits d'une catégorie, slug encodé pour l'URL."""
    return f"{CHEMIN}/{quote(slug, safe='')}"


COLONNES: list[dict[str, str]] = [
    {"name": "libelle", "label": "Catégorie", "field": "libelle", "align": "left"},
    {"name": "slug", "label": "Slug", "field": "slug", "align": "left"},
    {
        "name": "nb_sous_categories",
        "label": "Sous-catégories",
        "field": "nb_sous_categories",
        "align": "right",
    },
]

ENTETE_TABLEAU = r"""
<q-tr :props="props">
    <q-th auto-width />
    <q-th v-for="col in props.cols" :key="col.name" :props="props">
        {{ col.label }}
    </q-th>
</q-tr>
"""

CORPS_TABLEAU = r"""
<q-tr :props="props">
    <q-td auto-width>
        <q-btn v-if="props.row.descendants.length" size="sm" color="accent" round dense
            @click="props.expand = !props.expand"
            :icon="props.expand ? 'remove' : 'add'"
            :aria-label="(props.expand ? 'Replier ' : 'Déplier ') + props.row.libelle"
            :aria-expanded="props.expand ? 'true' : 'false'" />
    </q-td>
    <q-td v-for="col in props.cols" :key="col.name" :props="props">
        <a v-if="col.name === 'libelle'" :href="props.row.lien">{{ col.value }}</a>
        <template v-else>{{ col.value }}</template>
    </q-td>
</q-tr>
<q-tr v-show="props.expand" :props="props">
    <q-td colspan="100%">
        <div v-for="d in props.row.descendants" :key="d.slug"
            :style="{ paddingLeft: (d.niveau * 1.5) + 'rem' }">
            <a :href="d.lien">{{ d.libelle }}</a>
            <span class="text-grey-7">({{ d.slug }})</span>
        </div>
    </q-td>
</q-tr>
"""


def ligne(noeud: NoeudCategorie) -> Ligne:
    """Ligne du tableau pour une catégorie racine et ses descendants."""
    descendants = [
        {
            "slug": d.categorie.slug,
            "libelle": d.libelle,
            "niveau": niveau,
            "lien": chemin_produits(d.categorie.slug),
        }
        for niveau, d in noeud.descendants()
    ]
    return {
        "slug": noeud.categorie.slug,
        "libelle": noeud.libelle,
        "lien": chemin_produits(noeud.categorie.slug),
        "nb_sous_categories": len(descendants),
        "descendants": descendants,
    }


def compteur(arborescence: list[NoeudCategorie]) -> str:
    total = sum(1 + n.nb_descendants for n in arborescence)
    return f"{total} catégorie" if total == 1 else f"{total} catégories"


def enregistrer(
    lister_categories: ListerCategories, entete: Callable[[str], None]
) -> None:
    """Déclare la page auprès de NiceGUI.

    `entete` vient de la fonctionnalité `ui`, que `catalogue` ne peut pas
    importer (contrat « Fonctionnalités indépendantes ») : main.py l'injecte.
    """

    @ui.page(CHEMIN, title=TITRE)
    async def catalogue() -> None:
        entete(CHEMIN)
        ui.label("Catégories").classes("text-2xl font-bold")
        chargement = ui.label("Chargement…")
        arborescence = await run.io_bound(lister_categories)
        chargement.delete()
        if not arborescence:
            ui.label(AUCUNE_CATEGORIE)
            return
        ui.label(compteur(arborescence))
        tableau = ui.table(
            columns=COLONNES,
            rows=[ligne(n) for n in arborescence],
            row_key="slug",
        ).mark(MARQUEUR_TABLEAU)
        tableau.add_slot("header", ENTETE_TABLEAU)
        tableau.add_slot("body", CORPS_TABLEAU)
