"""Custom exceptions for NSE India API."""

from __future__ import annotations


class NSEError(Exception):
    """Base exception for all NSE India API errors."""


class NSERateLimitError(NSEError):
    """Raised when an upstream request violates the configured rate-limit interval."""

    def __init__(self, retry_after: float, message: str | None = None) -> None:
        self.retry_after = max(0.0, retry_after)
        super().__init__(
            message or f"Rate limit active. Retry after {self.retry_after:.2f} seconds."
        )


class NSEUpstreamError(NSEError):
    """Raised when nseindia.in returns an error status or invalid payload."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        endpoint: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.endpoint = endpoint
        super().__init__(message)


class NSESymbolNotFoundError(NSEError):
    """Raised when a requested symbol or derivative contract cannot be resolved."""
