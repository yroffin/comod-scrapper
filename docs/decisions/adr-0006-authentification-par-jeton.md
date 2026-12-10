# ADR 0006 — Authentification PocketBase par jeton

- Statut : Accepté
- Date : 2026-12-10
- Remplace : la partie « authentification » de l'ADR 0005

## Contexte

L'application se connectait à PocketBase avec l'identifiant et le mot de
passe d'un bot de la collection `courseu_bots`, et renouvelait elle-même son
jeton avant expiration. Le mot de passe du bot devait donc être présent sur
chaque poste qui fait tourner l'application.

Le serveur cible est PocketBase v0.40.6. PocketBase n'a pas de clé d'API ;
un superutilisateur peut générer pour un enregistrement un jeton
« impersonate », de durée choisie, non renouvelable. Depuis v0.29.0,
`/auth-refresh` accepte ces jetons et renvoie le même jeton.

PocketBase traite une requête avec un jeton expiré, invalide ou révoqué
comme anonyme : une liste renvoie 200 et zéro résultat, sans erreur.

## Options étudiées

- Identifiant et mot de passe du bot (situation actuelle) : renouvellement
  automatique, mais un mot de passe à distribuer.
- Jeton impersonate du bot : seul un jeton à durée limitée est distribué ;
  pas de renouvellement possible.
- Jeton superutilisateur : écarté, il contourne les règles d'accès des
  collections.

## Décision

- L'application s'authentifie avec un jeton impersonate du bot, lu dans
  `POCKETBASE_BOT_TOKEN`. `POCKETBASE_BOT_IDENTITY` et
  `POCKETBASE_BOT_PASSWORD` sont supprimées.
- Au démarrage : jeton lisible, non expiré, puis accepté par
  `POST /api/collections/courseu_bots/auth-refresh` ; sinon le démarrage
  s'arrête avec un message qui ne contient pas le jeton.
- Avant chaque requête, l'expiration est contrôlée : un jeton expiré n'est
  jamais envoyé. Un 401 est une erreur, sans nouvelle tentative.
- Avertissement au démarrage si le jeton expire dans moins de 7 jours.
- Génération et rotation du jeton se font hors de l'application.
- Les tests d'intégration utilisent PocketBase v0.40.6 et un vrai jeton
  impersonate.

## Conséquences

- Plus aucun mot de passe sur les postes applicatifs ; le jeton reste un
  secret (ADR 0002) qui donne les droits du bot jusqu'à son expiration.
- À l'expiration, il faut générer un nouveau jeton et redémarrer
  l'application.
- Révocation : changer le mot de passe ou l'email du bot invalide tous ses
  jetons.
- Un jeton révoqué pendant le fonctionnement n'est pas détecté par le
  contrôle d'expiration : les écritures échouent (400), les lectures
  renvoient des listes vides jusqu'au prochain redémarrage.
