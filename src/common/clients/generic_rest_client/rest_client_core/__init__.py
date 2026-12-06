"""
REST Client Core - Shared components for async and sync REST clients.

This package provides shared components used by both async and sync implementations:
- Common exceptions
- Shared models and types
- Utility functions
"""

from .exceptions import (
    RestClientError,
    ValidationError,
    RequestBuildError,
    ResponseParseError,
    HTTPError,
    TimeoutError,
    ConnectionError
)
from .models import HttpMethod, T

__version__ = "1.0.0"

__all__ = [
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