# comod-scrapper

## structure

Structure minimale

AGENTS.md              ← règles pour l'agent (toujours chargé)
docs/
  specs/               ← vérité actuelle, une spec par domaine
    reservations.md
    annonces.md
  decisions/           ← ADR courts, jamais modifiés, seulement remplacés
    0001-pocketbase.md
  changes/             ← un fichier par itération en cours
    2026-12-ajout-annulation.md

La boucle d'itération

Tu écris le changement dans changes/ : le but, ce qui change dans quelle spec, les critères d'acceptation et ce qui est hors périmètre. Dix lignes suffisent.
L'agent le relit et pose ses questions avant de coder. C'est là que tu corriges le tir, ça ne coûte rien.
L'agent implémente, avec les tests tirés des critères d'acceptation.
L'agent met à jour specs/ dans le même commit que le code. Le fichier de changes/ est ensuite supprimé ou archivé.
Si une décision d'architecture a été prise, il ajoute un ADR.

Si une itération part de travers, tu reviens au commit précédent : spec et code reviennent ensemble, puisqu'ils sont dans le même commit.

Le AGENTS.md qui fait respecter tout ça

