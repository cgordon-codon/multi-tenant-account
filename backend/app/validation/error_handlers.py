"""
Enhanced error handling for validation with secure error messages and logging.
"""

import logging
import traceback
from typing import Dict, Any, Optional, List, Union
from datetime import datetime
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError as PydanticValidationError
from pydantic_core import PydanticCustomError

from .core import ValidationError, SecurityValidationError, SanitizationError

logger = logging.getLogger(__name__)

# Security-sensitive field names that should be redacted in error messages
SENSITIVE_FIELDS = {
    'password', 'secret', 'token', 'key', 'api_key', 'api_secret',
    'authorization', 'auth', 'credential', 'private_key', 'certificate'
}


class SecureErrorHandler:
    """Enhanced error handler with security-focused error processing."""
    
    def __init__(self, enable_debug: bool = False, log_all_errors: bool = True):
        self.enable_debug = enable_debug
        self.log_all_errors = log_all_errors
    
    def handle_validation_error(self, request: Request, exc: Union[ValidationError, 
                               RequestValidationError, PydanticValidationError]) -> JSONResponse:
        """
        Handle validation errors with secure error messages.
        
        Args:
            request: FastAPI request object
            exc: Validation exception
            
        Returns:
            JSONResponse: Secure error response
        """
        try:
            error_details = self._extract_error_details(exc)
            
            # Log security events
            if any(error.get('security_risk') for error in error_details['errors']):
                self._log_security_event(request, exc, error_details)
            elif self.log_all_errors:
                self._log_validation_error(request, exc, error_details)
            
            # Create secure response
            response_data = self._create_secure_response(error_details)
            
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                content=response_data
            )
            
        except Exception as e:
            logger.error(f"Error in validation error handler: {e}")
            return self._create_fallback_error_response()
    
    def handle_security_error(self, request: Request, exc: SecurityValidationError) -> JSONResponse:
        """
        Handle security validation errors with enhanced logging.
        
        Args:
            request: FastAPI request object
            exc: Security validation exception
            
        Returns:
            JSONResponse: Secure error response
        """
        try:
            # Log security incident
            self._log_security_incident(request, exc)
            
            # Create minimal security response (don't reveal security details)
            response_data = {
                "code": "security_validation_error",
                "message": "Input validation failed due to security policy",
                "timestamp": datetime.now().isoformat()
            }
            
            # Add field information if available (but not the security details)
            if exc.field:
                response_data["field"] = exc.field
            
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=response_data
            )
            
        except Exception as e:
            logger.error(f"Error in security error handler: {e}")
            return self._create_fallback_error_response()
    
    def handle_sanitization_error(self, request: Request, exc: SanitizationError) -> JSONResponse:
        """
        Handle sanitization errors.
        
        Args:
            request: FastAPI request object
            exc: Sanitization exception
            
        Returns:
            JSONResponse: Secure error response
        """
        try:
            # Log sanitization failure
            logger.warning(f"Sanitization failed from {request.client.host}: {exc.message}")
            
            response_data = {
                "code": "input_sanitization_error",
                "message": "Input contains invalid or potentially unsafe content",
                "timestamp": datetime.now().isoformat()
            }
            
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content=response_data
            )
            
        except Exception as e:
            logger.error(f"Error in sanitization error handler: {e}")
            return self._create_fallback_error_response()
    
    def handle_generic_exception(self, request: Request, exc: Exception) -> JSONResponse:
        """
        Handle generic exceptions with secure error messages.
        
        Args:
            request: FastAPI request object
            exc: Generic exception
            
        Returns:
            JSONResponse: Secure error response
        """
        try:
            # Log full exception details
            logger.error(f"Unexpected error from {request.client.host}: {exc}")
            if self.enable_debug:
                logger.error(f"Exception traceback: {traceback.format_exc()}")
            
            # Create generic error response (don't expose internal details)
            response_data = {
                "code": "internal_server_error",
                "message": "An unexpected error occurred",
                "timestamp": datetime.now().isoformat()
            }
            
            # Add debug information only in debug mode
            if self.enable_debug:
                response_data["debug_info"] = {
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc)
                }
            
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content=response_data
            )
            
        except Exception as e:
            logger.critical(f"Critical error in exception handler: {e}")
            return self._create_fallback_error_response()
    
    def _extract_error_details(self, exc: Union[ValidationError, RequestValidationError, 
                              PydanticValidationError]) -> Dict[str, Any]:
        """Extract error details from validation exceptions."""
        try:
            if isinstance(exc, RequestValidationError):
                return self._extract_fastapi_errors(exc)
            elif isinstance(exc, PydanticValidationError):
                return self._extract_pydantic_errors(exc)
            elif isinstance(exc, ValidationError):
                return self._extract_custom_errors(exc)
            else:
                return {
                    "error_count": 1,
                    "errors": [{
                        "field": "unknown",
                        "message": str(exc),
                        "type": "validation_error"
                    }]
                }
                
        except Exception as e:
            logger.error(f"Error extracting validation details: {e}")
            return {
                "error_count": 1,
                "errors": [{
                    "field": "unknown",
                    "message": "Validation failed",
                    "type": "extraction_error"
                }]
            }
    
    def _extract_fastapi_errors(self, exc: RequestValidationError) -> Dict[str, Any]:
        """Extract errors from FastAPI RequestValidationError."""
        errors = []
        
        for error in exc.errors():
            field_path = '.'.join(str(x) for x in error['loc']) if error['loc'] else 'root'
            
            # Redact sensitive field values
            input_value = error.get('input')
            if self._is_sensitive_field(field_path):
                input_value = "[REDACTED]"
            elif isinstance(input_value, str) and len(input_value) > 100:
                input_value = input_value[:100] + "..."
            
            error_info = {
                "field": field_path,
                "message": error['msg'],
                "type": error['type'],
                "input": input_value
            }
            
            # Check for security-related errors
            if self._is_security_error(error):
                error_info["security_risk"] = self._classify_security_risk(error)
            
            errors.append(error_info)
        
        return {
            "error_count": len(errors),
            "errors": errors
        }
    
    def _extract_pydantic_errors(self, exc: PydanticValidationError) -> Dict[str, Any]:
        """Extract errors from Pydantic ValidationError."""
        errors = []
        
        for error in exc.errors():
            field_path = '.'.join(str(x) for x in error['loc']) if error['loc'] else 'root'
            
            error_info = {
                "field": field_path,
                "message": error['msg'],
                "type": error['type']
            }
            
            # Add input if available and not sensitive
            if 'input' in error and not self._is_sensitive_field(field_path):
                input_value = error['input']
                if isinstance(input_value, str) and len(input_value) > 100:
                    input_value = input_value[:100] + "..."
                error_info["input"] = input_value
            
            errors.append(error_info)
        
        return {
            "error_count": len(errors),
            "errors": errors
        }
    
    def _extract_custom_errors(self, exc: ValidationError) -> Dict[str, Any]:
        """Extract errors from custom ValidationError."""
        error_info = {
            "field": exc.field,
            "message": exc.message,
            "type": exc.code or "validation_error"
        }
        
        # Add security information if it's a security error
        if isinstance(exc, SecurityValidationError):
            error_info["security_risk"] = exc.security_risk
            error_info["severity"] = exc.severity
        
        return {
            "error_count": 1,
            "errors": [error_info]
        }
    
    def _is_sensitive_field(self, field_name: str) -> bool:
        """Check if field contains sensitive information."""
        field_lower = field_name.lower()
        return any(sensitive in field_lower for sensitive in SENSITIVE_FIELDS)
    
    def _is_security_error(self, error: Dict[str, Any]) -> bool:
        """Check if error is security-related."""
        security_types = [
            'string_pattern_mismatch', 'string_too_short', 'string_too_long',
            'security_sql_injection', 'security_xss', 'security_command_injection',
            'email_invalid', 'url_invalid'
        ]
        return error['type'] in security_types
    
    def _classify_security_risk(self, error: Dict[str, Any]) -> str:
        """Classify the security risk level of an error."""
        error_type = error['type']
        
        if 'sql_injection' in error_type or 'command_injection' in error_type:
            return "injection"
        elif 'xss' in error_type:
            return "xss"
        elif 'pattern_mismatch' in error_type:
            return "format_violation"
        else:
            return "unknown"
    
    def _create_secure_response(self, error_details: Dict[str, Any]) -> Dict[str, Any]:
        """Create secure error response without exposing sensitive information."""
        response = {
            "code": "validation_error",
            "message": "Input validation failed",
            "error_count": error_details["error_count"],
            "timestamp": datetime.now().isoformat()
        }
        
        # Process errors to remove sensitive information
        secure_errors = []
        for error in error_details["errors"]:
            secure_error = {
                "field": error["field"],
                "message": self._sanitize_error_message(error["message"]),
                "type": error["type"]
            }
            
            # Don't include input values for sensitive fields
            if "input" in error and not self._is_sensitive_field(error["field"]):
                secure_error["input"] = error["input"]
            
            secure_errors.append(secure_error)
        
        response["errors"] = secure_errors
        
        return response
    
    def _sanitize_error_message(self, message: str) -> str:
        """Sanitize error message to remove potentially sensitive information."""
        # Remove file paths
        message = re.sub(r'/[^\s]+', '[PATH]', message)
        
        # Remove potential SQL content
        sql_keywords = ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'DROP', 'UNION']
        for keyword in sql_keywords:
            message = re.sub(f'\\b{keyword}\\b', '[SQL]', message, flags=re.IGNORECASE)
        
        # Remove potential script content
        script_patterns = ['<script', 'javascript:', 'vbscript:']
        for pattern in script_patterns:
            message = message.replace(pattern, '[SCRIPT]')
        
        return message
    
    def _log_validation_error(self, request: Request, exc: Exception, 
                            error_details: Dict[str, Any]):
        """Log validation error for monitoring."""
        log_data = {
            "event_type": "validation_error",
            "ip_address": request.client.host,
            "user_agent": request.headers.get("user-agent"),
            "url": str(request.url),
            "method": request.method,
            "error_count": error_details["error_count"],
            "fields": [error["field"] for error in error_details["errors"]],
            "timestamp": datetime.now().isoformat()
        }
        
        logger.warning(f"Validation error: {log_data}")
    
    def _log_security_event(self, request: Request, exc: Exception, 
                          error_details: Dict[str, Any]):
        """Log security validation event."""
        security_errors = [
            error for error in error_details["errors"] 
            if error.get("security_risk")
        ]
        
        log_data = {
            "event_type": "security_validation_error",
            "ip_address": request.client.host,
            "user_agent": request.headers.get("user-agent"),
            "url": str(request.url),
            "method": request.method,
            "security_risks": [error["security_risk"] for error in security_errors],
            "affected_fields": [error["field"] for error in security_errors],
            "timestamp": datetime.now().isoformat()
        }
        
        logger.error(f"Security validation error: {log_data}")
    
    def _log_security_incident(self, request: Request, exc: SecurityValidationError):
        """Log security incident with detailed information."""
        log_data = {
            "event_type": "security_incident",
            "security_risk": exc.security_risk,
            "severity": exc.severity,
            "field": exc.field,
            "ip_address": request.client.host,
            "user_agent": request.headers.get("user-agent"),
            "url": str(request.url),
            "method": request.method,
            "timestamp": datetime.now().isoformat()
        }
        
        logger.error(f"Security incident: {log_data}")
    
    def _create_fallback_error_response(self) -> JSONResponse:
        """Create fallback error response when error handling fails."""
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "code": "internal_server_error",
                "message": "An unexpected error occurred",
                "timestamp": datetime.now().isoformat()
            }
        )


# Convenience functions for FastAPI error handlers

def create_validation_error_handler(enable_debug: bool = False):
    """Create validation error handler for FastAPI application."""
    handler = SecureErrorHandler(enable_debug=enable_debug)
    
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        return handler.handle_validation_error(request, exc)
    
    return validation_error_handler


def create_security_error_handler(enable_debug: bool = False):
    """Create security error handler for FastAPI application."""
    handler = SecureErrorHandler(enable_debug=enable_debug)
    
    async def security_error_handler(request: Request, exc: SecurityValidationError):
        return handler.handle_security_error(request, exc)
    
    return security_error_handler


def create_generic_error_handler(enable_debug: bool = False):
    """Create generic error handler for FastAPI application."""
    handler = SecureErrorHandler(enable_debug=enable_debug)
    
    async def generic_error_handler(request: Request, exc: Exception):
        return handler.handle_generic_exception(request, exc)
    
    return generic_error_handler


# Rate limiting decorator for endpoints
def rate_limit(max_requests: int = 10, window_seconds: int = 60):
    """
    Rate limiting decorator for FastAPI endpoints.
    
    Args:
        max_requests: Maximum requests allowed
        window_seconds: Time window in seconds
    """
    from functools import wraps
    from collections import defaultdict
    from time import time
    
    # In production, use Redis or similar
    request_counts = defaultdict(list)
    
    def decorator(func):
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            client_ip = request.client.host
            current_time = time()
            
            # Clean old requests
            request_counts[client_ip] = [
                req_time for req_time in request_counts[client_ip]
                if current_time - req_time < window_seconds
            ]
            
            # Check rate limit
            if len(request_counts[client_ip]) >= max_requests:
                logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "code": "rate_limit_exceeded",
                        "message": "Too many requests",
                        "retry_after": window_seconds
                    }
                )
            
            # Record request
            request_counts[client_ip].append(current_time)
            
            return await func(request, *args, **kwargs)
        
        return wrapper
    return decorator


import re

# Additional utility functions

def create_user_friendly_error_message(error_type: str, field_name: str) -> str:
    """Create user-friendly error messages."""
    
    friendly_messages = {
        "string_too_short": f"The {field_name} field is too short. Please enter more characters.",
        "string_too_long": f"The {field_name} field is too long. Please enter fewer characters.",
        "email_invalid": "Please enter a valid email address.",
        "url_invalid": "Please enter a valid URL.",
        "password_weak": "Please choose a stronger password that meets the security requirements.",
        "missing": f"The {field_name} field is required.",
        "type_error": f"The {field_name} field has an invalid format.",
    }
    
    return friendly_messages.get(error_type, f"The {field_name} field is invalid.")


def should_log_error(error_type: str, field_name: str) -> bool:
    """Determine if error should be logged based on type and field."""
    
    # Always log security-related errors
    security_types = [
        'security_sql_injection', 'security_xss', 'security_command_injection',
        'security_path_traversal', 'malicious_content'
    ]
    
    if any(sec_type in error_type for sec_type in security_types):
        return True
    
    # Log errors on sensitive fields
    if field_name.lower() in SENSITIVE_FIELDS:
        return True
    
    # Log unusual validation patterns
    unusual_patterns = ['pattern_mismatch', 'custom_validation']
    if any(pattern in error_type for pattern in unusual_patterns):
        return True
    
    return False