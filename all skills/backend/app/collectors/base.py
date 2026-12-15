from abc import ABC, abstractmethod

from app.schemas.ingestion import Candidate, DiscoveryPage, DiscoveryRequest, RefreshNotSupported


class SourceAdapter(ABC):
    source: str

    @abstractmethod
    def discover(self, request: DiscoveryRequest) -> DiscoveryPage:
        """Return one normalized page and its provenance; must not persist or publish."""

    def refresh(self, external_id: str) -> Candidate | None:
        raise RefreshNotSupported("This source adapter does not support refresh yet.")
