"""NSE India API — Self-hosted REST API & Python SDK for live nseindia.in market data."""

from nse_api.client import AsyncNSEClient, NSEClient
from nse_api.config import NSESettings
from nse_api.exceptions import (
    NSEError,
    NSERateLimitError,
    NSESymbolNotFoundError,
    NSEUpstreamError,
)
from nse_api.ratelimit import FetchMetadata, RateLimitedCache

__version__ = "1.0.0"

__all__ = [
    "AsyncNSEClient",
    "FetchMetadata",
    "NSEClient",
    "NSEError",
    "NSERateLimitError",
    "NSESettings",
    "NSESymbolNotFoundError",
    "NSEUpstreamError",
    "RateLimitedCache",
    "__version__",
]
