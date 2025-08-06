# Security Headers Configuration Guide

This document describes the security headers implementation for the Multi-Tenant SaaS Platform, including CORS configuration and comprehensive security headers for both FastAPI backend and Flask UI applications.

## Overview

The platform implements defense-in-depth security with multiple layers of protection:

1. **CORS (Cross-Origin Resource Sharing)** - Prevents unauthorized cross-origin requests
2. **Security Headers** - Protects against common web vulnerabilities
3. **CSRF Protection** - Prevents cross-site request forgery attacks
4. **Rate Limiting** - Prevents brute force and DoS attacks
5. **Input Validation** - Prevents injection attacks

## Backend (FastAPI) Security Configuration

### CORS Configuration

The backend CORS configuration is environment-aware and requires explicit configuration for production:

```python
# Development (default)
CORS_ALLOW_ORIGINS=http://localhost:3000,http://localhost:5000,http://localhost:8000

# Production (must be explicitly set)
CORS_ALLOW_ORIGINS=https://app.yourdomain.com,https://www.yourdomain.com
```

**Key Features:**
- No wildcard origins allowed in production
- Credentials support enabled
- Specific methods and headers allowed
- Proper preflight handling

### Security Headers Middleware

The backend implements comprehensive security headers through `SecurityHeadersMiddleware`:

#### Content Security Policy (CSP)

Environment-specific CSP configurations:

**Production:**
```
Content-Security-Policy: 
  default-src 'self';
  script-src 'self';
  style-src 'self';
  img-src 'self' data: https:;
  font-src 'self';
  connect-src 'self';
  frame-ancestors 'none';
  base-uri 'self';
  form-action 'self';
  upgrade-insecure-requests;
```

**Development:**
- Allows `'unsafe-inline'` and `'unsafe-eval'` for development tools
- Permits WebSocket connections for hot reload

#### HTTP Strict Transport Security (HSTS)

```
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

- Production: 1 year max-age with preload
- Staging: 1 day max-age
- Development: Disabled (usually not HTTPS)

#### Other Security Headers

```
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: geolocation=(), microphone=(), camera=()
```

### Additional Middleware

1. **RequestIDMiddleware** - Adds unique request IDs for tracing
2. **RateLimitMiddleware** - Configurable rate limiting (default: 60 requests/minute)

## UI (Flask) Security Configuration

### Security Headers

The Flask UI implements similar security headers through the `security.py` module:

```python
# Applied to all responses via @app.after_request
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
```

### CSRF Protection

CSRF protection is implemented through:

1. **Session-based tokens** - Generated per session
2. **@csrf_protect decorator** - Validates tokens on POST requests
3. **Template integration** - Automatic token injection

Example usage:
```python
@app.route('/admin/login', methods=['GET', 'POST'])
@rate_limit(calls=5, period=300)  # 5 attempts per 5 minutes
@csrf_protect
def admin_login():
    # ...
```

In templates:
```html
<form method="POST">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <!-- form fields -->
</form>
```

### Rate Limiting

Sensitive endpoints are protected with rate limiting:

```python
@rate_limit(calls=5, period=300)  # 5 attempts per 5 minutes
```

Applied to:
- Login endpoints
- Password reset endpoints
- API credential validation

### Input Sanitization

All user input is sanitized to prevent XSS:

```python
from security import sanitize_input

# In routes
clean_input = sanitize_input(request.form.get('user_input'))

# In templates
{{ user_input|sanitize }}
```

## Environment-Specific Configuration

### Development Environment

- Permissive CSP for development tools
- CORS allows localhost origins
- HSTS disabled
- Debug mode available

### Staging Environment

- Stricter CSP than development
- CORS requires explicit configuration
- HSTS enabled with shorter duration
- Limited debug information

### Production Environment

- Strictest CSP policy
- CORS origins must be explicitly configured
- Full HSTS with preload
- No debug information
- All cookies secure

## Configuration Examples

### Backend (.env)

```bash
# Production CORS Configuration
CORS_ALLOW_ORIGINS=https://app.example.com,https://admin.example.com

# Security Settings
ENVIRONMENT=production
SECRET_KEY=<generated-secret>
JWT_SECRET_KEY=<generated-secret>
API_RATE_LIMIT_PER_MINUTE=60
```

### UI (.env)

```bash
# Production Configuration
ENVIRONMENT=production
UI_SECRET_KEY=<generated-secret>
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=<bcrypt-hash>
BACKEND_API_URL=https://api.example.com
```

## Security Checklist

### Pre-Deployment Checklist

- [ ] CORS origins explicitly configured (no wildcards)
- [ ] All secrets regenerated (no default values)
- [ ] HTTPS enabled with valid certificates
- [ ] Security headers verified in browser developer tools
- [ ] Rate limiting tested on sensitive endpoints
- [ ] CSRF protection verified on all POST endpoints
- [ ] Input sanitization applied to all user inputs
- [ ] Admin passwords use strong bcrypt hashes
- [ ] Session cookies configured as secure
- [ ] Environment set to 'production'

### Testing Security Headers

Use curl to verify headers:

```bash
# Check security headers
curl -I https://api.yourdomain.com/health

# Expected headers:
# Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
# X-Content-Type-Options: nosniff
# X-Frame-Options: DENY
# X-XSS-Protection: 1; mode=block
# Content-Security-Policy: [policy]
```

Use online tools:
- https://securityheaders.com
- https://observatory.mozilla.org

## Troubleshooting

### CORS Issues

**Problem**: Frontend can't connect to backend
**Solution**: Ensure frontend URL is in CORS_ALLOW_ORIGINS

**Problem**: Preflight requests failing
**Solution**: Check that OPTIONS is in allowed methods

### CSP Violations

**Problem**: Scripts/styles not loading
**Solution**: Check browser console for CSP violations, adjust policy accordingly

**Problem**: Inline scripts blocked
**Solution**: Move scripts to external files or use nonces (not recommended)

### CSRF Token Issues

**Problem**: "CSRF token missing" error
**Solution**: Ensure csrf_token() is included in all forms

**Problem**: "Invalid CSRF token" error
**Solution**: Check session configuration, ensure cookies are working

## Best Practices

1. **Never use wildcard (*) CORS origins in production**
2. **Always use HTTPS in production**
3. **Regenerate all secrets when deploying**
4. **Monitor security headers with automated tools**
5. **Keep CSP as strict as possible**
6. **Test security configurations in staging first**
7. **Use environment-specific configurations**
8. **Document any CSP exceptions needed**
9. **Regularly review and update security policies**
10. **Monitor rate limit violations for potential attacks**