"""Horloge système (implémente le port Horloge)."""

from __future__ import annotations

from datetime import datetime, timezone


class HorlogeSysteme:
    def maintenant(self) -> datetime:
        return datetime.now(timezone.utc)
