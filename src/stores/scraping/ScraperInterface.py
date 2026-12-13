"""The web-scraping provider contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.schemas.products import ScrapedProduct
from src.stores.scraping.ScraperEnums import ScraperProvider

__all__ = ["ScraperInterface"]


class ScraperInterface(ABC):
    """Extracts structured product data from a product page."""

    provider: ScraperProvider

    @abstractmethod
    def extract_product(self, url: str) -> ScrapedProduct:
        """Extract product data from ``url``."""

    def describe(self) -> dict[str, Any]:
        """Secret-free provider information for health checks and traces."""
        return {"provider": self.provider.value}
