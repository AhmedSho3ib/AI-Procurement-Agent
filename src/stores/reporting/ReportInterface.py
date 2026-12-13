"""The report renderer contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.schemas.reports import ProcurementReport, RenderedReport, ReportContext, ReportFormat
from src.stores.reporting.ReportEnums import ReportProvider

__all__ = ["ReportInterface"]


class ReportInterface(ABC):
    """Renders a procurement report."""

    provider: ReportProvider

    @abstractmethod
    def render(
        self,
        report: ProcurementReport,
        context: ReportContext,
        report_format: ReportFormat = ReportFormat.HTML,
    ) -> RenderedReport:
        """Render ``report`` (content) against ``context`` (data) in ``report_format``."""

    def describe(self) -> dict[str, Any]:
        """Secret-free provider information for health checks and traces."""
        return {"provider": self.provider.value}
