"""Shared controller behaviour."""

from __future__ import annotations

from src.utils.config import Settings

__all__ = ["BaseController"]


class BaseController:
    """Base class providing common controller state (configuration access)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def settings(self) -> Settings:
        """Read-only access to application configuration."""
        return self._settings
