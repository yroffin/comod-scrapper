"""Erreurs d'infrastructure de l'adaptateur PocketBase (pas des DomainError)."""

from __future__ import annotations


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


class AuthentificationRefusee(ErreurInfrastructure):
    """Identifiant ou mot de passe du bot refusé."""
