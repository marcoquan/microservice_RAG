"""Common exceptions for REST clients."""

from typing import Optional


class RestClientError(Exception):
    """Base exception for REST client errors."""
    
    def __init__(self, message: str, status_code: Optional[int] = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class ValidationError(RestClientError):
    """Raised when request or response validation fails."""
    pass


class RequestBuildError(RestClientError):
    """Raised when building the request fails."""
    pass


class ResponseParseError(RestClientError):
    """Raised when parsing the response fails."""
    pass


class HTTPError(RestClientError):
    """Raised when an HTTP error occurs."""
    pass


class TimeoutError(RestClientError):
    """Raised when a request times out."""
    pass


class ConnectionError(RestClientError):
    """Raised when a connection error occurs."""
    pass