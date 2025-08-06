# Security Configuration Guide

This guide covers the security configuration and best practices for the Multi-Tenant SaaS Platform.

## Table of Contents

1. [Overview](#overview)
2. [Environment Configuration](#environment-configuration)
3. [Secret Management](#secret-management)
4. [Authentication & Authorization](#authentication--authorization)
5. [Password Policies](#password-policies)
6. [API Security](#api-security)
7. [Session Management](#session-management)
8. [Database Security](#database-security)
9. [CORS Configuration](#cors-configuration)
10. [Security Headers](#security-headers)
11. [Production Deployment](#production-deployment)
12. [Security Checklist](#security-checklist)

## Overview

The Multi-Tenant SaaS Platform implements defense-in-depth security with multiple layers:

- **Environment-based configuration** with validation
- **Secure credential management** with bcrypt hashing
- **API key/secret authentication** for organizations
- **Row-level security (RLS)** for tenant isolation
- **Comprehensive password policies**
- **Security headers** and CORS protection
- **Rate limiting** and session management

## Environment Configuration

### Configuration Files

1. **`.env`** - Development configuration (never commit!)
2. **`.env.example`** - Template with placeholders
3. **`.env.production`** - Production template with secure defaults

### Required Environment Variables

All sensitive configuration must be provided via environment variables:

```bash
# Security Keys (generate using scripts/generate_secrets.py)
SECRET_KEY=<64-character-secret>
JWT_SECRET_KEY=<64-character-secret>
UI_SECRET_KEY=<64-character-secret>

# Database Credentials
POSTGRES_PASSWORD=<strong-password>

# Admin Credentials
ADMIN_USERNAME=<admin-username>
ADMIN_PASSWORD_HASH=<bcrypt-hash>
```

### Configuration Validation

The application validates configuration on startup:

1. Checks for required variables
2. Validates against weak/default values in production
3. Enforces minimum security requirements
4. Provides health check endpoints

## Secret Management

### Generating Secure Secrets

Use the provided utility script:

```bash
# Generate all secrets for development
python scripts/generate_secrets.py

# Generate production secrets
python scripts/generate_secrets.py --environment production

# Generate specific items
python scripts/generate_secrets.py --secret-key
python scripts/generate_secrets.py --password
python scripts/generate_secrets.py --hash "your-password"
```

### Secret Key Requirements

- **Development**: Minimum 32 characters
- **Production**: Minimum 64 characters
- **Format**: URL-safe base64 encoded
- **Uniqueness**: Each key must be unique

### Password Requirements

Configurable via environment variables:

- `PASSWORD_MIN_LENGTH` (default: 12, production: 16)
- `PASSWORD_REQUIRE_UPPERCASE` (default: true)
- `PASSWORD_REQUIRE_LOWERCASE` (default: true)
- `PASSWORD_REQUIRE_NUMBERS` (default: true)
- `PASSWORD_REQUIRE_SPECIAL` (default: true)

## Authentication & Authorization

### Admin Authentication (UI)

The Flask UI uses bcrypt-hashed passwords:

```python
# Generate admin password hash
import bcrypt
password = b"your-secure-password"
hash = bcrypt.hashpw(password, bcrypt.gensalt(rounds=12))
print(hash.decode())
```

Set in environment:
```bash
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=$2b$12$...
```

### Organization API Authentication

Organizations authenticate using API key/secret pairs:

- **API Key**: Public identifier (64-128 characters)
- **API Secret**: Private credential (128-256 characters)
- **Storage**: API secrets are bcrypt-hashed in the database
- **Headers**: `X-API-Key` and `X-API-Secret`

### User Authentication

Users within organizations can authenticate via:
- Email/password (future JWT implementation)
- Organization-scoped sessions

## Password Policies

### Policy Configuration

```bash
# Development (relaxed)
PASSWORD_MIN_LENGTH=8
PASSWORD_REQUIRE_UPPERCASE=false
PASSWORD_REQUIRE_LOWERCASE=true
PASSWORD_REQUIRE_NUMBERS=false
PASSWORD_REQUIRE_SPECIAL=false

# Production (strict)
PASSWORD_MIN_LENGTH=16
PASSWORD_REQUIRE_UPPERCASE=true
PASSWORD_REQUIRE_LOWERCASE=true
PASSWORD_REQUIRE_NUMBERS=true
PASSWORD_REQUIRE_SPECIAL=true
PASSWORD_HISTORY_COUNT=10
PASSWORD_EXPIRY_DAYS=90
```

### Password Validation

The system validates passwords against the configured policy:

```python
from backend.app.env_config import get_config

config = get_config()
errors = config.validate_password("user_password")
if errors:
    # Handle validation errors
```

## API Security

### Rate Limiting

Configure per-environment rate limits:

```bash
API_RATE_LIMIT_PER_MINUTE=60  # Development
API_RATE_LIMIT_PER_MINUTE=30  # Production
```

### API Key Management

- **Length**: Configurable (64-256 characters)
- **Format**: URL-safe characters only
- **Rotation**: Implement regular rotation policy
- **Storage**: Never log or expose secrets

### Request Validation

- Input validation using Pydantic models
- SQL injection prevention via parameterized queries
- XSS protection through proper encoding

## Session Management

### Session Configuration

```bash
# Session timeout
SESSION_TIMEOUT_MINUTES=60

# Cookie security (production)
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_HTTPONLY=true
SESSION_COOKIE_SAMESITE=Strict
```

### Session Security Features

- Automatic timeout after inactivity
- Secure cookie flags in production
- Session invalidation on logout
- CSRF protection (Flask built-in)

## Database Security

### Connection Security

```bash
# Use SSL/TLS in production
DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/db?sslmode=require
```

### Row-Level Security (RLS)

Enabled by default for tenant isolation:

```bash
ENABLE_RLS=true
```

Features:
- Automatic tenant filtering
- Prevents cross-tenant data access
- Enforced at database level

### Database Credentials

- Use strong, unique passwords
- Implement connection pooling
- Enable audit logging
- Regular security updates

## CORS Configuration

### Development CORS

```bash
CORS_ALLOW_ORIGINS=http://localhost:3000,http://localhost:5000
```

### Production CORS

```bash
# Only allow your domains
CORS_ALLOW_ORIGINS=https://app.yourdomain.com,https://www.yourdomain.com
```

### CORS Security

- Whitelist specific origins
- Enable credentials carefully
- Restrict methods and headers
- Never use wildcard (*) in production

## Security Headers

### Flask UI Headers

Automatically applied to all responses:

```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
```

Production additions:
```
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'; ...
```

### FastAPI Headers

Configure via middleware or response headers.

## Production Deployment

### Pre-Deployment Checklist

1. **Environment Variables**
   - [ ] All secrets regenerated
   - [ ] No default values
   - [ ] Proper secret management service

2. **Database**
   - [ ] Strong passwords
   - [ ] SSL/TLS enabled
   - [ ] Backups configured
   - [ ] RLS enabled

3. **Application**
   - [ ] Debug mode disabled
   - [ ] Docs endpoints disabled
   - [ ] Error messages sanitized
   - [ ] Logging configured

4. **Network**
   - [ ] HTTPS enforced
   - [ ] Firewall configured
   - [ ] Rate limiting enabled
   - [ ] DDoS protection

### Configuration Health Check

Access health endpoints to verify configuration:

```bash
# Basic health check
GET /health

# Detailed health check
GET /health/detailed

# Configuration health
GET /health/config
```

## Security Checklist

### Initial Setup

- [ ] Generate all secrets using `scripts/generate_secrets.py`
- [ ] Copy `.env.example` to `.env`
- [ ] Update all placeholder values
- [ ] Set strong admin password
- [ ] Configure password policy

### Development

- [ ] Use development-specific secrets
- [ ] Enable debug logging
- [ ] Test authentication flows
- [ ] Verify RLS functionality
- [ ] Check CORS configuration

### Production

- [ ] Regenerate ALL secrets
- [ ] Use secret management service
- [ ] Enable HTTPS only
- [ ] Configure monitoring/alerting
- [ ] Implement backup strategy
- [ ] Regular security audits
- [ ] Incident response plan

### Ongoing Maintenance

- [ ] Regular dependency updates
- [ ] Security patch management
- [ ] Access log monitoring
- [ ] Failed login tracking
- [ ] API usage analytics
- [ ] Penetration testing

## Security Best Practices

1. **Never commit secrets** to version control
2. **Use environment-specific** configurations
3. **Implement least privilege** access
4. **Enable audit logging** for all sensitive operations
5. **Regular security reviews** and updates
6. **Monitor for anomalies** in access patterns
7. **Implement defense in depth** at all layers
8. **Document security procedures** and incident response

## Incident Response

If you suspect a security breach:

1. **Immediately revoke** affected credentials
2. **Rotate all secrets** in the affected environment
3. **Review audit logs** for unauthorized access
4. **Notify affected users** per your privacy policy
5. **Document the incident** and remediation steps
6. **Implement additional** monitoring/controls

## Additional Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [PostgreSQL Security](https://www.postgresql.org/docs/current/security.html)
- [Flask Security Guide](https://flask.palletsprojects.com/en/2.3.x/security/)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [Docker Security Best Practices](https://docs.docker.com/develop/security-best-practices/)