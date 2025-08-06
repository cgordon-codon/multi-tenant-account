"""
Security utilities and middleware for Flask UI application.

Provides security headers, CSRF protection, and other security features.
"""

import os
from typing import Dict, Optional, Callable
from flask import Flask, Response, request, g
from functools import wraps
import logging

logger = logging.getLogger(__name__)


def add_security_headers(response: Response) -> Response:
    """
    Add security headers to response.
    
    Args:
        response: Flask response object
    
    Returns:
        Response with security headers added
    """
    environment = os.getenv('ENVIRONMENT', 'development')
    
    # Always add these headers
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    
    # Production-specific headers
    if environment == 'production':
        # HTTP Strict Transport Security
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains; preload'
        
        # Content Security Policy - adjust based on your needs
        csp_directives = [
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline'",  # Adjust based on your JavaScript needs
            "style-src 'self' 'unsafe-inline'",   # Adjust based on your CSS needs
            "img-src 'self' data: https:",
            "font-src 'self'",
            "connect-src 'self'",
            "frame-ancestors 'none'",
            "base-uri 'self'",
            "form-action 'self'",
            "upgrade-insecure-requests"
        ]
        response.headers['Content-Security-Policy'] = "; ".join(csp_directives)
        
        # Permissions Policy
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
    
    elif environment == 'staging':
        # Less strict CSP for staging
        csp_directives = [
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: https:",
            "font-src 'self'",
            "connect-src 'self'",
            "frame-ancestors 'none'",
            "base-uri 'self'",
            "form-action 'self'"
        ]
        response.headers['Content-Security-Policy'] = "; ".join(csp_directives)
        
        # HSTS with shorter duration for staging
        response.headers['Strict-Transport-Security'] = 'max-age=86400; includeSubDomains'
    
    else:  # development
        # More permissive CSP for development
        csp_directives = [
            "default-src 'self'",
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: https:",
            "font-src 'self'",
            "connect-src 'self' ws: wss:",  # Allow WebSocket for development tools
            "frame-ancestors 'none'",
            "base-uri 'self'",
            "form-action 'self'"
        ]
        response.headers['Content-Security-Policy'] = "; ".join(csp_directives)
    
    return response


def init_security(app: Flask) -> None:
    """
    Initialize security features for Flask app.
    
    Args:
        app: Flask application instance
    """
    # Add security headers to all responses
    app.after_request(add_security_headers)
    
    # Additional security configurations
    environment = app.config.get('ENVIRONMENT', 'development')
    
    # Session security
    app.config['SESSION_COOKIE_SECURE'] = environment == 'production'
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    
    # Set secure cookie settings
    if environment == 'production':
        app.config['REMEMBER_COOKIE_SECURE'] = True
        app.config['REMEMBER_COOKIE_HTTPONLY'] = True
        app.config['REMEMBER_COOKIE_DURATION'] = 3600  # 1 hour
    
    # CSRF protection is handled by Flask-WTF if used
    # For this app, we're using session-based authentication
    
    logger.info(f"Security middleware initialized for {environment} environment")


def csrf_protect(f: Callable) -> Callable:
    """
    Decorator to add CSRF protection to routes.
    
    For forms, ensure a CSRF token is included.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method == "POST":
            token = request.form.get('csrf_token')
            if not token:
                from flask import abort
                abort(403, "CSRF token missing")
            
            # Validate token against session
            from flask import session
            if token != session.get('csrf_token'):
                from flask import abort
                abort(403, "Invalid CSRF token")
        
        return f(*args, **kwargs)
    
    return decorated_function


def generate_csrf_token() -> str:
    """
    Generate a CSRF token for the current session.
    
    Returns:
        CSRF token string
    """
    import secrets
    from flask import session
    
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    
    return session['csrf_token']


def rate_limit(calls: int = 60, period: int = 60) -> Callable:
    """
    Simple rate limiting decorator.
    
    Args:
        calls: Number of calls allowed
        period: Time period in seconds
    
    Returns:
        Decorated function
    """
    def decorator(f: Callable) -> Callable:
        from collections import defaultdict
        import time
        
        # Simple in-memory storage (not suitable for production with multiple workers)
        call_times = defaultdict(list)
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get client IP
            client_ip = request.remote_addr
            
            # Current time
            now = time.time()
            
            # Clean old entries
            call_times[client_ip] = [
                t for t in call_times[client_ip] 
                if now - t < period
            ]
            
            # Check rate limit
            if len(call_times[client_ip]) >= calls:
                from flask import jsonify
                response = jsonify({
                    'error': 'Rate limit exceeded',
                    'retry_after': period
                })
                response.status_code = 429
                response.headers['Retry-After'] = str(period)
                return response
            
            # Record this call
            call_times[client_ip].append(now)
            
            # Call the function
            return f(*args, **kwargs)
        
        return decorated_function
    
    return decorator


def require_https(f: Callable) -> Callable:
    """
    Decorator to require HTTPS in production.
    
    Returns:
        Decorated function
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        environment = os.getenv('ENVIRONMENT', 'development')
        
        if environment == 'production' and not request.is_secure:
            from flask import redirect, url_for
            return redirect(url_for(request.endpoint, _scheme='https', _external=True, **request.view_args))
        
        return f(*args, **kwargs)
    
    return decorated_function


def sanitize_input(text: str, max_length: Optional[int] = None) -> str:
    """
    Sanitize user input to prevent XSS and injection attacks.
    
    Args:
        text: Input text to sanitize
        max_length: Maximum allowed length
    
    Returns:
        Sanitized text
    """
    if not text:
        return ""
    
    # Remove any HTML tags
    import re
    text = re.sub(r'<[^>]+>', '', text)
    
    # Escape special characters
    text = text.replace('&', '&amp;')
    text = text.replace('<', '&lt;')
    text = text.replace('>', '&gt;')
    text = text.replace('"', '&quot;')
    text = text.replace("'", '&#x27;')
    text = text.replace('/', '&#x2F;')
    
    # Limit length if specified
    if max_length and len(text) > max_length:
        text = text[:max_length]
    
    return text.strip()


def validate_redirect_url(url: str) -> bool:
    """
    Validate that a redirect URL is safe (prevents open redirect vulnerabilities).
    
    Args:
        url: URL to validate
    
    Returns:
        True if URL is safe, False otherwise
    """
    from urllib.parse import urlparse
    
    if not url:
        return False
    
    # Parse the URL
    parsed = urlparse(url)
    
    # Only allow relative URLs or same-host URLs
    if not parsed.netloc:
        # Relative URL - check it doesn't try to escape
        return not url.startswith('//')
    
    # For absolute URLs, only allow same host
    return parsed.netloc == request.host


# Context processor to make CSRF token available in templates
def inject_csrf_token() -> Dict[str, Callable]:
    """Make CSRF token available in all templates."""
    return {'csrf_token': generate_csrf_token}


def init_template_filters(app: Flask) -> None:
    """
    Initialize custom template filters for security.
    
    Args:
        app: Flask application instance
    """
    @app.template_filter('sanitize')
    def sanitize_filter(text: str) -> str:
        """Template filter to sanitize text."""
        return sanitize_input(text)
    
    # Add CSRF token to template context
    app.context_processor(inject_csrf_token)