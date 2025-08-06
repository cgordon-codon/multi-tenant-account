"""
Core validation exceptions and utilities.
"""

import logging
from typing import Dict, Any, List, Optional
from uuid import UUID

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Base validation error."""
    
    def __init__(self, message: str, field: Optional[str] = None, code: str = "validation_error"):
        self.message = message
        self.field = field
        self.code = code
        super().__init__(message)


class SanitizationError(Exception):
    """Error during input sanitization."""
    
    def __init__(self, message: str, original_value: Any = None, sanitized_value: Any = None):
        self.message = message
        self.original_value = original_value
        self.sanitized_value = sanitized_value
        super().__init__(message)


class SecurityValidationError(ValidationError):
    """Security-focused validation error."""
    
    def __init__(self, message: str, field: Optional[str] = None, 
                 security_risk: str = "unknown", severity: str = "medium"):
        self.security_risk = security_risk
        self.severity = severity
        super().__init__(message, field, f"security_{security_risk}")


class ValidationContext:
    """Context for validation operations."""
    
    def __init__(self, user_id: Optional[UUID] = None, organization_id: Optional[UUID] = None,
                 ip_address: Optional[str] = None, user_agent: Optional[str] = None):
        self.user_id = user_id
        self.organization_id = organization_id
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.errors: List[ValidationError] = []
        self.warnings: List[str] = []
        
    def add_error(self, error: ValidationError):
        """Add validation error to context."""
        self.errors.append(error)
        
    def add_warning(self, warning: str):
        """Add validation warning to context."""
        self.warnings.append(warning)
        
    def has_errors(self) -> bool:
        """Check if context has any errors."""
        return len(self.errors) > 0
        
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of all validation errors."""
        return {
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": [
                {
                    "field": error.field,
                    "message": error.message,
                    "code": error.code,
                    "security_risk": getattr(error, 'security_risk', None),
                    "severity": getattr(error, 'severity', None)
                }
                for error in self.errors
            ],
            "warnings": self.warnings
        }


class ValidationResult:
    """Result of validation operation."""
    
    def __init__(self, is_valid: bool, sanitized_value: Any = None, 
                 errors: Optional[List[ValidationError]] = None,
                 warnings: Optional[List[str]] = None):
        self.is_valid = is_valid
        self.sanitized_value = sanitized_value
        self.errors = errors or []
        self.warnings = warnings or []
        
    def __bool__(self) -> bool:
        return self.is_valid