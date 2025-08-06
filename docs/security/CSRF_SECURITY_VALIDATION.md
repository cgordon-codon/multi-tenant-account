# CSRF Security Validation Guide

## Overview

This guide validates that CSRF (Cross-Site Request Forgery) protection is working correctly in the Flask UI application after the template fixes.

## Quick Start

1. **Start the Flask application**:
   ```bash
   cd /Users/cgordon/workstation/multi-tenant-accounts/ui
   python app.py
   ```
   The app should start on http://localhost:5001

2. **Run automated security tests**:
   ```bash
   # Install required package if needed
   pip install colorama
   
   # Run the test suite
   python test_csrf_security.py
   ```

## Security Implementation Details

### CSRF Protection Flow

1. **Token Generation**:
   - When a user visits a form page, `generate_csrf_token()` creates a unique token
   - Token is stored in the Flask session
   - Token is included as a hidden field in the form

2. **Token Validation**:
   - On POST requests, the `@csrf_protect` decorator checks for the token
   - Validates that the submitted token matches the session token
   - Returns 403 Forbidden if token is missing or invalid

3. **Session Security**:
   - Sessions use secure cookies with HttpOnly and SameSite flags
   - Session timeout is configurable (default: 60 minutes)
   - Secure flag is enabled in production

### Protected Endpoints

The following endpoints have CSRF protection:
- `/admin/login` - Admin login form
- `/org/login` - Organization login form  
- `/admin/organizations/create` - Create organization form
- `/org/users/create` - Create user form

## Manual Testing Procedures

### Test 1: Verify Forms Load Without 403 Error

1. Navigate to http://localhost:5001/admin/login
2. **Expected**: Page loads successfully showing login form
3. **Verify**: View page source and confirm CSRF token is present:
   ```html
   <input type="hidden" name="csrf_token" value="[random-token-here]"/>
   ```

### Test 2: Verify Login Works With Valid Credentials

1. Go to http://localhost:5001/admin/login
2. Enter credentials:
   - Username: `admin`
   - Password: `admin123`
3. Click "Login"
4. **Expected**: Redirected to admin dashboard
5. **Verify**: No 403 error occurs

### Test 3: Verify CSRF Protection Blocks Invalid Requests

Using curl or a tool like Postman:

```bash
# This should fail with 403
curl -X POST http://localhost:5001/admin/login \
  -d "username=admin&password=admin123" \
  -v

# Response should be 403 Forbidden
```

### Test 4: Cross-Site Attack Simulation

1. Create a malicious HTML file:
```html
<!DOCTYPE html>
<html>
<body>
<h1>Malicious Site</h1>
<form action="http://localhost:5001/admin/login" method="POST">
  <input type="hidden" name="username" value="admin">
  <input type="hidden" name="password" value="admin123">
  <input type="submit" value="Click me for free money!">
</form>
</body>
</html>
```

2. Open this file in a browser and submit the form
3. **Expected**: 403 Forbidden error
4. **Verify**: The attack is blocked

## Security Checklist

### ✅ CSRF Protection
- [x] All POST forms include CSRF token
- [x] Missing tokens result in 403 error
- [x] Invalid tokens result in 403 error
- [x] Tokens are unique per session
- [x] Tokens are cryptographically secure (32+ characters)

### ✅ Session Security
- [x] Session cookies have HttpOnly flag
- [x] Session cookies have SameSite=Lax
- [x] Sessions timeout after inactivity
- [x] Secure flag enabled in production

### ✅ Security Headers
- [x] X-Content-Type-Options: nosniff
- [x] X-Frame-Options: DENY
- [x] X-XSS-Protection: 1; mode=block
- [x] Referrer-Policy: strict-origin-when-cross-origin
- [x] Content-Security-Policy (environment-specific)

### ✅ Rate Limiting
- [x] Login endpoints have rate limiting
- [x] 5 attempts per 5 minutes for admin login
- [x] 10 attempts per 5 minutes for org login
- [x] Returns 429 Too Many Requests when exceeded

## Troubleshooting

### "CSRF token missing" (403 Error)

**Cause**: Form doesn't include CSRF token
**Fix**: Ensure template includes:
```html
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}"/>
```

### "Invalid CSRF token" (403 Error)

**Cause**: Token mismatch or expired session
**Fix**: 
- Clear browser cookies and try again
- Check session configuration
- Verify SECRET_KEY is set

### Rate Limit Exceeded (429 Error)

**Cause**: Too many failed login attempts
**Fix**: Wait for the time specified in Retry-After header

## Production Considerations

1. **Environment Variables**:
   ```bash
   # Required for production
   export ENVIRONMENT=production
   export UI_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
   export ADMIN_PASSWORD_HASH=$(python -c "import bcrypt; print(bcrypt.hashpw(b'your-secure-password', bcrypt.gensalt()).decode())")
   ```

2. **HTTPS Required**:
   - In production, always use HTTPS
   - Secure cookie flag will be automatically enabled
   - HSTS header will be set

3. **CSP Policy**:
   - Review and adjust Content-Security-Policy for your needs
   - Current policy is restrictive for security

## Summary

The CSRF protection implementation:
- ✅ Prevents cross-site request forgery attacks
- ✅ Maintains user-friendly experience
- ✅ Follows security best practices
- ✅ Works correctly with form submissions
- ✅ Properly integrated with Flask sessions

The system is secure and ready for use!