"""
Validation decorators for FastAPI endpoints and functions.
"""

import functools
import logging
from typing import Any, Callable, Dict, List, Optional, Type, Union
from fastapi import HTTPException, Request
from pydantic import BaseModel, ValidationError as PydanticValidationError

from .core import ValidationContext, ValidationError, SecurityValidationError
from .sanitizers import sanitize_html, sanitize_sql, sanitize_json_input

logger = logging.getLogger(__name__)


def validate_and_sanitize(
    sanitizers: Optional[Dict[str, Callable]] = None,
    validators: Optional[Dict[str, Callable]] = None,
    context_required: bool = False
):
    """
    Decorator to validate and sanitize function inputs.
    
    Args:
        sanitizers: Dictionary mapping parameter names to sanitizer functions
        validators: Dictionary mapping parameter names to validator functions
        context_required: Whether validation context is required
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                # Create validation context
                context = ValidationContext()
                
                # Apply sanitizers
                if sanitizers:
                    for param_name, sanitizer in sanitizers.items():
                        if param_name in kwargs:
                            try:
                                kwargs[param_name] = sanitizer(kwargs[param_name])
                            except Exception as e:
                                context.add_error(ValidationError(
                                    f"Sanitization failed for {param_name}: {str(e)}",
                                    field=param_name
                                ))
                
                # Apply validators
                if validators:
                    for param_name, validator in validators.items():
                        if param_name in kwargs:
                            try:
                                result = validator(kwargs[param_name])
                                if hasattr(result, 'is_valid') and not result.is_valid:
                                    for error in result.errors:
                                        context.add_error(error)
                                    for warning in result.warnings:
                                        context.add_warning(warning)
                            except Exception as e:
                                context.add_error(ValidationError(
                                    f"Validation failed for {param_name}: {str(e)}",
                                    field=param_name
                                ))
                
                # Check for errors
                if context.has_errors():
                    error_summary = context.get_error_summary()
                    logger.warning(f"Validation errors in {func.__name__}: {error_summary}")
                    
                    # Find the most severe error
                    security_errors = [e for e in context.errors if isinstance(e, SecurityValidationError)]
                    if security_errors:
                        # Log security incidents
                        for error in security_errors:
                            logger.error(f"Security validation error in {func.__name__}: {error.message}")
                        
                        raise HTTPException(
                            status_code=400,
                            detail={
                                "code": "security_validation_error",
                                "message": "Input validation failed due to security concerns",
                                "errors": [
                                    {
                                        "field": error.field,
                                        "message": error.message,
                                        "security_risk": error.security_risk
                                    }
                                    for error in security_errors
                                ]
                            }
                        )
                    
                    raise HTTPException(
                        status_code=422,
                        detail={
                            "code": "validation_error",
                            "message": "Input validation failed",
                            "errors": [
                                {
                                    "field": error.field,
                                    "message": error.message
                                }
                                for error in context.errors
                            ]
                        }
                    )
                
                # Log warnings
                for warning in context.warnings:
                    logger.warning(f"Validation warning in {func.__name__}: {warning}")
                
                # Add context to kwargs if required
                if context_required:
                    kwargs['validation_context'] = context
                
                # Call original function
                return await func(*args, **kwargs)
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Unexpected error in validation decorator for {func.__name__}: {e}")
                raise HTTPException(
                    status_code=500,
                    detail="Internal server error during validation"
                )
        
        return wrapper
    return decorator


def require_input_validation(
    model: Type[BaseModel],
    exclude_fields: Optional[List[str]] = None,
    include_context: bool = False
):
    """
    Decorator to enforce Pydantic model validation on endpoint inputs.
    
    Args:
        model: Pydantic model class to validate against
        exclude_fields: Fields to exclude from validation
        include_context: Whether to include validation context in response
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                # Extract data to validate
                data_to_validate = {}
                
                # Get function signature to map arguments
                import inspect
                sig = inspect.signature(func)
                param_names = list(sig.parameters.keys())
                
                # Map positional arguments
                for i, arg in enumerate(args):
                    if i < len(param_names):
                        param_name = param_names[i]
                        # Skip special parameters like Request, database sessions, etc.
                        if not param_name.startswith('_') and param_name not in ['request', 'db']:
                            data_to_validate[param_name] = arg
                
                # Add keyword arguments
                for key, value in kwargs.items():
                    if not key.startswith('_') and key not in ['request', 'db']:
                        data_to_validate[key] = value
                
                # Remove excluded fields
                if exclude_fields:
                    for field in exclude_fields:
                        data_to_validate.pop(field, None)
                
                # Validate with Pydantic model
                try:
                    validated_data = model(**data_to_validate)
                    
                    # Update kwargs with validated data
                    for field_name, field_value in validated_data.model_dump().items():
                        if field_name in kwargs:
                            kwargs[field_name] = field_value
                    
                except PydanticValidationError as e:
                    logger.warning(f"Pydantic validation failed in {func.__name__}: {e}")
                    
                    # Convert Pydantic errors to our format
                    errors = []
                    for error in e.errors():
                        field_path = '.'.join(str(x) for x in error['loc']) if error['loc'] else 'root'
                        errors.append({
                            "field": field_path,
                            "message": error['msg'],
                            "type": error['type'],
                            "input": error.get('input')
                        })
                    
                    raise HTTPException(
                        status_code=422,
                        detail={
                            "code": "validation_error",
                            "message": "Input validation failed",
                            "errors": errors
                        }
                    )
                
                # Call original function
                result = await func(*args, **kwargs)
                
                # Include validation context if requested
                if include_context and isinstance(result, dict):
                    result['validation'] = {
                        "status": "passed",
                        "model": model.__name__
                    }
                
                return result
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Unexpected error in validation decorator for {func.__name__}: {e}")
                raise HTTPException(
                    status_code=500,
                    detail="Internal server error during validation"
                )
        
        return wrapper
    return decorator


def sanitize_inputs(
    string_fields: Optional[List[str]] = None,
    html_fields: Optional[List[str]] = None,
    sql_fields: Optional[List[str]] = None,
    json_fields: Optional[List[str]] = None,
    auto_detect: bool = True
):
    """
    Decorator to automatically sanitize endpoint inputs.
    
    Args:
        string_fields: Fields to sanitize as HTML strings
        html_fields: Fields to sanitize as HTML (allowing some tags)
        sql_fields: Fields to sanitize for SQL injection prevention
        json_fields: Fields to sanitize as JSON
        auto_detect: Whether to auto-detect field types for sanitization
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                # Sanitize string fields
                if string_fields:
                    for field in string_fields:
                        if field in kwargs and isinstance(kwargs[field], str):
                            try:
                                kwargs[field] = sanitize_html(kwargs[field], escape_all=True)
                            except Exception as e:
                                logger.warning(f"String sanitization failed for {field}: {e}")
                
                # Sanitize HTML fields
                if html_fields:
                    for field in html_fields:
                        if field in kwargs and isinstance(kwargs[field], str):
                            try:
                                kwargs[field] = sanitize_html(kwargs[field], escape_all=False)
                            except Exception as e:
                                logger.warning(f"HTML sanitization failed for {field}: {e}")
                
                # Sanitize SQL fields
                if sql_fields:
                    for field in sql_fields:
                        if field in kwargs and isinstance(kwargs[field], str):
                            try:
                                kwargs[field] = sanitize_sql(kwargs[field])
                            except Exception as e:
                                logger.warning(f"SQL sanitization failed for {field}: {e}")
                
                # Sanitize JSON fields
                if json_fields:
                    for field in json_fields:
                        if field in kwargs:
                            try:
                                kwargs[field] = sanitize_json_input(kwargs[field])
                            except Exception as e:
                                logger.warning(f"JSON sanitization failed for {field}: {e}")
                
                # Auto-detect and sanitize
                if auto_detect:
                    for key, value in kwargs.items():
                        if isinstance(value, str) and key not in (string_fields or []):
                            # Basic HTML sanitization for string inputs
                            try:
                                kwargs[key] = sanitize_html(value, escape_all=True)
                            except Exception as e:
                                logger.debug(f"Auto-sanitization failed for {key}: {e}")
                
                # Call original function
                return await func(*args, **kwargs)
                
            except Exception as e:
                logger.error(f"Error in sanitization decorator for {func.__name__}: {e}")
                raise
        
        return wrapper
    return decorator


def validate_business_rules(
    rules: Dict[str, Dict[str, Any]],
    strict: bool = True
):
    """
    Decorator to validate business logic rules.
    
    Args:
        rules: Dictionary of business rules to validate
        strict: Whether to raise exceptions on rule violations
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                errors = []
                warnings = []
                
                # Validate business rules
                for field_name, rule_config in rules.items():
                    if field_name in kwargs:
                        value = kwargs[field_name]
                        
                        # Required field check
                        if rule_config.get('required', False) and value is None:
                            errors.append({
                                "field": field_name,
                                "message": f"Field {field_name} is required",
                                "rule": "required"
                            })
                        
                        if value is not None:
                            # Range validation
                            if 'min' in rule_config and isinstance(value, (int, float)):
                                if value < rule_config['min']:
                                    errors.append({
                                        "field": field_name,
                                        "message": f"Value {value} is below minimum {rule_config['min']}",
                                        "rule": "min_value"
                                    })
                            
                            if 'max' in rule_config and isinstance(value, (int, float)):
                                if value > rule_config['max']:
                                    errors.append({
                                        "field": field_name,
                                        "message": f"Value {value} exceeds maximum {rule_config['max']}",
                                        "rule": "max_value"
                                    })
                            
                            # Length validation
                            if 'min_length' in rule_config and hasattr(value, '__len__'):
                                if len(value) < rule_config['min_length']:
                                    errors.append({
                                        "field": field_name,
                                        "message": f"Length {len(value)} is below minimum {rule_config['min_length']}",
                                        "rule": "min_length"
                                    })
                            
                            if 'max_length' in rule_config and hasattr(value, '__len__'):
                                if len(value) > rule_config['max_length']:
                                    errors.append({
                                        "field": field_name,
                                        "message": f"Length {len(value)} exceeds maximum {rule_config['max_length']}",
                                        "rule": "max_length"
                                    })
                            
                            # Custom validator
                            if 'validator' in rule_config:
                                try:
                                    is_valid = rule_config['validator'](value)
                                    if not is_valid:
                                        errors.append({
                                            "field": field_name,
                                            "message": f"Field {field_name} failed business rule validation",
                                            "rule": "custom"
                                        })
                                except Exception as e:
                                    if strict:
                                        errors.append({
                                            "field": field_name,
                                            "message": f"Business rule validation error: {str(e)}",
                                            "rule": "custom_error"
                                        })
                                    else:
                                        warnings.append(f"Business rule validation warning for {field_name}: {str(e)}")
                
                # Handle errors
                if errors:
                    if strict:
                        logger.warning(f"Business rule violations in {func.__name__}: {errors}")
                        raise HTTPException(
                            status_code=422,
                            detail={
                                "code": "business_rule_violation",
                                "message": "Business rule validation failed",
                                "errors": errors
                            }
                        )
                    else:
                        warnings.extend([error['message'] for error in errors])
                
                # Log warnings
                for warning in warnings:
                    logger.warning(f"Business rule warning in {func.__name__}: {warning}")
                
                # Call original function
                return await func(*args, **kwargs)
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Error in business rules decorator for {func.__name__}: {e}")
                raise
        
        return wrapper
    return decorator


def log_validation_events(
    log_level: str = "INFO",
    include_inputs: bool = False,
    include_outputs: bool = False
):
    """
    Decorator to log validation events for security monitoring.
    
    Args:
        log_level: Logging level for validation events
        include_inputs: Whether to log input data (be careful with sensitive data)
        include_outputs: Whether to log output data
        
    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = logger.time() if hasattr(logger, 'time') else None
            
            try:
                # Log input validation start
                log_data = {
                    "function": func.__name__,
                    "event": "validation_start",
                    "timestamp": start_time
                }
                
                if include_inputs:
                    # Sanitize sensitive data before logging
                    safe_kwargs = {}
                    for key, value in kwargs.items():
                        if key.lower() in ['password', 'secret', 'token', 'key']:
                            safe_kwargs[key] = "[REDACTED]"
                        else:
                            safe_kwargs[key] = str(value)[:100] + "..." if len(str(value)) > 100 else value
                    log_data["inputs"] = safe_kwargs
                
                getattr(logger, log_level.lower())(f"Validation event: {log_data}")
                
                # Call original function
                result = await func(*args, **kwargs)
                
                # Log successful validation
                success_data = {
                    "function": func.__name__,
                    "event": "validation_success",
                    "timestamp": logger.time() if hasattr(logger, 'time') else None
                }
                
                if include_outputs and result is not None:
                    success_data["output_type"] = type(result).__name__
                
                getattr(logger, log_level.lower())(f"Validation success: {success_data}")
                
                return result
                
            except HTTPException as e:
                # Log validation failure
                error_data = {
                    "function": func.__name__,
                    "event": "validation_failure",
                    "error_code": e.status_code,
                    "error_detail": str(e.detail),
                    "timestamp": logger.time() if hasattr(logger, 'time') else None
                }
                
                logger.error(f"Validation failure: {error_data}")
                raise
                
            except Exception as e:
                # Log unexpected error
                error_data = {
                    "function": func.__name__,
                    "event": "validation_error",
                    "error": str(e),
                    "timestamp": logger.time() if hasattr(logger, 'time') else None
                }
                
                logger.error(f"Validation error: {error_data}")
                raise
        
        return wrapper
    return decorator