from app.core.config import settings
from app.infrastructure.billers.adapters import build_default_adapters
from app.infrastructure.billers.http_adapters import (
    HttpAquaCoAdapter,
    HttpElectroCoAdapter,
    HttpTopUpNetAdapter,
)


class BillerAdapterFactory:
    """Factory for constructing the configured set of biller adapters."""

    @staticmethod
    def create(mode: str | None = None) -> dict:
        selected_mode = (mode or settings.biller_mode).lower()
        if selected_mode == "inprocess":
            return build_default_adapters()
        if selected_mode == "http":
            return {
                "ELECTROCO": HttpElectroCoAdapter(),
                "AQUACO": HttpAquaCoAdapter(),
                "TOPUPNET": HttpTopUpNetAdapter(),
            }
        raise ValueError(f"Unsupported BILLER_MODE: {selected_mode}")
