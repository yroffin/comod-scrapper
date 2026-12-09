# Règles

## Avant de coder
- Lis docs/specs/ du domaine concerné et le fichier docs/changes/ en cours.
- Si une demande contredit une spec ou un ADR, signale-le et attends ma réponse.
- Pose tes questions avant d'implémenter si un critère est ambigu.

## Pendant
- Ne fais que ce qui est dans le changement en cours, rien de plus.
- Chaque critère d'acceptation donne au moins un test.

## Après
- Mets à jour docs/specs/ pour refléter le comportement réel, dans le même commit.
- Les specs décrivent ce que fait le système, pas l'historique.
- Nouvelle décision technique → nouvel ADR dans docs/decisions/.

## Stack et conventions
- (ta stack, tes conventions de nommage, ce qu'il ne faut jamais faire)

### Secrets (ADR 0002)
- N'écris jamais de mot de passe, clé, token ou chaîne de connexion avec
  credentials dans un fichier, même pour un test ou un exemple.
- Utilise une variable d'environnement et ajoute son nom dans .env.example
  avec la valeur CHANGE_ME.
- Si tu as besoin d'une valeur réelle pour tester, demande-la-moi et ne
  l'écris nulle part.

### Python (ADR 0003)
- Typage complet, le code doit passer mypy --strict.
- Domaine : dataclasses et Protocol uniquement, aucun import de
  fastapi, sqlalchemy, pydantic ou client HTTP.
- Pydantic seulement dans infrastructure/ (entrées/sorties API, config).
- Pas de dict comme objet métier : crée un type nommé.
- Les dépendances d'un cas d'usage sont passées au constructeur.
- Nouvelle fonctionnalité : ajoute-la aux contrats import-linter
  dans pyproject.toml.
- Avant de rendre la main : ruff, mypy, lint-imports et pytest passent.
