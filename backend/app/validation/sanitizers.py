"""
Comprehensive sanitization functions for preventing injection attacks.
"""

import re
import html
import json
import unicodedata
import urllib.parse
from typing import Any, Optional, Union, Dict, List
from pathlib import Path
import logging

from .core import SanitizationError

logger = logging.getLogger(__name__)

# Security patterns
SQL_INJECTION_PATTERNS = [
    r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|UNION|SCRIPT)\b)",
    r"(;|\-\-|\/\*|\*\/)",
    r"(\b(OR|AND)\s+\d+\s*=\s*\d+)",
    r"(\'\s*(OR|AND)\s+\'.+\'\s*=\s*\')",
    r"(\bUNION\s+SELECT\b)",
    r"(\bEXEC\s*\(\s*@)",
]

XSS_PATTERNS = [
    r"<script[^>]*>.*?</script>",
    r"javascript:",
    r"vbscript:",
    r"onload\s*=",
    r"onerror\s*=",
    r"onclick\s*=",
    r"onmouseover\s*=",
    r"<iframe[^>]*>.*?</iframe>",
    r"<object[^>]*>.*?</object>",
    r"<embed[^>]*>.*?</embed>",
]

COMMAND_INJECTION_PATTERNS = [
    r"[;&|`$(){}[\]\\]",
    r"\b(cat|ls|pwd|whoami|id|uname|ps|kill|rm|mv|cp|chmod|chown|sudo|su)\b",
    r"(>|<|>>|<<|\|)",
    r"(\$\w+|\${[^}]+})",
]

PATH_TRAVERSAL_PATTERNS = [
    r"\.\./",
    r"\.\.\\",
    r"%2e%2e%2f",
    r"%2e%2e%5c",
    r"\\/",
    r"\\\\",
]


def sanitize_html(value: str, allow_tags: Optional[List[str]] = None, 
                  escape_all: bool = True) -> str:
    """
    Sanitize HTML content to prevent XSS attacks.
    
    Args:
        value: HTML content to sanitize
        allow_tags: List of allowed HTML tags (if None, all tags are stripped)
        escape_all: If True, escape all HTML entities
        
    Returns:
        Sanitized HTML content
        
    Raises:
        SanitizationError: If sanitization fails
    """
    if not isinstance(value, str):
        raise SanitizationError("HTML sanitization requires string input")
    
    try:
        # Check for XSS patterns
        for pattern in XSS_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(f"XSS pattern detected and blocked: {pattern}")
                raise SanitizationError(
                    "Potentially malicious HTML content detected",
                    original_value=value[:100] + "..." if len(value) > 100 else value
                )
        
        if escape_all:
            # Escape all HTML entities
            sanitized = html.escape(value, quote=True)
        else:
            # Basic HTML escaping
            sanitized = value.replace('<', '&lt;').replace('>', '&gt;')
            
        # Remove script tags and event handlers even after escaping
        sanitized = re.sub(r'&lt;script[^&]*&gt;.*?&lt;/script&gt;', '', sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r'on\w+\s*=\s*["\'][^"\']*["\']', '', sanitized, flags=re.IGNORECASE)
        
        return sanitized
        
    except Exception as e:
        raise SanitizationError(f"HTML sanitization failed: {str(e)}")


def sanitize_sql(value: str, allow_quotes: bool = False) -> str:
    """
    Sanitize input to prevent SQL injection attacks.
    
    Args:
        value: Input to sanitize
        allow_quotes: Whether to allow single quotes (should be False for most cases)
        
    Returns:
        Sanitized string
        
    Raises:
        SanitizationError: If potentially malicious content is detected
    """
    if not isinstance(value, str):
        raise SanitizationError("SQL sanitization requires string input")
    
    try:
        # Check for SQL injection patterns
        for pattern in SQL_INJECTION_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(f"SQL injection pattern detected: {pattern}")
                raise SanitizationError(
                    "Potentially malicious SQL content detected",
                    original_value=value[:100] + "..." if len(value) > 100 else value
                )
        
        # Escape single quotes if not allowed
        if not allow_quotes:
            sanitized = value.replace("'", "''")
        else:
            sanitized = value
            
        # Remove dangerous SQL keywords and characters
        sanitized = re.sub(r'\b(EXEC|EXECUTE|SP_|XP_)\b', '', sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r'[;<>]', '', sanitized)
        
        return sanitized.strip()
        
    except Exception as e:
        raise SanitizationError(f"SQL sanitization failed: {str(e)}")


def sanitize_command(value: str) -> str:
    """
    Sanitize input to prevent command injection attacks.
    
    Args:
        value: Input to sanitize
        
    Returns:
        Sanitized string
        
    Raises:
        SanitizationError: If potentially malicious content is detected
    """
    if not isinstance(value, str):
        raise SanitizationError("Command sanitization requires string input")
    
    try:
        # Check for command injection patterns
        for pattern in COMMAND_INJECTION_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(f"Command injection pattern detected: {pattern}")
                raise SanitizationError(
                    "Potentially malicious command content detected",
                    original_value=value[:100] + "..." if len(value) > 100 else value
                )
        
        # Remove dangerous characters
        sanitized = re.sub(r'[;&|`$(){}\[\]\\<>]', '', value)
        sanitized = re.sub(r'\s+', ' ', sanitized)  # Normalize whitespace
        
        return sanitized.strip()
        
    except Exception as e:
        raise SanitizationError(f"Command sanitization failed: {str(e)}")


def sanitize_path(value: str, allow_absolute: bool = False) -> str:
    """
    Sanitize file path to prevent path traversal attacks.
    
    Args:
        value: File path to sanitize
        allow_absolute: Whether to allow absolute paths
        
    Returns:
        Sanitized path
        
    Raises:
        SanitizationError: If potentially malicious path is detected
    """
    if not isinstance(value, str):
        raise SanitizationError("Path sanitization requires string input")
    
    try:
        # Check for path traversal patterns
        for pattern in PATH_TRAVERSAL_PATTERNS:
            if re.search(pattern, value):
                logger.warning(f"Path traversal pattern detected: {pattern}")
                raise SanitizationError(
                    "Potentially malicious path detected",
                    original_value=value
                )
        
        # Normalize path
        sanitized_path = Path(value).as_posix()
        
        # Check if it's an absolute path
        if sanitized_path.startswith('/') and not allow_absolute:
            raise SanitizationError("Absolute paths not allowed")
        
        # Remove dangerous path components
        path_parts = [part for part in sanitized_path.split('/') if part and part != '..']
        sanitized = '/'.join(path_parts)
        
        return sanitized
        
    except Exception as e:
        raise SanitizationError(f"Path sanitization failed: {str(e)}")


def sanitize_email(value: str) -> str:
    """
    Sanitize email address.
    
    Args:
        value: Email address to sanitize
        
    Returns:
        Sanitized email
        
    Raises:
        SanitizationError: If email format is invalid
    """
    if not isinstance(value, str):
        raise SanitizationError("Email sanitization requires string input")
    
    try:
        # Basic email format validation
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, value):
            raise SanitizationError("Invalid email format")
        
        # Check for dangerous characters
        dangerous_chars = ['<', '>', '"', "'", '&', ';', '|', '`']
        if any(char in value for char in dangerous_chars):
            raise SanitizationError("Email contains dangerous characters")
        
        # Normalize and lowercase domain
        local, domain = value.rsplit('@', 1)
        sanitized = f"{local}@{domain.lower()}"
        
        return sanitized.strip()
        
    except Exception as e:
        raise SanitizationError(f"Email sanitization failed: {str(e)}")


def sanitize_url(value: str, allowed_schemes: Optional[List[str]] = None) -> str:
    """
    Sanitize URL to prevent malicious redirects and injections.
    
    Args:
        value: URL to sanitize
        allowed_schemes: List of allowed URL schemes (default: ['http', 'https'])
        
    Returns:
        Sanitized URL
        
    Raises:
        SanitizationError: If URL is malicious or invalid
    """
    if not isinstance(value, str):
        raise SanitizationError("URL sanitization requires string input")
    
    if allowed_schemes is None:
        allowed_schemes = ['http', 'https']
    
    try:
        # Parse URL
        parsed = urllib.parse.urlparse(value)
        
        # Check scheme
        if parsed.scheme.lower() not in allowed_schemes:
            raise SanitizationError(f"URL scheme '{parsed.scheme}' not allowed")
        
        # Check for dangerous schemes
        dangerous_schemes = ['javascript', 'vbscript', 'data', 'file']
        if parsed.scheme.lower() in dangerous_schemes:
            raise SanitizationError("Dangerous URL scheme detected")
        
        # Check for malicious patterns
        full_url = value.lower()
        if any(pattern in full_url for pattern in ['javascript:', 'vbscript:', 'data:']):
            raise SanitizationError("Malicious URL pattern detected")
        
        # Reconstruct URL to normalize it
        sanitized = urllib.parse.urlunparse(parsed)
        
        return sanitized
        
    except urllib.parse.InvalidURL as e:
        raise SanitizationError(f"Invalid URL format: {str(e)}")
    except Exception as e:
        raise SanitizationError(f"URL sanitization failed: {str(e)}")


def sanitize_phone(value: str) -> str:
    """
    Sanitize phone number.
    
    Args:
        value: Phone number to sanitize
        
    Returns:
        Sanitized phone number
        
    Raises:
        SanitizationError: If phone format is invalid
    """
    if not isinstance(value, str):
        raise SanitizationError("Phone sanitization requires string input")
    
    try:
        # Remove all non-digit characters except + at the beginning
        sanitized = re.sub(r'[^\d+]', '', value)
        
        # Ensure + is only at the beginning
        if '+' in sanitized[1:]:
            sanitized = sanitized[0] + sanitized[1:].replace('+', '')
        
        # Basic validation
        if sanitized.startswith('+'):
            if len(sanitized) < 8 or len(sanitized) > 16:
                raise SanitizationError("Invalid international phone number length")
        else:
            if len(sanitized) < 7 or len(sanitized) > 15:
                raise SanitizationError("Invalid phone number length")
        
        return sanitized
        
    except Exception as e:
        raise SanitizationError(f"Phone sanitization failed: {str(e)}")


def normalize_unicode(value: str, form: str = 'NFKC') -> str:
    """
    Normalize Unicode string to prevent encoding-based attacks.
    
    Args:
        value: String to normalize
        form: Unicode normalization form (NFKC, NFKD, NFC, NFD)
        
    Returns:
        Normalized string
        
    Raises:
        SanitizationError: If normalization fails
    """
    if not isinstance(value, str):
        raise SanitizationError("Unicode normalization requires string input")
    
    try:
        # Normalize Unicode
        normalized = unicodedata.normalize(form, value)
        
        # Remove dangerous Unicode characters
        dangerous_categories = ['Cc', 'Cf', 'Co', 'Cs']  # Control characters
        filtered = ''.join(
            char for char in normalized 
            if unicodedata.category(char) not in dangerous_categories
        )
        
        return filtered
        
    except Exception as e:
        raise SanitizationError(f"Unicode normalization failed: {str(e)}")


def sanitize_filename(value: str, max_length: int = 255) -> str:
    """
    Sanitize filename to prevent path traversal and invalid characters.
    
    Args:
        value: Filename to sanitize
        max_length: Maximum allowed filename length
        
    Returns:
        Sanitized filename
        
    Raises:
        SanitizationError: If filename is invalid
    """
    if not isinstance(value, str):
        raise SanitizationError("Filename sanitization requires string input")
    
    try:
        # Remove path separators and dangerous characters
        sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', value)
        sanitized = sanitized.replace('..', '')
        
        # Remove leading/trailing dots and spaces
        sanitized = sanitized.strip('. ')
        
        # Check length
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        # Ensure it's not empty
        if not sanitized:
            raise SanitizationError("Filename cannot be empty after sanitization")
        
        # Check for reserved names (Windows)
        reserved_names = [
            'CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'COM3', 'COM4', 
            'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 
            'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
        ]
        if sanitized.upper() in reserved_names:
            sanitized = f"_{sanitized}"
        
        return sanitized
        
    except Exception as e:
        raise SanitizationError(f"Filename sanitization failed: {str(e)}")


def sanitize_json_input(value: Union[str, Dict, List]) -> Any:
    """
    Sanitize JSON input to prevent injection attacks.
    
    Args:
        value: JSON input to sanitize
        
    Returns:
        Sanitized JSON value
        
    Raises:
        SanitizationError: If JSON is malicious or invalid
    """
    try:
        if isinstance(value, str):
            # Parse JSON string
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError as e:
                raise SanitizationError(f"Invalid JSON format: {str(e)}")
        else:
            parsed = value
        
        # Recursively sanitize JSON structure
        return _sanitize_json_recursive(parsed)
        
    except Exception as e:
        raise SanitizationError(f"JSON sanitization failed: {str(e)}")


def _sanitize_json_recursive(obj: Any, max_depth: int = 10, current_depth: int = 0) -> Any:
    """
    Recursively sanitize JSON object.
    
    Args:
        obj: JSON object to sanitize
        max_depth: Maximum nesting depth allowed
        current_depth: Current nesting depth
        
    Returns:
        Sanitized JSON object
        
    Raises:
        SanitizationError: If JSON structure is too deep or contains dangerous content
    """
    if current_depth > max_depth:
        raise SanitizationError("JSON nesting too deep")
    
    if isinstance(obj, dict):
        sanitized = {}
        for key, value in obj.items():
            if not isinstance(key, str):
                raise SanitizationError("JSON keys must be strings")
            
            # Sanitize key and value
            clean_key = sanitize_html(str(key))
            clean_value = _sanitize_json_recursive(value, max_depth, current_depth + 1)
            sanitized[clean_key] = clean_value
        return sanitized
        
    elif isinstance(obj, list):
        return [
            _sanitize_json_recursive(item, max_depth, current_depth + 1) 
            for item in obj
        ]
        
    elif isinstance(obj, str):
        return sanitize_html(obj)
        
    elif isinstance(obj, (int, float, bool)) or obj is None:
        return obj
        
    else:
        raise SanitizationError(f"Unsupported JSON type: {type(obj)}")