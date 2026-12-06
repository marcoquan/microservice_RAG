"""Shared models and types for REST clients."""

from enum import StrEnum
from typing import TypeVar

from pydantic import BaseModel

# Type variable for generic request/response types
T = TypeVar('T', bound=str | dict | list | BaseModel | bytes | None)


class HttpMethod(StrEnum):
    """HTTP methods supported by the clients."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    OPTIONS = "OPTIONS"
    HEAD = "HEAD"
