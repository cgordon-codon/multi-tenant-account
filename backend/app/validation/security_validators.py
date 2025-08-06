"""
Advanced Pydantic validators with security focus.
"""

import re
import json
from typing import Any, Dict, List, Optional, Type, Union
from pydantic import field_validator, model_validator, ValidationInfo
from pydantic_core import PydanticCustomError
import logging

from .core import SecurityValidationError
from .sanitizers import (
    sanitize_html, sanitize_sql, sanitize_email, sanitize_url,
    sanitize_phone, normalize_unicode, sanitize_filename
)
from .validators import (
    validate_password_strength, validate_email_security,
    validate_url_security, validate_phone_security, validate_file_upload
)

logger = logging.getLogger(__name__)


class SecurityStringValidator:
    """Security-focused string validator."""
    
    @classmethod
    def validate_secure_string(cls, v: Any, field_name: str = "field",
                             allow_html: bool = False, max_length: int = 1000,
                             min_length: int = 0, pattern: Optional[str] = None) -> str:
        """
        Validate and sanitize string input with security checks.
        
        Args:
            v: Input value to validate
            field_name: Name of the field being validated
            allow_html: Whether to allow HTML content
            max_length: Maximum string length
            min_length: Minimum string length
            pattern: Optional regex pattern to match
            
        Returns:
            Sanitized string
            
        Raises:
            PydanticCustomError: If validation fails
        """
        if v is None:
            if min_length > 0:
                raise PydanticCustomError(
                    'string_required',
                    f'{field_name} is required',
                    {'field': field_name}
                )
            return ""
        
        if not isinstance(v, str):
            # Try to convert to string
            try:
                v = str(v)
            except Exception:
                raise PydanticCustomError(
                    'string_type',
                    f'{field_name} must be a string',
                    {'field': field_name, 'input': v}
                )
        
        # Normalize Unicode
        try:
            normalized = normalize_unicode(v)
        except Exception as e:
            logger.warning(f"Unicode normalization failed for {field_name}: {e}")
            normalized = v
        
        # Length validation
        if len(normalized) < min_length:
            raise PydanticCustomError(
                'string_too_short',
                f'{field_name} must be at least {min_length} characters long',
                {'field': field_name, 'min_length': min_length, 'actual_length': len(normalized)}
            )
        
        if len(normalized) > max_length:
            raise PydanticCustomError(
                'string_too_long',
                f'{field_name} must be no more than {max_length} characters long',
                {'field': field_name, 'max_length': max_length, 'actual_length': len(normalized)}
            )
        
        # Sanitization
        try:
            if allow_html:
                sanitized = sanitize_html(normalized, escape_all=False)
            else:
                sanitized = sanitize_html(normalized, escape_all=True)
        except Exception as e:
            raise PydanticCustomError(
                'string_sanitization_failed',
                f'{field_name} contains invalid content: {str(e)}',
                {'field': field_name, 'error': str(e)}
            )
        
        # Pattern validation
        if pattern and not re.match(pattern, sanitized):
            raise PydanticCustomError(
                'string_pattern_mismatch',
                f'{field_name} does not match required pattern',
                {'field': field_name, 'pattern': pattern}
            )
        
        # Additional security checks
        cls._check_security_patterns(sanitized, field_name)
        
        return sanitized
    
    @classmethod
    def _check_security_patterns(cls, value: str, field_name: str):
        """Check for common security vulnerabilities in strings."""
        
        # SQL injection patterns
        sql_patterns = [
            r'\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|UNION)\b',
            r'(;|\-\-|\/\*|\*\/)',
            r'(\b(OR|AND)\s+\d+\s*=\s*\d+)',
        ]
        
        for pattern in sql_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                raise PydanticCustomError(
                    'security_sql_injection',
                    f'{field_name} contains potentially malicious SQL content',
                    {'field': field_name, 'security_risk': 'sql_injection'}
                )
        
        # Command injection patterns
        command_patterns = [
            r'[;&|`$(){}[\]\\]',
            r'\b(cat|ls|pwd|whoami|rm|mv|cp|chmod|sudo|su)\b',
        ]
        
        for pattern in command_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                raise PydanticCustomError(
                    'security_command_injection',
                    f'{field_name} contains potentially malicious command content',
                    {'field': field_name, 'security_risk': 'command_injection'}
                )
        
        # Path traversal patterns
        path_patterns = [
            r'\.\.\/',
            r'\.\.\\\\',
            r'%2e%2e%2f',
        ]
        
        for pattern in path_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                raise PydanticCustomError(
                    'security_path_traversal',
                    f'{field_name} contains potentially malicious path content',
                    {'field': field_name, 'security_risk': 'path_traversal'}
                )


class SecurityEmailValidator:
    """Security-focused email validator."""
    
    @classmethod
    def validate_secure_email(cls, v: Any, field_name: str = "email",
                            check_disposable: bool = True) -> str:
        """
        Validate email with comprehensive security checks.
        
        Args:
            v: Email value to validate
            field_name: Name of the field being validated
            check_disposable: Whether to check for disposable email providers
            
        Returns:
            Sanitized email address
            
        Raises:
            PydanticCustomError: If validation fails
        """
        if v is None:
            raise PydanticCustomError(
                'email_required',
                f'{field_name} is required',
                {'field': field_name}
            )
        
        if not isinstance(v, str):
            raise PydanticCustomError(
                'email_type',
                f'{field_name} must be a string',
                {'field': field_name, 'input': v}
            )
        
        # Validate with security checks
        result = validate_email_security(v, check_disposable=check_disposable)
        
        if not result.is_valid:
            error = result.errors[0]
            raise PydanticCustomError(
                'email_invalid',
                error.message,
                {'field': field_name, 'input': v}
            )
        
        # Log warnings
        for warning in result.warnings:
            logger.warning(f"Email validation warning for {field_name}: {warning}")
        
        return result.sanitized_value


class SecurityUrlValidator:
    """Security-focused URL validator."""
    
    @classmethod
    def validate_secure_url(cls, v: Any, field_name: str = "url",
                          allowed_schemes: Optional[List[str]] = None,
                          allowed_domains: Optional[List[str]] = None) -> str:
        """
        Validate URL with comprehensive security checks.
        
        Args:
            v: URL value to validate
            field_name: Name of the field being validated
            allowed_schemes: List of allowed URL schemes
            allowed_domains: List of allowed domains
            
        Returns:
            Sanitized URL
            
        Raises:
            PydanticCustomError: If validation fails
        """
        if v is None:
            raise PydanticCustomError(
                'url_required',
                f'{field_name} is required',
                {'field': field_name}
            )
        
        if not isinstance(v, str):
            raise PydanticCustomError(
                'url_type',
                f'{field_name} must be a string',
                {'field': field_name, 'input': v}
            )
        
        # Validate with security checks
        result = validate_url_security(v, allowed_domains=allowed_domains)
        
        if not result.is_valid:
            error = result.errors[0]
            raise PydanticCustomError(
                'url_invalid',
                error.message,
                {'field': field_name, 'input': v}
            )
        
        # Log warnings
        for warning in result.warnings:
            logger.warning(f"URL validation warning for {field_name}: {warning}")
        
        return result.sanitized_value


class SecurityFileValidator:
    """Security-focused file validator."""
    
    @classmethod
    def validate_secure_file(cls, v: Any, field_name: str = "file",
                           max_size: int = 10 * 1024 * 1024,  # 10MB
                           allowed_types: Optional[List[str]] = None,
                           allowed_extensions: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Validate file upload with comprehensive security checks.
        
        Args:
            v: File data (dict with 'content', 'filename', 'content_type')
            field_name: Name of the field being validated
            max_size: Maximum file size in bytes
            allowed_types: List of allowed MIME types
            allowed_extensions: List of allowed file extensions
            
        Returns:
            Validated file information
            
        Raises:
            PydanticCustomError: If validation fails
        """
        if v is None:
            raise PydanticCustomError(
                'file_required',
                f'{field_name} is required',
                {'field': field_name}
            )
        
        if not isinstance(v, dict):
            raise PydanticCustomError(
                'file_type',
                f'{field_name} must be a file object',
                {'field': field_name, 'input': type(v)}
            )
        
        # Extract file information
        try:
            file_content = v.get('content', b'')
            filename = v.get('filename', 'unknown')
            content_type = v.get('content_type', 'application/octet-stream')
            
            if isinstance(file_content, str):
                file_content = file_content.encode('utf-8')
            
        except Exception as e:
            raise PydanticCustomError(
                'file_extraction_failed',
                f'{field_name} file information extraction failed: {str(e)}',
                {'field': field_name, 'error': str(e)}
            )
        
        # Validate with security checks
        result = validate_file_upload(
            file_content, filename, content_type,
            max_size=max_size, allowed_types=allowed_types
        )
        
        if not result.is_valid:
            error = result.errors[0]
            raise PydanticCustomError(
                'file_invalid',
                error.message,
                {'field': field_name, 'filename': filename}
            )
        
        # Extension validation (if specified)
        if allowed_extensions:
            from pathlib import Path
            file_ext = Path(filename).suffix.lower()
            if file_ext not in [ext.lower() for ext in allowed_extensions]:
                raise PydanticCustomError(
                    'file_extension_not_allowed',
                    f'{field_name} extension {file_ext} is not allowed',
                    {'field': field_name, 'extension': file_ext, 'allowed': allowed_extensions}
                )
        
        # Log warnings
        for warning in result.warnings:
            logger.warning(f"File validation warning for {field_name}: {warning}")
        
        return result.sanitized_value


class SecurityPasswordValidator:
    """Security-focused password validator."""
    
    @classmethod
    def validate_secure_password(cls, v: Any, field_name: str = "password",
                               username: Optional[str] = None,
                               email: Optional[str] = None,
                               is_admin: bool = False) -> str:
        """
        Validate password with comprehensive security checks.
        
        Args:
            v: Password value to validate
            field_name: Name of the field being validated
            username: Username to check for similarity
            email: Email to check for similarity
            is_admin: Whether this is an admin password
            
        Returns:
            Validated password (unchanged)
            
        Raises:
            PydanticCustomError: If validation fails
        """
        if v is None:
            raise PydanticCustomError(
                'password_required',
                f'{field_name} is required',
                {'field': field_name}
            )
        
        if not isinstance(v, str):
            raise PydanticCustomError(
                'password_type',
                f'{field_name} must be a string',
                {'field': field_name, 'input': type(v)}
            )
        
        # Validate with security checks
        result = validate_password_strength(
            v, username=username, email=email, is_admin=is_admin
        )
        
        if not result.is_valid:
            error = result.errors[0]
            raise PydanticCustomError(
                'password_weak',
                error.message,
                {'field': field_name, 'strength': result.sanitized_value.get('strength', 'unknown')}
            )
        
        # Log warnings
        for warning in result.warnings:
            logger.warning(f"Password validation warning for {field_name}: {warning}")
        
        return v  # Return original password (don't sanitize passwords)


class SecurityJSONValidator:
    """Security-focused JSON validator."""
    
    @classmethod
    def validate_secure_json(cls, v: Any, field_name: str = "json_data",
                           max_depth: int = 10, max_size: int = 1024 * 1024) -> Any:
        """
        Validate JSON with security checks.
        
        Args:
            v: JSON value to validate
            field_name: Name of the field being validated
            max_depth: Maximum nesting depth
            max_size: Maximum JSON size in bytes
            
        Returns:
            Sanitized JSON value
            
        Raises:
            PydanticCustomError: If validation fails
        """
        if v is None:
            return None
        
        # Convert to JSON string for size check
        try:
            if isinstance(v, str):
                json_str = v
                # Parse to validate format
                json.loads(json_str)
            else:
                json_str = json.dumps(v)
        except (json.JSONDecodeError, TypeError) as e:
            raise PydanticCustomError(
                'json_invalid',
                f'{field_name} contains invalid JSON: {str(e)}',
                {'field': field_name, 'error': str(e)}
            )
        
        # Size validation
        if len(json_str.encode('utf-8')) > max_size:
            raise PydanticCustomError(
                'json_too_large',
                f'{field_name} JSON size exceeds maximum of {max_size} bytes',
                {'field': field_name, 'max_size': max_size}
            )
        
        # Depth validation
        try:
            cls._validate_json_depth(v if not isinstance(v, str) else json.loads(v), max_depth)
        except Exception as e:
            raise PydanticCustomError(
                'json_too_deep',
                f'{field_name} JSON nesting exceeds maximum depth of {max_depth}',
                {'field': field_name, 'max_depth': max_depth}
            )
        
        # Sanitize JSON content
        try:
            from .sanitizers import sanitize_json_input
            sanitized = sanitize_json_input(v)
            return sanitized
        except Exception as e:
            raise PydanticCustomError(
                'json_sanitization_failed',
                f'{field_name} JSON sanitization failed: {str(e)}',
                {'field': field_name, 'error': str(e)}
            )
    
    @classmethod
    def _validate_json_depth(cls, obj: Any, max_depth: int, current_depth: int = 0):
        """Recursively validate JSON depth."""
        if current_depth > max_depth:
            raise ValueError(f"JSON nesting exceeds maximum depth of {max_depth}")
        
        if isinstance(obj, dict):
            for value in obj.values():
                cls._validate_json_depth(value, max_depth, current_depth + 1)
        elif isinstance(obj, list):
            for item in obj:
                cls._validate_json_depth(item, max_depth, current_depth + 1)


# Convenience validator functions for Pydantic models

def secure_string_validator(min_length: int = 0, max_length: int = 1000,
                          pattern: Optional[str] = None, allow_html: bool = False):
    """Create a secure string validator."""
    def validator(v: Any, info: ValidationInfo) -> str:
        field_name = info.field_name or "field"
        return SecurityStringValidator.validate_secure_string(
            v, field_name=field_name, min_length=min_length,
            max_length=max_length, pattern=pattern, allow_html=allow_html
        )
    return validator


def secure_email_validator(check_disposable: bool = True):
    """Create a secure email validator."""
    def validator(v: Any, info: ValidationInfo) -> str:
        field_name = info.field_name or "email"
        return SecurityEmailValidator.validate_secure_email(
            v, field_name=field_name, check_disposable=check_disposable
        )
    return validator


def secure_url_validator(allowed_schemes: Optional[List[str]] = None,
                        allowed_domains: Optional[List[str]] = None):
    """Create a secure URL validator."""
    def validator(v: Any, info: ValidationInfo) -> str:
        field_name = info.field_name or "url"
        return SecurityUrlValidator.validate_secure_url(
            v, field_name=field_name, allowed_schemes=allowed_schemes,
            allowed_domains=allowed_domains
        )
    return validator


def secure_password_validator(is_admin: bool = False):
    """Create a secure password validator."""
    def validator(v: Any, info: ValidationInfo) -> str:
        field_name = info.field_name or "password"
        # Get username and email from the model context if available
        username = getattr(info.data, 'username', None) if info.data else None
        email = getattr(info.data, 'email', None) if info.data else None
        
        return SecurityPasswordValidator.validate_secure_password(
            v, field_name=field_name, username=username, email=email, is_admin=is_admin
        )
    return validator


def secure_json_validator(max_depth: int = 10, max_size: int = 1024 * 1024):
    """Create a secure JSON validator."""
    def validator(v: Any, info: ValidationInfo) -> Any:
        field_name = info.field_name or "json_data"
        return SecurityJSONValidator.validate_secure_json(
            v, field_name=field_name, max_depth=max_depth, max_size=max_size
        )
    return validator