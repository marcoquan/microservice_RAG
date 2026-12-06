"""
REST Clients - Modern HTTP clients with async and sync implementations.

This package provides both async and sync REST clients with:
- Standard HTTP requests (GET, POST, PUT, PATCH, DELETE, etc.)
- Streaming requests
- Multipart requests
- Pydantic model validation
- Custom headers and timeouts
- Comprehensive error handling
"""

from .async_rest_client import AsyncRestClient
from .sync_rest_client import SyncRestClient
from ..rest_client_core import (
    RestClientError,
    ValidationError,
    RequestBuildError,
    ResponseParseError,
    HTTPError,
    TimeoutError,
    ConnectionError,
    HttpMethod,
    T
)

__version__ = "1.0.0"

__all__ = [
    "AsyncRestClient",
    "SyncRestClient",
    "RestClientError",
    "ValidationError",
    "RequestBuildError",
    "ResponseParseError",
    "HTTPError",
    "TimeoutError",
    "ConnectionError",
    "HttpMethod",
    "T"
]