"""
Input validation and sanitization for security.

This module provides:
- Input validation against injection attacks
- Data sanitization
- Request validation
- Schema validation with security focus
"""

import re
import html
import urllib.parse
from typing import Any, Dict, List, Optional, Union, Pattern
from datetime import datetime
import logging
import ipaddress
import json
from email_validator import validate_email, EmailNotValidError
import bleach

from pydantic import BaseModel, Field, validator, ValidationError
from fastapi import HTTPException

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Custom validation exception."""
    def __init__(self, field: str, message: str, value: Any = None):
        self.field = field
        self.message = message
        self.value = value
        super().__init__(f"{field}: {message}")


class SecurityRegexPatterns:
    """Security-focused regex patterns."""
    
    # SQL Injection patterns
    SQL_INJECTION = re.compile(
        r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|CREATE|ALTER|EXEC|EXECUTE|SCRIPT|TRUNCATE)\b)|"
        r"(--)|(/\*.*?\*/)|(\x00)|(\x1a)",
        re.IGNORECASE
    )
    
    # XSS patterns
    XSS_PATTERNS = [
        re.compile(r"<script[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL),
        re.compile(r"javascript:", re.IGNORECASE),
        re.compile(r"on\w+\s*=", re.IGNORECASE),
        re.compile(r"<iframe[^>]*>", re.IGNORECASE),
        re.compile(r"<object[^>]*>", re.IGNORECASE),
        re.compile(r"<embed[^>]*>", re.IGNORECASE),
    ]
    
    # Path traversal
    PATH_TRAVERSAL = re.compile(r"(\.\./)|(\.\.\\\)|(%2e%2e)|(%252e%252e)")
    
    # Command injection
    COMMAND_INJECTION = re.compile(r"[;&|`$(){}[\]<>]")
    
    # LDAP injection
    LDAP_INJECTION = re.compile(r"[()&|!*\\]")
    
    # Safe patterns
    SAFE_USERNAME = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
    SAFE_FILENAME = re.compile(r"^[a-zA-Z0-9_.-]{1,255}$")
    SAFE_ALPHANUMERIC = re.compile(r"^[a-zA-Z0-9\s]{1,255}$")
    SAFE_URL = re.compile(
        r"^https?://"
        r"(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|"
        r"localhost|"
        r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"
        r"(?::\d+)?"
        r"(?:/?|[/?]\S+)$",
        re.IGNORECASE
    )


class InputSanitizer:
    """Sanitize input data for security."""
    
    def __init__(self):
        self.patterns = SecurityRegexPatterns()
        self.max_input_length = 10000  # Maximum input length
    
    def sanitize_string(
        self,
        value: str,
        max_length: int = 255,
        allow_html: bool = False
    ) -> str:
        """Sanitize string input."""
        if not isinstance(value, str):
            raise ValidationError("input", "Must be a string", value)
        
        # Length check
        if len(value) > max_length:
            raise ValidationError(
                "input",
                f"Exceeds maximum length of {max_length}",
                value
            )
        
        # Remove null bytes
        value = value.replace('\x00', '')
        
        # Strip whitespace
        value = value.strip()
        
        # HTML sanitization
        if not allow_html:
            value = html.escape(value)
        else:
            # Use bleach for safe HTML
            value = bleach.clean(
                value,
                tags=['p', 'br', 'strong', 'em', 'u', 'a'],
                attributes={'a': ['href', 'title']},
                strip=True
            )
        
        return value
    
    def sanitize_email(self, email: str) -> str:
        """Sanitize and validate email."""
        try:
            # Use email-validator for comprehensive validation
            valid = validate_email(email)
            return valid.email
        except EmailNotValidError as e:
            raise ValidationError("email", str(e), email)
    
    def sanitize_username(self, username: str) -> str:
        """Sanitize username."""
        username = self.sanitize_string(username, max_length=32)
        
        if not self.patterns.SAFE_USERNAME.match(username):
            raise ValidationError(
                "username",
                "Must contain only letters, numbers, dots, hyphens, and underscores (3-32 chars)",
                username
            )
        
        return username
    
    def sanitize_filename(self, filename: str) -> str:
        """Sanitize filename."""
        # Remove path components
        filename = filename.split('/')[-1].split('\\')[-1]
        
        # Sanitize
        filename = self.sanitize_string(filename, max_length=255)
        
        if not self.patterns.SAFE_FILENAME.match(filename):
            raise ValidationError(
                "filename",
                "Invalid filename format",
                filename
            )
        
        # Check for double extensions (potential bypass)
        if filename.count('.') > 1:
            raise ValidationError(
                "filename",
                "Multiple extensions not allowed",
                filename
            )
        
        return filename
    
    def sanitize_url(self, url: str) -> str:
        """Sanitize and validate URL."""
        url = self.sanitize_string(url, max_length=2048)
        
        # Parse and validate
        try:
            parsed = urllib.parse.urlparse(url)
            
            # Check scheme
            if parsed.scheme not in ['http', 'https']:
                raise ValidationError(
                    "url",
                    "Only HTTP(S) URLs allowed",
                    url
                )
            
            # Check for suspicious patterns
            if any(pattern in url.lower() for pattern in [
                'javascript:', 'data:', 'vbscript:', 'file:'
            ]):
                raise ValidationError(
                    "url",
                    "Suspicious URL pattern detected",
                    url
                )
            
            # Reconstruct URL to ensure proper encoding
            return urllib.parse.urlunparse(parsed)
            
        except Exception as e:
            raise ValidationError("url", f"Invalid URL: {str(e)}", url)
    
    def sanitize_json(self, json_str: str) -> Dict[str, Any]:
        """Sanitize JSON input."""
        try:
            # Parse JSON
            data = json.loads(json_str)
            
            # Recursively sanitize
            return self._sanitize_dict(data)
            
        except json.JSONDecodeError as e:
            raise ValidationError("json", f"Invalid JSON: {str(e)}", json_str)
    
    def _sanitize_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively sanitize dictionary."""
        sanitized = {}
        
        for key, value in data.items():
            # Sanitize key
            key = self.sanitize_string(str(key), max_length=255)
            
            # Sanitize value based on type
            if isinstance(value, str):
                sanitized[key] = self.sanitize_string(value)
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_dict(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    self._sanitize_dict(item) if isinstance(item, dict)
                    else self.sanitize_string(str(item)) if isinstance(item, str)
                    else item
                    for item in value
                ]
            else:
                sanitized[key] = value
        
        return sanitized


class SecurityValidator:
    """Validate input for security threats."""
    
    def __init__(self):
        self.patterns = SecurityRegexPatterns()
        self.sanitizer = InputSanitizer()
    
    def check_sql_injection(self, value: str) -> bool:
        """Check for SQL injection patterns."""
        if self.patterns.SQL_INJECTION.search(value):
            logger.warning(f"SQL injection pattern detected: {value[:100]}")
            return False
        return True
    
    def check_xss(self, value: str) -> bool:
        """Check for XSS patterns."""
        for pattern in self.patterns.XSS_PATTERNS:
            if pattern.search(value):
                logger.warning(f"XSS pattern detected: {value[:100]}")
                return False
        return True
    
    def check_path_traversal(self, path: str) -> bool:
        """Check for path traversal attempts."""
        if self.patterns.PATH_TRAVERSAL.search(path):
            logger.warning(f"Path traversal detected: {path}")
            return False
        return True
    
    def check_command_injection(self, value: str) -> bool:
        """Check for command injection patterns."""
        if self.patterns.COMMAND_INJECTION.search(value):
            logger.warning(f"Command injection pattern detected: {value[:100]}")
            return False
        return True
    
    def validate_ip_address(self, ip: str) -> bool:
        """Validate IP address."""
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False
    
    def validate_port(self, port: Union[int, str]) -> bool:
        """Validate port number."""
        try:
            port_num = int(port)
            return 1 <= port_num <= 65535
        except (ValueError, TypeError):
            return False
    
    def validate_password_strength(
        self,
        password: str,
        min_length: int = 12,
        require_uppercase: bool = True,
        require_lowercase: bool = True,
        require_digits: bool = True,
        require_special: bool = True
    ) -> Tuple[bool, Optional[str]]:
        """Validate password strength."""
        if len(password) < min_length:
            return False, f"Password must be at least {min_length} characters long"
        
        if require_uppercase and not re.search(r"[A-Z]", password):
            return False, "Password must contain at least one uppercase letter"
        
        if require_lowercase and not re.search(r"[a-z]", password):
            return False, "Password must contain at least one lowercase letter"
        
        if require_digits and not re.search(r"\d", password):
            return False, "Password must contain at least one digit"
        
        if require_special and not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            return False, "Password must contain at least one special character"
        
        # Check for common patterns
        if any(pattern in password.lower() for pattern in [
            "password", "123456", "qwerty", "admin", "letmein"
        ]):
            return False, "Password contains common patterns"
        
        return True, None


class RequestValidator:
    """Validate HTTP requests for security."""
    
    def __init__(self):
        self.validator = SecurityValidator()
        self.sanitizer = InputSanitizer()
        self.max_body_size = 10 * 1024 * 1024  # 10MB
        self.max_header_size = 8192  # 8KB
    
    def validate_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Validate and sanitize HTTP headers."""
        sanitized_headers = {}
        
        for name, value in headers.items():
            # Check header size
            if len(name) + len(value) > self.max_header_size:
                raise ValidationError(
                    "header",
                    f"Header {name} exceeds maximum size"
                )
            
            # Sanitize header name
            if not re.match(r"^[a-zA-Z0-9-]+$", name):
                raise ValidationError(
                    "header",
                    f"Invalid header name: {name}"
                )
            
            # Sanitize header value
            if '\r' in value or '\n' in value:
                raise ValidationError(
                    "header",
                    f"Header {name} contains newline characters"
                )
            
            sanitized_headers[name] = value
        
        return sanitized_headers
    
    def validate_query_params(
        self,
        params: Dict[str, Union[str, List[str]]]
    ) -> Dict[str, Union[str, List[str]]]:
        """Validate query parameters."""
        validated = {}
        
        for key, value in params.items():
            # Validate key
            if not self.validator.check_sql_injection(key):
                raise ValidationError("query_param", f"Suspicious key: {key}")
            
            # Validate value(s)
            if isinstance(value, list):
                validated[key] = [
                    self._validate_param_value(v) for v in value
                ]
            else:
                validated[key] = self._validate_param_value(value)
        
        return validated
    
    def _validate_param_value(self, value: str) -> str:
        """Validate individual parameter value."""
        # Check for injection attacks
        if not self.validator.check_sql_injection(value):
            raise ValidationError("query_param", "SQL injection detected", value)
        
        if not self.validator.check_xss(value):
            raise ValidationError("query_param", "XSS detected", value)
        
        # Sanitize
        return self.sanitizer.sanitize_string(value, max_length=1024)
    
    def validate_json_body(
        self,
        body: Dict[str, Any],
        schema: Optional[BaseModel] = None
    ) -> Dict[str, Any]:
        """Validate JSON request body."""
        # Size check
        body_str = json.dumps(body)
        if len(body_str) > self.max_body_size:
            raise ValidationError(
                "body",
                f"Request body exceeds {self.max_body_size} bytes"
            )
        
        # Schema validation
        if schema:
            try:
                validated = schema(**body)
                return validated.dict()
            except ValidationError as e:
                raise ValidationError("body", str(e))
        
        # Manual validation
        return self.sanitizer._sanitize_dict(body)
    
    def validate_file_upload(
        self,
        filename: str,
        content_type: str,
        content: bytes,
        allowed_types: List[str] = None,
        max_size: int = None
    ) -> bool:
        """Validate file upload."""
        # Sanitize filename
        safe_filename = self.sanitizer.sanitize_filename(filename)
        
        # Check file size
        if max_size and len(content) > max_size:
            raise ValidationError(
                "file",
                f"File exceeds maximum size of {max_size} bytes"
            )
        
        # Check content type
        if allowed_types and content_type not in allowed_types:
            raise ValidationError(
                "file",
                f"Content type {content_type} not allowed"
            )
        
        # Check for malicious content
        if b"<?php" in content or b"<script" in content:
            raise ValidationError(
                "file",
                "Potentially malicious content detected"
            )
        
        return True


# Pydantic models for request validation

class SecureBaseModel(BaseModel):
    """Base model with security validations."""
    
    class Config:
        # Prevent extra fields
        extra = "forbid"
        # Validate on assignment
        validate_assignment = True
        # Use enum values
        use_enum_values = True
    
    @validator("*", pre=True)
    def sanitize_strings(cls, v):
        """Automatically sanitize string fields."""
        if isinstance(v, str):
            sanitizer = InputSanitizer()
            return sanitizer.sanitize_string(v)
        return v


class SecureUserInput(SecureBaseModel):
    """Secure user input model."""
    
    username: str = Field(..., min_length=3, max_length=32)
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=12, max_length=128)
    
    @validator("username")
    def validate_username(cls, v):
        sanitizer = InputSanitizer()
        return sanitizer.sanitize_username(v)
    
    @validator("email")
    def validate_email(cls, v):
        sanitizer = InputSanitizer()
        return sanitizer.sanitize_email(v)
    
    @validator("password")
    def validate_password(cls, v):
        validator = SecurityValidator()
        valid, message = validator.validate_password_strength(v)
        if not valid:
            raise ValueError(message)
        return v


# Utility functions

def validate_and_sanitize_input(
    data: Dict[str, Any],
    schema: BaseModel
) -> Dict[str, Any]:
    """Validate and sanitize input against schema."""
    validator = RequestValidator()
    return validator.validate_json_body(data, schema)


def check_injection_attacks(value: str) -> bool:
    """Check value for common injection attacks."""
    validator = SecurityValidator()
    
    return all([
        validator.check_sql_injection(value),
        validator.check_xss(value),
        validator.check_path_traversal(value),
        validator.check_command_injection(value)
    ])