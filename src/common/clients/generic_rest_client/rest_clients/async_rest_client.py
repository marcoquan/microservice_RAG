"""Async REST client implementation using httpx."""

import json
import logging
from typing import Optional, Type, AsyncGenerator

import httpx
from pydantic import BaseModel

from ..rest_client_core import (
    RestClientError,
    HTTPError,
    TimeoutError,
    ConnectionError,
    ResponseParseError,
    HttpMethod,
    T
)
from ..rest_client_core.utils import (
    build_request,
    validate_response,
    build_url,
    parse_multipart_field_name,
    parse_part_content
)

logger = logging.getLogger(__name__)


class AsyncRestClient:
    """
    Async REST client for making HTTP requests with support for:
    - Standard requests (GET, POST, PUT, PATCH, DELETE, etc.)
    - Streaming requests
    - Multipart requests
    - Pydantic model validation
    - Custom headers and timeouts
    """
    
    def __init__(
        self,
        service_name: str,
        api_base_url: str,
        port: Optional[int] = None,
        custom_headers: Optional[dict] = None,
        timeout: float = 60.0,
        verify_ssl: bool = True
    ):
        """
        Initialize the async REST client.
        
        Args:
            service_name: Name of the service for logging
            api_base_url: Base URL of the API
            port: Optional port number
            custom_headers: Optional custom headers to include in all requests
            timeout: Request timeout in seconds (default: 60.0)
            verify_ssl: Whether to verify SSL certificates (default: True)
        """
        self.service_name = service_name
        self.base_url = self._build_base_url(api_base_url, port)
        self.custom_headers = custom_headers or {}
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        
        logger.info(
            f"Initialized async client for {service_name} service. "
            f"Base URL: {self.base_url}"
        )
    
    async def send_request(
        self,
        http_method: HttpMethod,
        response_type: Type[T],
        resource: Optional[str] = None,
        request: T = None,
        headers: Optional[dict] = None,
        query_params: Optional[dict] = None,
        files: Optional[dict] = None
    ) -> Optional[T] | str | dict | list | bytes | None:
        """
        Send an async HTTP request.
        
        Args:
            http_method: HTTP method to use
            response_type: Expected response type (str, dict, list, BaseModel, bytes)
            resource: Resource path (optional)
            request: Request body (str, dict, BaseModel, or None)
            headers: Additional headers (optional)
            query_params: Query parameters (optional)
            files: Files for multipart upload (optional)
            
        Returns:
            Parsed response based on response_type
            
        Raises:
            AsyncRestClientError: If request fails
        """
        logger.debug(
            f"send_request called - method: {http_method}, resource: {resource}, "
            f"response_type: {response_type.__name__ if hasattr(response_type, '__name__') else response_type}"
        )
        
        async with httpx.AsyncClient(verify=self.verify_ssl, timeout=self.timeout) as client:
            response = await self._perform_request(
                client=client,
                resource=resource,
                http_method=http_method,
                request=request,
                headers=headers,
                query_params=query_params,
                files=files
            )
            
            if response is None:
                logger.debug("Response is None, returning None")
                return None
            
            logger.debug(f"Response status: {response.status_code}, content-type: {response.headers.get('Content-Type', 'unknown')}")
            
            if self._is_response_multipart(response):
                logger.debug("Detected multipart response, handling as multipart")
                return await self._handle_multipart_response(response, response_type)
            else:
                logger.debug("Handling as standard response")
                return self._handle_response(response, response_type)
    
    async def send_streaming_request(
        self,
        http_method: HttpMethod,
        response_type: Type[T],
        resource: str,
        request: T = None,
        headers: Optional[dict] = None,
        query_params: Optional[dict] = None,
        stream_chunk_prefix: str = "",
        stream_final_chunk: Optional[str] = None
    ) -> AsyncGenerator[Optional[T], None]:
        """
        Send a streaming HTTP request.
        
        Args:
            http_method: HTTP method to use
            response_type: Expected response type for each chunk
            resource: Resource path
            request: Request body (optional)
            headers: Additional headers (optional)
            query_params: Query parameters (optional)
            stream_chunk_prefix: Prefix to strip from each chunk (e.g., "data: ")
            stream_final_chunk: Final chunk marker to stop streaming (optional)
            
        Yields:
            Parsed chunks based on response_type
            
        Raises:
            AsyncRestClientError: If request fails
        """
        logger.debug(
            f"send_streaming_request called - method: {http_method}, resource: {resource}, "
            f"chunk_prefix: '{stream_chunk_prefix}', final_chunk: '{stream_final_chunk}'"
        )
        
        try:
            async with httpx.AsyncClient(verify=self.verify_ssl, timeout=self.timeout) as client:
                request_data = build_request(request)
                logger.debug(f"Built request data: {type(request_data)}")
                
                url = build_url(self.base_url, resource, query_params)
                
                request_headers = self.custom_headers.copy()
                if headers:
                    request_headers.update(headers)
                
                logger.info(f"Streaming request to {url}")
                logger.debug(f"Request headers: {request_headers}")
                
                async with client.stream(
                    method=http_method,
                    url=url,
                    json=request_data if request_data and not isinstance(request_data, (str, bytes)) else None,
                    content=request_data if isinstance(request_data, (str, bytes)) else None,
                    headers=request_headers
                ) as response:
                    response.raise_for_status()
                    logger.debug(f"Stream opened, status: {response.status_code}")
                    
                    is_first_chunk = True
                    chunk_count = 0
                    
                    async for line in response.aiter_lines():
                        if not line:
                            logger.debug("Received empty line, skipping")
                            continue
                        
                        chunk_count += 1
                        decoded_line = line.strip()
                        logger.debug(f"Chunk {chunk_count} raw: {decoded_line[:100]}...")
                        
                        if decoded_line.startswith(stream_chunk_prefix):
                            decoded_line = decoded_line[len(stream_chunk_prefix):]
                            logger.debug(f"Stripped prefix, new content: {decoded_line[:100]}...")
                        
                        if (
                            (not decoded_line or
                             (stream_final_chunk and decoded_line == stream_final_chunk))
                            and not is_first_chunk
                        ):
                            logger.debug(f"Reached final chunk or empty line, stopping stream")
                            break
                        
                        try:
                            chunk_response = validate_response(decoded_line, response_type)
                            if chunk_response is not None:
                                if is_first_chunk:
                                    is_first_chunk = False
                                    logger.debug("First chunk successfully parsed")
                                logger.debug(f"Yielding chunk {chunk_count}")
                                yield chunk_response
                        except Exception as e:
                            logger.warning(f"Failed to parse chunk {chunk_count}: {e}")
                            logger.debug(f"Problematic chunk content: {decoded_line}")
                            continue
                    
                    logger.debug(f"Stream completed, total chunks processed: {chunk_count}")
                            
        except httpx.TimeoutException as e:
            logger.error(f"Timeout during streaming request to {self.service_name}: {e}")
            raise TimeoutError(f"Request timed out: {str(e)}") from e
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error during streaming request: {e}")
            raise HTTPError(f"HTTP error: {str(e)}", status_code=e.response.status_code) from e
        except Exception as e:
            logger.error(f"Error during streaming request to {self.service_name}: {e}")
            raise RestClientError(f"Streaming request failed: {str(e)}") from e
    
    async def _perform_request(
        self,
        client: httpx.AsyncClient,
        resource: Optional[str],
        http_method: HttpMethod,
        request: Optional[T] = None,
        headers: Optional[dict] = None,
        query_params: Optional[dict] = None,
        files: Optional[dict] = None
    ) -> Optional[httpx.Response]:
        """
        Perform the actual HTTP request.
        
        Args:
            client: httpx AsyncClient instance
            resource: Resource path
            http_method: HTTP method
            request: Request body
            headers: Additional headers
            query_params: Query parameters
            files: Files for multipart upload
            
        Returns:
            httpx Response object or None if request fails
        """
        try:
            logger.debug(f"Building request for {http_method} {resource}")
            request_data = build_request(request)
            logger.debug(f"Request data type: {type(request_data)}, has files: {files is not None}")
            
            url = build_url(self.base_url, resource, query_params)
            
            request_headers = self.custom_headers.copy()
            if headers:
                request_headers.update(headers)
            
            log_message = f"Invoking {http_method} {url}"
            if request_headers:
                log_message += f" with headers: {request_headers}"
            if request_data:
                data_preview = str(request_data)[:200] if request_data else ""
                log_message += f" and data: {data_preview}..."
            
            logger.info(log_message)
            logger.debug(f"Full request details - URL: {url}, Headers: {request_headers}")
            
            if files:
                # Multipart request with files
                logger.debug(f"Sending multipart request with {len(files)} file(s)")
                response = await client.request(
                    method=http_method,
                    url=url,
                    data=request_data,
                    files=files,
                    headers=request_headers
                )
            else:
                # Standard request
                logger.debug("Sending standard request")
                response = await client.request(
                    method=http_method,
                    url=url,
                    json=request_data if request_data and not isinstance(request_data, (str, bytes)) else None,
                    content=request_data if isinstance(request_data, (str, bytes)) else None,
                    headers=request_headers
                )
            
            response.raise_for_status()
            logger.info(f"Received status code {response.status_code} from {self.service_name}")
            logger.debug(f"Response headers: {dict(response.headers)}")
            return response
            
        except httpx.TimeoutException as e:
            logger.error(f"Timeout during request to {self.service_name}: {e}")
            raise TimeoutError(f"Request timed out: {str(e)}") from e
        except httpx.ConnectError as e:
            logger.error(f"Connection error to {self.service_name}: {e}")
            raise ConnectionError(f"Connection failed: {str(e)}") from e
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error from {self.service_name}: {e}")
            raise HTTPError(
                f"HTTP {e.response.status_code}: {e.response.reason_phrase}",
                status_code=e.response.status_code
            ) from e
        except Exception as e:
            logger.exception(f"Error during request to {self.service_name}: {e}")
            raise RestClientError(f"Request failed: {str(e)}") from e
    
    @staticmethod
    def _build_base_url(api_base_url: str, port: Optional[int] = None) -> str:
        """Build base URL with optional port."""
        if port is None:
            return api_base_url
        return f"{api_base_url}:{port}"
    
    @staticmethod
    def _is_response_multipart(response: httpx.Response) -> bool:
        """Check if response is multipart."""
        content_type = response.headers.get("Content-Type", "").lower()
        return "multipart/form-data" in content_type or "application/octet-stream" in content_type
    
    async def _handle_multipart_response(
        self,
        response: httpx.Response,
        response_type: Type[T]
    ) -> Optional[T]:
        """
        Handle multipart response.
        
        Args:
            response: httpx Response object
            response_type: Expected response type (must be dict or BaseModel)
            
        Returns:
            Parsed multipart response
            
        Raises:
            ResponseParseError: If parsing fails
        """
        logger.debug("Handling multipart response")
        try:
            # Parse multipart content
            content_type = response.headers.get("Content-Type", "")
            logger.debug(f"Multipart Content-Type: {content_type}")
            boundary = None
            
            # Extract boundary from content-type
            for part in content_type.split(";"):
                part = part.strip()
                if part.startswith("boundary="):
                    boundary = part.split("=", 1)[1].strip('"')
                    break
            
            if not boundary:
                logger.error("No boundary found in multipart response")
                raise ResponseParseError("No boundary found in multipart response")
            
            logger.debug(f"Multipart boundary: {boundary}")
            
            # Parse multipart data manually
            response_dict = {}
            content = await response.aread()
            logger.debug(f"Multipart content size: {len(content)} bytes")
            
            # Split by boundary
            parts = content.split(f"--{boundary}".encode())
            logger.debug(f"Found {len(parts)} parts in multipart response")
            
            for idx, part in enumerate(parts):
                if not part or part == b"--\r\n" or part == b"--":
                    logger.debug(f"Part {idx}: skipping (empty or terminator)")
                    continue
                
                logger.debug(f"Processing part {idx}")
                
                # Split headers and content
                if b"\r\n\r\n" in part:
                    headers_section, content_section = part.split(b"\r\n\r\n", 1)
                    content_section = content_section.rstrip(b"\r\n")
                    
                    # Parse headers
                    headers_dict = {}
                    for header_line in headers_section.split(b"\r\n"):
                        if b":" in header_line:
                            key, value = header_line.split(b":", 1)
                            headers_dict[key.decode().strip()] = value.decode().strip()
                    
                    logger.debug(f"Part {idx} headers: {headers_dict}")
                    
                    # Extract field name
                    content_disposition = headers_dict.get("Content-Disposition", "")
                    field_name = parse_multipart_field_name(content_disposition)
                    logger.debug(f"Part {idx} field name: {field_name}")
                    
                    # Parse content based on content type
                    content_type_header = headers_dict.get("Content-Type", "text/plain")
                    parsed_content = parse_part_content(content_type_header, content_section)
                    logger.debug(f"Part {idx} parsed as: {type(parsed_content)}")
                    
                    response_dict[field_name] = parsed_content
            
            logger.debug(f"Multipart response parsed with fields: {list(response_dict.keys())}")
            
            # Validate response
            if issubclass(response_type, BaseModel):
                logger.debug(f"Validating multipart response as {response_type.__name__}")
                return response_type.model_validate(response_dict)
            elif response_type == dict:
                logger.debug("Returning multipart response as dict")
                return response_dict
            else:
                logger.error(f"Invalid response type for multipart: {response_type}")
                raise ResponseParseError(
                    "Response type must be dict or BaseModel for multipart responses"
                )
                
        except Exception as e:
            logger.exception(f"Failed to parse multipart response: {e}")
            raise ResponseParseError(f"Multipart parsing failed: {str(e)}") from e
    
    def _handle_response(
        self,
        response: httpx.Response,
        response_type: Type[T]
    ) -> Optional[T] | str | dict | list | bytes | None:
        """
        Handle standard response.
        
        Args:
            response: httpx Response object
            response_type: Expected response type
            
        Returns:
            Parsed response
            
        Raises:
            HTTPError: If response indicates an error
            ResponseParseError: If parsing fails
        """
        content_type = response.headers.get("Content-Type", "").lower()
        logger.debug(f"Handling response with content-type: {content_type}")
        
        try:
            response.raise_for_status()
            
            # Handle JSON responses
            if "application/json" in content_type:
                logger.debug("Parsing response as JSON")
                try:
                    json_data = response.json()
                    logger.debug(f"JSON parsed successfully, type: {type(json_data)}")
                    return validate_response(json_data, response_type)
                except json.JSONDecodeError as e:
                    logger.error(f"Failed to parse JSON response: {e}")
                    logger.debug(f"Response text: {response.text[:500]}")
                    raise ResponseParseError(f"Failed to parse JSON: {str(e)}") from e
            
            # Handle text responses
            if "text/plain" in content_type or "text/html" in content_type:
                logger.debug("Parsing response as text")
                text_content = response.text.strip()
                logger.debug(f"Text content length: {len(text_content)}")
                return validate_response(text_content, response_type)
            
            # Handle binary responses
            if response_type == bytes:
                logger.debug(f"Returning response as bytes, size: {len(response.content)}")
                return response.content
            
            # Try JSON as fallback
            logger.debug("Attempting JSON parsing as fallback")
            try:
                json_data = response.json()
                logger.debug("Fallback JSON parsing successful")
                return json_data
            except json.JSONDecodeError:
                logger.debug("Fallback JSON parsing failed, returning raw content")
                # Return content or text as fallback
                return response.content if response.content else response.text
                
        except httpx.HTTPStatusError as e:
            error_msg = f"{response.status_code} {response.reason_phrase}"
            logger.error(f"HTTP error: {error_msg}")
            
            # Try to extract error message from response
            if "application/json" in content_type:
                try:
                    error_data = response.json()
                    error_msg = error_data.get("message", error_msg)
                    logger.debug(f"Extracted error message from JSON: {error_msg}")
                except json.JSONDecodeError:
                    logger.debug("Could not parse error response as JSON")
                    pass
            elif "text/plain" in content_type:
                error_msg = response.text.strip()
                logger.debug(f"Extracted error message from text: {error_msg}")
            
            raise HTTPError(error_msg, status_code=response.status_code) from e