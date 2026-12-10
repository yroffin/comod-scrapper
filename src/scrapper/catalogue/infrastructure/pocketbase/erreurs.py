"""Erreurs d'infrastructure de l'adaptateur PocketBase (pas des DomainError)."""

from __future__ import annotations

from datetime import datetime


class ErreurInfrastructure(Exception):
    """Erreur technique d'accès au stockage."""


class DepotIndisponible(ErreurInfrastructure):
    """PocketBase injoignable, ou réponse 5xx."""


class DonneeInvalide(ErreurInfrastructure):
    """Donnée PocketBase non convertible vers le domaine."""

    def __init__(
        self, champ: str, valeur: object, raison: str = "valeur inconnue"
    ) -> None:
        super().__init__(f"{champ} : {raison} ({valeur!r})")
        self.champ = champ
        self.valeur = valeur


class EcritureRefusee(ErreurInfrastructure):
    """PocketBase refuse la requête (400 validation, 403 droits)."""


class ConfigurationManquante(ErreurInfrastructure):
    """Variable d'environnement absente ou vide."""


class JetonRefuse(ErreurInfrastructure):
    """Jeton du bot illisible, ou refusé par PocketBase (révoqué, autre compte).

    Le message ne contient jamais le jeton.
    """


class JetonExpire(ErreurInfrastructure):
    """Jeton du bot expiré : un nouveau jeton doit être généré."""

    def __init__(self, expiration: datetime) -> None:
        super().__init__(f"jeton PocketBase expiré le {expiration:%Y-%m-%d %H:%M} UTC")
        self.expiration = expiration
