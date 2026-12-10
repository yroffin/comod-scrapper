"""Erreurs communes à toutes les fonctionnalités (ADR 0003 : `shared/`)."""

from __future__ import annotations


class DomainError(Exception):
    """Erreur métier : une règle du domaine est violée.

    Les pages l'interceptent pour l'afficher (ADR 0004) ; les autres erreurs
    (techniques) ne sont pas masquées.
    """
