# ADR 0002 — Aucun secret dans les fichiers versionnés

- Statut : Accepté
- Date : 2026-12-09

## Contexte

Le code est en partie produit par des agents IA, qui ont tendance à écrire
des valeurs en dur pour « que ça marche » : mot de passe de base de données
dans une config, clé d'API dans un fichier de test, token dans un exemple.
Un secret commité reste dans l'historique Git même après suppression, et se
propage à chaque clone, fork ou miroir.

## Décision

Aucun credential ne doit apparaître dans un fichier suivi par Git, quel
qu'il soit : code, configuration, tests, documentation, scripts, fixtures,
manifestes Kubernetes, docker-compose, CI.

Sont concernés, sans s'y limiter : mots de passe, clés d'API, tokens
(OAuth, JWT de longue durée, tokens personnels), clés privées SSH/TLS,
chaînes de connexion contenant un mot de passe, secrets de webhook,
identifiants cloud.

Les secrets sont fournis uniquement à l'exécution :
- en local : fichier `.env`, listé dans `.gitignore` ;
- en CI : variables protégées et masquées de la plateforme CI ;
- en déploiement : secrets de la plateforme (Secret Kubernetes, ou secret
  chiffré via SOPS/External Secrets si le manifeste doit être versionné).

Le dépôt contient seulement un `.env.example` qui liste les noms des
variables, avec des valeurs factices explicites (`CHANGE_ME`).

## Mise en application

- `.gitignore` inclut au minimum : `.env`, `.env.*` (sauf `.env.example`),
  `*.pem`, `*.key`, `secrets/`.
- Un hook pre-commit lance un scanner de secrets (gitleaks) et bloque le
  commit en cas de détection.
- La CI relance le même scan sur chaque merge request ; un échec bloque la
  fusion.
- Le code lit les secrets uniquement par variables d'environnement, et
  échoue au démarrage avec un message clair si une variable requise manque
  (jamais de valeur par défaut contenant un vrai secret).

## Si un secret est commité malgré tout

1. Considérer le secret comme compromis : le révoquer et le régénérer
   immédiatement. C'est l'étape qui compte.
2. Retirer la valeur du code et la remplacer par une variable.
3. Réécrire l'historique (git filter-repo) seulement si le dépôt n'a pas
   été partagé ; sinon, la rotation suffit et la réécriture est optionnelle.

## Conséquences

- Plus sûr : un dépôt peut être rendu public ou partagé sans audit préalable.
- Un peu plus de mise en place : chaque nouveau développeur ou environnement
  doit créer son `.env` à partir de `.env.example`.
- Les faux positifs du scanner se gèrent par une liste d'exclusions
  versionnée (`.gitleaks.toml`), jamais en désactivant le hook.
