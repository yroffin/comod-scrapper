"""Erreurs métier du catalogue."""

from __future__ import annotations

from scrapper.shared.erreurs import DomainError


class ReferenceInconnue(DomainError):
    """Une entité référencée n'existe pas (rien n'a été écrit)."""

    def __init__(self, entite: str, identifiant: str) -> None:
        super().__init__(f"{entite} inconnu(e) : {identifiant!r}")
        self.entite = entite
        self.identifiant = identifiant


class TransitionInvalide(DomainError):
    """Changement d'état de collecte interdit (ex. terminer en EN_COURS)."""


class ValeurInvalide(DomainError):
    """Valeur refusée par une règle du domaine (champ obligatoire, prix...)."""
