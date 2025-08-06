"""
Business logic and security validators.
"""

import re
import secrets
import hashlib
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path
import mimetypes
import logging
from datetime import datetime, timedelta

from .core import ValidationError, SecurityValidationError, ValidationResult
from .sanitizers import sanitize_html, sanitize_sql, sanitize_email

logger = logging.getLogger(__name__)

# Common weak passwords
COMMON_PASSWORDS = {
    'password', 'password123', '123456', 'admin', 'admin123', 'root', 'letmein',
    'welcome', 'monkey', 'dragon', 'qwerty', 'abc123', 'football', 'baseball',
    'master', 'superman', 'michael', 'jennifer', 'jordan', 'michelle'
}

# Dangerous file extensions
DANGEROUS_EXTENSIONS = {
    '.exe', '.bat', '.cmd', '.com', '.pif', '.scr', '.vbs', '.js', '.jar',
    '.sh', '.ps1', '.php', '.asp', '.aspx', '.jsp', '.py', '.rb', '.pl'
}

# Allowed image MIME types
ALLOWED_IMAGE_TYPES = {
    'image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/svg+xml'
}

# Allowed document MIME types
ALLOWED_DOCUMENT_TYPES = {
    'application/pdf', 'text/plain', 'text/csv',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation'
}


def validate_organization_name(name: str, existing_names: Optional[List[str]] = None) -> ValidationResult:
    """
    Validate organization name with business rules.
    
    Args:
        name: Organization name to validate
        existing_names: List of existing organization names for uniqueness check
        
    Returns:
        ValidationResult with validation status and sanitized name
    """
    errors = []
    warnings = []
    
    try:
        # Sanitize input
        sanitized_name = sanitize_html(name.strip())
        
        # Length validation
        if len(sanitized_name) < 2:
            errors.append(ValidationError(
                "Organization name must be at least 2 characters long",
                field="name"
            ))
        elif len(sanitized_name) > 100:
            errors.append(ValidationError(
                "Organization name must be no more than 100 characters long",
                field="name"
            ))
        
        # Format validation
        if not re.match(r'^[a-zA-Z0-9\s\-_\.&]+$', sanitized_name):
            errors.append(SecurityValidationError(
                "Organization name contains invalid characters",
                field="name",
                security_risk="injection",
                severity="medium"
            ))
        
        # Business logic validation
        if sanitized_name.lower() in ['admin', 'administrator', 'root', 'system', 'test']:
            errors.append(ValidationError(
                "Organization name cannot be a reserved system name",
                field="name"
            ))
        
        # Uniqueness validation
        if existing_names and sanitized_name.lower() in [n.lower() for n in existing_names]:
            errors.append(ValidationError(
                "Organization name already exists",
                field="name"
            ))
        
        # Check for suspicious patterns
        suspicious_patterns = [r'\b(test|demo|sample|temp|tmp)\b', r'[0-9]{5,}']
        for pattern in suspicious_patterns:
            if re.search(pattern, sanitized_name.lower()):
                warnings.append(f"Organization name '{sanitized_name}' appears to be temporary")
                break
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            sanitized_value=sanitized_name,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Organization name validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}", field="name")]
        )


def validate_api_key_format(api_key: str, api_secret: Optional[str] = None) -> ValidationResult:
    """
    Validate API key and secret format and strength.
    
    Args:
        api_key: API key to validate
        api_secret: Optional API secret to validate
        
    Returns:
        ValidationResult with validation status
    """
    errors = []
    warnings = []
    
    try:
        # API Key validation
        if len(api_key) < 32:
            errors.append(SecurityValidationError(
                "API key must be at least 32 characters long",
                field="api_key",
                security_risk="weak_credentials",
                severity="high"
            ))
        
        if not re.match(r'^[a-zA-Z0-9_-]+$', api_key):
            errors.append(SecurityValidationError(
                "API key contains invalid characters",
                field="api_key",
                security_risk="injection",
                severity="medium"
            ))
        
        # Check for patterns that suggest weak generation
        if re.search(r'(.)\1{3,}', api_key):  # Repeated characters
            warnings.append("API key contains repeated character patterns")
        
        if api_key.lower() in api_key or api_key.upper() in api_key:
            warnings.append("API key should contain mixed case characters")
        
        # API Secret validation (if provided)
        if api_secret is not None:
            if len(api_secret) < 32:
                errors.append(SecurityValidationError(
                    "API secret must be at least 32 characters long",
                    field="api_secret",
                    security_risk="weak_credentials",
                    severity="high"
                ))
            
            # Calculate entropy
            entropy = calculate_entropy(api_secret)
            if entropy < 4.0:
                errors.append(SecurityValidationError(
                    "API secret has insufficient entropy",
                    field="api_secret",
                    security_risk="weak_credentials",
                    severity="high"
                ))
            elif entropy < 5.0:
                warnings.append("API secret has moderate entropy, consider regenerating")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"API key validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}")]
        )


def validate_password_strength(password: str, username: Optional[str] = None,
                             email: Optional[str] = None, is_admin: bool = False) -> ValidationResult:
    """
    Validate password strength with comprehensive security checks.
    
    Args:
        password: Password to validate
        username: Username to check for similarity
        email: Email to check for similarity
        is_admin: Whether this is an admin password (stricter requirements)
        
    Returns:
        ValidationResult with validation status and security feedback
    """
    errors = []
    warnings = []
    score = 0
    
    try:
        min_length = 12 if is_admin else 8
        
        # Length validation
        if len(password) < min_length:
            errors.append(SecurityValidationError(
                f"Password must be at least {min_length} characters long",
                field="password",
                security_risk="weak_credentials",
                severity="high"
            ))
        else:
            score += min(len(password) - min_length, 8) * 2  # Bonus for extra length
        
        # Character variety validation
        has_lower = re.search(r'[a-z]', password)
        has_upper = re.search(r'[A-Z]', password)
        has_digit = re.search(r'\d', password)
        has_special = re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>?]', password)
        
        missing_types = []
        if not has_lower:
            missing_types.append("lowercase letters")
        else:
            score += 5
            
        if not has_upper:
            missing_types.append("uppercase letters")
        else:
            score += 5
            
        if not has_digit:
            missing_types.append("numbers")
        else:
            score += 5
            
        if not has_special:
            missing_types.append("special characters")
        else:
            score += 10
        
        if missing_types:
            errors.append(SecurityValidationError(
                f"Password must contain: {', '.join(missing_types)}",
                field="password",
                security_risk="weak_credentials",
                severity="medium"
            ))
        
        # Common password check
        if password.lower() in COMMON_PASSWORDS:
            errors.append(SecurityValidationError(
                "Password is too common and easily guessable",
                field="password",
                security_risk="weak_credentials",
                severity="high"
            ))
        
        # Dictionary word check (simplified)
        if re.match(r'^[a-zA-Z]+$', password) and len(password) < 12:
            warnings.append("Password appears to be a dictionary word")
            score -= 10
        
        # Keyboard pattern check
        keyboard_patterns = ['qwerty', 'asdf', '1234', 'abcd']
        for pattern in keyboard_patterns:
            if pattern in password.lower():
                warnings.append("Password contains keyboard patterns")
                score -= 5
                break
        
        # Repetition check
        if re.search(r'(.)\1{2,}', password):
            warnings.append("Password contains repeated characters")
            score -= 5
        
        # Personal information check
        if username and len(username) > 2 and username.lower() in password.lower():
            errors.append(SecurityValidationError(
                "Password cannot contain username",
                field="password",
                security_risk="personal_info",
                severity="medium"
            ))
        
        if email:
            email_local = email.split('@')[0]
            if len(email_local) > 2 and email_local.lower() in password.lower():
                errors.append(SecurityValidationError(
                    "Password cannot contain email address",
                    field="password",
                    security_risk="personal_info",
                    severity="medium"
                ))
        
        # Admin-specific checks
        if is_admin:
            admin_forbidden = ['admin', 'administrator', 'root', 'password']
            for word in admin_forbidden:
                if word in password.lower():
                    errors.append(SecurityValidationError(
                        "Admin password cannot contain administrative terms",
                        field="password",
                        security_risk="weak_credentials",
                        severity="high"
                    ))
        
        # Calculate entropy
        entropy = calculate_entropy(password)
        if entropy < 3.0:
            errors.append(SecurityValidationError(
                "Password has very low entropy",
                field="password",
                security_risk="weak_credentials",
                severity="high"
            ))
        elif entropy < 4.0:
            warnings.append("Password has low entropy, consider making it more complex")
        else:
            score += int(entropy * 2)
        
        # Strength assessment
        if score >= 80:
            strength = "very_strong"
        elif score >= 60:
            strength = "strong"
        elif score >= 40:
            strength = "moderate"
        elif score >= 20:
            strength = "weak"
        else:
            strength = "very_weak"
        
        result_data = {
            "strength": strength,
            "score": score,
            "entropy": entropy
        }
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            sanitized_value=result_data,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Password validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}", field="password")]
        )


def validate_email_security(email: str, check_disposable: bool = True) -> ValidationResult:
    """
    Validate email with security checks.
    
    Args:
        email: Email address to validate
        check_disposable: Whether to check for disposable email providers
        
    Returns:
        ValidationResult with validation status and sanitized email
    """
    errors = []
    warnings = []
    
    try:
        # Sanitize email
        sanitized_email = sanitize_email(email)
        
        # Advanced format validation
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', sanitized_email):
            errors.append(ValidationError(
                "Invalid email format",
                field="email"
            ))
            return ValidationResult(is_valid=False, errors=errors)
        
        local, domain = sanitized_email.rsplit('@', 1)
        
        # Local part validation
        if len(local) > 64:
            errors.append(ValidationError(
                "Email local part too long (max 64 characters)",
                field="email"
            ))
        
        if local.startswith('.') or local.endswith('.') or '..' in local:
            errors.append(ValidationError(
                "Invalid email local part format",
                field="email"
            ))
        
        # Domain validation
        if len(domain) > 253:
            errors.append(ValidationError(
                "Email domain too long (max 253 characters)",
                field="email"
            ))
        
        # Check for suspicious patterns
        suspicious_patterns = [
            r'\+.*\+',  # Multiple plus signs
            r'[<>"\']',  # HTML/script characters
            r'\s',  # Whitespace
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, sanitized_email):
                errors.append(SecurityValidationError(
                    "Email contains suspicious patterns",
                    field="email",
                    security_risk="injection",
                    severity="medium"
                ))
        
        # Disposable email check (simplified)
        if check_disposable:
            disposable_domains = [
                '10minutemail.com', 'guerrillamail.com', 'mailinator.com',
                'tempmail.org', 'yopmail.com', 'throwaway.email'
            ]
            if domain.lower() in disposable_domains:
                warnings.append("Email appears to be from a disposable provider")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            sanitized_value=sanitized_email,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Email validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}", field="email")]
        )


def validate_url_security(url: str, allowed_domains: Optional[List[str]] = None) -> ValidationResult:
    """
    Validate URL with security checks.
    
    Args:
        url: URL to validate
        allowed_domains: List of allowed domains (if provided, only these domains are allowed)
        
    Returns:
        ValidationResult with validation status and sanitized URL
    """
    errors = []
    warnings = []
    
    try:
        from urllib.parse import urlparse
        from .sanitizers import sanitize_url
        
        # Sanitize URL
        sanitized_url = sanitize_url(url, allowed_schemes=['http', 'https'])
        parsed = urlparse(sanitized_url)
        
        # Domain whitelist check
        if allowed_domains and parsed.netloc.lower() not in [d.lower() for d in allowed_domains]:
            errors.append(SecurityValidationError(
                f"Domain '{parsed.netloc}' is not allowed",
                field="url",
                security_risk="unauthorized_domain",
                severity="medium"
            ))
        
        # Check for suspicious patterns
        if parsed.netloc:
            # IP address check
            if re.match(r'^\d+\.\d+\.\d+\.\d+', parsed.netloc):
                warnings.append("URL uses IP address instead of domain name")
            
            # Suspicious domains
            suspicious_patterns = [r'bit\.ly', r'tinyurl', r't\.co', r'goo\.gl']
            for pattern in suspicious_patterns:
                if re.search(pattern, parsed.netloc, re.IGNORECASE):
                    warnings.append("URL uses a URL shortening service")
                    break
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            sanitized_value=sanitized_url,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"URL validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}", field="url")]
        )


def validate_phone_security(phone: str, country_code: Optional[str] = None) -> ValidationResult:
    """
    Validate phone number with security checks.
    
    Args:
        phone: Phone number to validate
        country_code: Expected country code (e.g., 'US', 'GB')
        
    Returns:
        ValidationResult with validation status and sanitized phone
    """
    errors = []
    warnings = []
    
    try:
        from .sanitizers import sanitize_phone
        
        # Sanitize phone
        sanitized_phone = sanitize_phone(phone)
        
        # Format validation
        if sanitized_phone.startswith('+'):
            # International format
            if len(sanitized_phone) < 8 or len(sanitized_phone) > 16:
                errors.append(ValidationError(
                    "International phone number must be 8-16 digits",
                    field="phone"
                ))
        else:
            # National format
            if len(sanitized_phone) < 7 or len(sanitized_phone) > 15:
                errors.append(ValidationError(
                    "Phone number must be 7-15 digits",
                    field="phone"
                ))
        
        # Check for suspicious patterns
        if re.match(r'^(\d)\1+$', sanitized_phone):
            errors.append(SecurityValidationError(
                "Phone number cannot be all the same digit",
                field="phone",
                security_risk="invalid_format",
                severity="low"
            ))
        
        # Simple country code validation (if provided)
        if country_code and sanitized_phone.startswith('+'):
            country_codes = {
                'US': '+1', 'GB': '+44', 'DE': '+49', 'FR': '+33',
                'CA': '+1', 'AU': '+61', 'JP': '+81'
            }
            expected_prefix = country_codes.get(country_code.upper())
            if expected_prefix and not sanitized_phone.startswith(expected_prefix):
                warnings.append(f"Phone number doesn't match expected country code {expected_prefix}")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            sanitized_value=sanitized_phone,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Phone validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}", field="phone")]
        )


def validate_file_upload(file_data: bytes, filename: str, content_type: str,
                        max_size: int = 10 * 1024 * 1024,  # 10MB
                        allowed_types: Optional[List[str]] = None) -> ValidationResult:
    """
    Validate file upload with comprehensive security checks.
    
    Args:
        file_data: File content as bytes
        filename: Original filename
        content_type: MIME content type
        max_size: Maximum file size in bytes
        allowed_types: List of allowed MIME types
        
    Returns:
        ValidationResult with validation status and analysis
    """
    errors = []
    warnings = []
    
    try:
        from .sanitizers import sanitize_filename
        
        # Sanitize filename
        sanitized_filename = sanitize_filename(filename)
        
        # Size validation
        if len(file_data) > max_size:
            errors.append(ValidationError(
                f"File size ({len(file_data)} bytes) exceeds maximum ({max_size} bytes)",
                field="file"
            ))
        
        # File extension validation
        file_ext = Path(sanitized_filename).suffix.lower()
        if file_ext in DANGEROUS_EXTENSIONS:
            errors.append(SecurityValidationError(
                f"File extension '{file_ext}' is not allowed for security reasons",
                field="file",
                security_risk="malicious_file",
                severity="high"
            ))
        
        # MIME type validation
        if allowed_types and content_type not in allowed_types:
            errors.append(ValidationError(
                f"File type '{content_type}' is not allowed",
                field="file"
            ))
        
        # Content analysis
        file_analysis = analyze_file_content(file_data, content_type)
        if file_analysis['suspicious']:
            errors.append(SecurityValidationError(
                f"File content appears suspicious: {file_analysis['reason']}",
                field="file",
                security_risk="malicious_content",
                severity="high"
            ))
        
        # File signature validation (magic bytes)
        if not validate_file_signature(file_data, content_type):
            warnings.append("File signature doesn't match declared content type")
        
        result_data = {
            "sanitized_filename": sanitized_filename,
            "size": len(file_data),
            "content_type": content_type,
            "analysis": file_analysis
        }
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            sanitized_value=result_data,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"File validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}", field="file")]
        )


def validate_business_logic(data: Dict[str, Any], rules: Dict[str, Any]) -> ValidationResult:
    """
    Validate business logic rules.
    
    Args:
        data: Data to validate
        rules: Business rules to apply
        
    Returns:
        ValidationResult with validation status
    """
    errors = []
    warnings = []
    
    try:
        # Example business rules validation
        for field, rule in rules.items():
            if field not in data:
                if rule.get('required', False):
                    errors.append(ValidationError(
                        f"Required field '{field}' is missing",
                        field=field
                    ))
                continue
            
            value = data[field]
            
            # Range validation
            if 'min' in rule and isinstance(value, (int, float)) and value < rule['min']:
                errors.append(ValidationError(
                    f"Field '{field}' value {value} is below minimum {rule['min']}",
                    field=field
                ))
            
            if 'max' in rule and isinstance(value, (int, float)) and value > rule['max']:
                errors.append(ValidationError(
                    f"Field '{field}' value {value} exceeds maximum {rule['max']}",
                    field=field
                ))
            
            # Custom validation function
            if 'validator' in rule:
                try:
                    is_valid = rule['validator'](value)
                    if not is_valid:
                        errors.append(ValidationError(
                            f"Field '{field}' failed business logic validation",
                            field=field
                        ))
                except Exception as e:
                    errors.append(ValidationError(
                        f"Business logic validation error for '{field}': {str(e)}",
                        field=field
                    ))
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Business logic validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}")]
        )


def validate_rate_limit_compliance(user_id: str, action: str, 
                                 rate_limits: Dict[str, Dict[str, int]]) -> ValidationResult:
    """
    Validate rate limit compliance (simplified implementation).
    
    Args:
        user_id: User identifier
        action: Action being performed
        rate_limits: Rate limit configuration
        
    Returns:
        ValidationResult with rate limit status
    """
    errors = []
    warnings = []
    
    try:
        # This would typically check against a Redis cache or database
        # For this example, we'll simulate basic rate limiting
        
        if action in rate_limits:
            limit_config = rate_limits[action]
            # In a real implementation, you would check actual usage
            # For now, we'll just validate the configuration
            
            if 'requests_per_minute' in limit_config:
                if limit_config['requests_per_minute'] > 1000:
                    warnings.append(f"High rate limit configured for action '{action}'")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
        
    except Exception as e:
        logger.error(f"Rate limit validation failed: {e}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(f"Validation failed: {str(e)}")]
        )


# Helper functions

def calculate_entropy(text: str) -> float:
    """Calculate Shannon entropy of text."""
    if not text:
        return 0.0
    
    # Count character frequencies
    frequencies = {}
    for char in text:
        frequencies[char] = frequencies.get(char, 0) + 1
    
    # Calculate entropy
    import math
    entropy = 0.0
    text_len = len(text)
    
    for count in frequencies.values():
        probability = count / text_len
        entropy -= probability * math.log2(probability)
    
    return entropy


def analyze_file_content(file_data: bytes, content_type: str) -> Dict[str, Any]:
    """Analyze file content for suspicious patterns."""
    analysis = {
        'suspicious': False,
        'reason': None,
        'confidence': 0.0
    }
    
    try:
        # Check for executable signatures
        executable_signatures = [
            b'MZ',  # PE/DOS executable
            b'\x7fELF',  # ELF executable
            b'\xca\xfe\xba\xbe',  # Java class file
            b'PK\x03\x04',  # ZIP (could contain executables)
        ]
        
        for signature in executable_signatures:
            if file_data.startswith(signature):
                analysis['suspicious'] = True
                analysis['reason'] = 'File appears to be executable'
                analysis['confidence'] = 0.9
                return analysis
        
        # Check for script content in non-script files
        if content_type.startswith('text/') or content_type == 'application/json':
            try:
                text_content = file_data.decode('utf-8', errors='ignore')
                
                # Look for script patterns
                script_patterns = [
                    r'<script[^>]*>',
                    r'javascript:',
                    r'eval\s*\(',
                    r'exec\s*\(',
                    r'system\s*\(',
                    r'shell_exec\s*\(',
                ]
                
                for pattern in script_patterns:
                    if re.search(pattern, text_content, re.IGNORECASE):
                        analysis['suspicious'] = True
                        analysis['reason'] = 'File contains script content'
                        analysis['confidence'] = 0.7
                        return analysis
                        
            except UnicodeDecodeError:
                pass
        
        return analysis
        
    except Exception as e:
        logger.error(f"File content analysis failed: {e}")
        analysis['suspicious'] = True
        analysis['reason'] = 'Analysis failed'
        return analysis


def validate_file_signature(file_data: bytes, declared_type: str) -> bool:
    """Validate file signature matches declared MIME type."""
    if not file_data:
        return False
    
    # Common file signatures
    signatures = {
        'image/jpeg': [b'\xff\xd8\xff'],
        'image/png': [b'\x89PNG\r\n\x1a\n'],
        'image/gif': [b'GIF87a', b'GIF89a'],
        'application/pdf': [b'%PDF-'],
        'text/plain': [],  # Text files don't have a specific signature
        'application/json': [],  # JSON files don't have a specific signature
    }
    
    expected_signatures = signatures.get(declared_type, [])
    if not expected_signatures:
        return True  # No signature to check
    
    return any(file_data.startswith(sig) for sig in expected_signatures)