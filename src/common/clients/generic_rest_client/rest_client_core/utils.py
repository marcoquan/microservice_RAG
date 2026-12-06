"""Shared utility functions for REST clients."""

import json
import logging
import re
from typing import Optional, Type, Any
from urllib.parse import urlencode

from pydantic import BaseModel, ValidationError as PydanticValidationError

from .exceptions import ValidationError, RequestBuildError
from .models import T

logger = logging.getLogger(__name__)


def build_request(request: T) -> str | dict | list | bytes | None:
    """
    Build request data from various input types.
    
    Args:
        request: Input data (str, dict, list, BaseModel, bytes, or None)
        
    Returns:
        Serialized request data
        
    Raises:
        RequestBuildError: If request building fails
    """
    try:
        logger.debug(f"Building request from type: {type(request)}")
        
        if request is None or request == "":
            logger.debug("Request is None or empty, returning None")
            return None
            
        if isinstance(request, BaseModel):
            logger.debug(f"Converting Pydantic model {request.__class__.__name__} to dict")
            result = request.model_dump()
            logger.debug(f"Converted to dict with {len(result)} fields")
            return result
            
        if isinstance(request, list):
            logger.debug(f"Processing list with {len(request)} elements")
            if len(request) > 0 and isinstance(request[0], BaseModel):
                logger.debug("Converting list of Pydantic models to list of dicts")
                return [element.model_dump() for element in request]
            if len(request) > 0 and isinstance(request[0], dict):
                logger.debug("List of dicts, returning as-is")
                return request
                
        if isinstance(request, (str, dict, bytes)):
            logger.debug(f"Request is {type(request).__name__}, returning as-is")
            return request
        
        logger.debug(f"Returning request as-is (type: {type(request)})")
        return request
        
    except Exception as e:
        logger.error(f"Failed to build request: {e}")
        raise RequestBuildError(f"Failed to build request: {str(e)}") from e


def validate_response(
    response_body: Any,
    response_type: Type[T]
) -> Optional[T] | str | dict | list | bytes | None:
    """
    Validate and parse response based on expected type.
    
    Args:
        response_body: Raw response data
        response_type: Expected response type
        
    Returns:
        Parsed response data
        
    Raises:
        ValidationError: If validation fails
    """
    logger.debug(f"Validating response - body type: {type(response_body)}, expected type: {response_type}")
    
    if response_type is None:
        logger.debug("Response type is None, returning None")
        return None
        
    if response_type == str:
        result = str(response_body) if response_body is not None else ""
        logger.debug(f"Converted to string, length: {len(result)}")
        return result
        
    if response_type == dict:
        if isinstance(response_body, dict):
            logger.debug(f"Response is dict with {len(response_body)} keys")
            return response_body
        logger.error(f"Expected dict but got {type(response_body)}")
        raise ValidationError(f"Expected dict but got {type(response_body)}")
        
    if response_type == list:
        if isinstance(response_body, list):
            logger.debug(f"Response is list with {len(response_body)} elements")
            return response_body
        logger.error(f"Expected list but got {type(response_body)}")
        raise ValidationError(f"Expected list but got {type(response_body)}")
        
    if response_type == bytes:
        if isinstance(response_body, bytes):
            logger.debug(f"Response is bytes, size: {len(response_body)}")
            return response_body
        logger.error(f"Expected bytes but got {type(response_body)}")
        raise ValidationError(f"Expected bytes but got {type(response_body)}")
        
    try:
        if issubclass(response_type, BaseModel):
            logger.debug(f"Validating as Pydantic model: {response_type.__name__}")
            if isinstance(response_body, dict):
                logger.debug("Validating from dict")
                result = response_type.model_validate(response_body)
                logger.debug(f"Successfully validated as {response_type.__name__}")
                return result
            elif isinstance(response_body, str):
                logger.debug("Validating from JSON string")
                result = response_type.model_validate_json(response_body)
                logger.debug(f"Successfully validated as {response_type.__name__}")
                return result
            else:
                logger.debug(f"Validating from {type(response_body)}")
                result = response_type.model_validate(response_body)
                logger.debug(f"Successfully validated as {response_type.__name__}")
                return result
    except PydanticValidationError as e:
        logger.error(f"Pydantic validation failed: {e}")
        logger.debug(f"Response body that failed validation: {response_body}")
        raise ValidationError(f"Failed to validate response: {str(e)}") from e
    except TypeError as e:
        logger.debug(f"TypeError during validation (expected for non-BaseModel types): {e}")
        pass
    
    logger.error(f"Unsupported response type: {response_type}")
    raise ValidationError(f"Unsupported response type: {response_type}")


def build_url(
    base_url: str,
    resource: Optional[str] = None,
    query_params: Optional[dict] = None
) -> str:
    """
    Build complete URL with resource path and query parameters.
    
    Args:
        base_url: Base URL
        resource: Resource path
        query_params: Query parameters
        
    Returns:
        Complete URL
    """
    logger.debug(f"Building URL - base: {base_url}, resource: {resource}, params: {query_params}")
    
    url = base_url
    
    if resource is not None:
        if not resource.startswith("/"):
            resource = f"/{resource}"
        url += resource
        logger.debug(f"Added resource path: {url}")
        
    if query_params and len(query_params) > 0:
        #params = "&".join(f"{key}={value}" for key, value in query_params.items())
        params = urlencode(query_params)
        url += f"?{params}"
        logger.debug(f"Added query params: {params}")
    
    logger.debug(f"Final URL: {url}")
    return url


def parse_multipart_field_name(content_disposition: str) -> str:
    """
    Extract field name from Content-Disposition header.
    
    Args:
        content_disposition: Content-Disposition header value
        
    Returns:
        Field name
    """
    logger.debug(f"Parsing field name from: {content_disposition}")
    matches = re.findall(r'"([^"]*)"', content_disposition)
    field_name = matches[0] if matches else ""
    logger.debug(f"Extracted field name: {field_name}")
    return field_name


def parse_part_content(content_type: str, content: bytes) -> str | dict | bytes:
    """
    Parse multipart content based on content type.
    
    Args:
        content_type: Content type of the part
        content: Raw content bytes
        
    Returns:
        Parsed content
    """
    logger.debug(f"Parsing part content - type: {content_type}, size: {len(content)} bytes")
    
    if "text" in content_type:
        logger.debug("Parsing as text")
        result = content.decode("utf-8")
        logger.debug(f"Decoded text length: {len(result)}")
        return result
    if "application/json" in content_type:
        logger.debug("Parsing as JSON")
        result = json.loads(content)
        logger.debug(f"Parsed JSON type: {type(result)}")
        return result
    if "application/octet-stream" in content_type:
        logger.debug("Returning as binary content")
        return content
    
    logger.debug("Returning as binary content (default)")
    return content