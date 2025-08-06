# Security Migration Guide

This guide helps you migrate from the previous security configuration to the new comprehensive security setup.

## Breaking Changes

### 1. CORS Configuration

**Old Configuration:**
```python
# Allowed all origins with wildcard
CORS_ALLOW_ORIGINS=["*"]
```

**New Configuration:**
```bash
# Must explicitly list allowed origins
CORS_ALLOW_ORIGINS=https://app.example.com,https://admin.example.com
```

**Migration Steps:**
1. Identify all frontend domains that need API access
2. Update your `.env` file with explicit origins
3. Test CORS functionality before deploying to production

### 2. Required Environment Variables

**New Required Variables for Production:**

Backend:
- `CORS_ALLOW_ORIGINS` - Must be explicitly set for staging/production
- `SECRET_KEY` - No default values allowed in production
- `JWT_SECRET_KEY` - No default values allowed in production

UI:
- `UI_SECRET_KEY` - No default values allowed in production
- `ADMIN_PASSWORD_HASH` - Must be a proper bcrypt hash

### 3. Security Headers

The application now automatically adds security headers. If you have a reverse proxy (nginx, Apache), ensure it doesn't conflict with application headers.

## Step-by-Step Migration

### Step 1: Update Environment Files

1. Copy the new `.env.example` files:
```bash
cp backend/.env.example backend/.env
cp ui/.env.example ui/.env
```

2. Update with your actual values:
```bash
# Generate new secrets
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32))"
python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(32))"
python -c "import secrets; print('UI_SECRET_KEY=' + secrets.token_urlsafe(32))"

# Generate admin password hash
python -c "import bcrypt; print('ADMIN_PASSWORD_HASH=' + bcrypt.hashpw(b'your-secure-password', bcrypt.gensalt()).decode())"
```

### Step 2: Update CORS Origins

1. List all domains that access your API:
   - Production frontend URL
   - Staging frontend URL
   - Admin panel URL
   - Mobile app domains (if applicable)

2. Update backend `.env`:
```bash
CORS_ALLOW_ORIGINS=https://app.yourdomain.com,https://admin.yourdomain.com
```

### Step 3: Update Application Code

1. Pull the latest changes
2. Install new dependencies (if any):
```bash
cd backend
pip install -r requirements.txt

cd ../ui
pip install -r requirements.txt
```

### Step 4: Test Security Headers

1. Start the application in development mode
2. Check headers with curl:
```bash
curl -I http://localhost:8000/health
curl -I http://localhost:5000/
```

3. Verify security headers are present

### Step 5: Update Templates (Flask UI)

Add CSRF tokens to all forms:

```html
<!-- Before -->
<form method="POST" action="/login">
    <input type="text" name="username">
    <input type="password" name="password">
    <button type="submit">Login</button>
</form>

<!-- After -->
<form method="POST" action="/login">
    <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <input type="text" name="username">
    <input type="password" name="password">
    <button type="submit">Login</button>
</form>
```

### Step 6: Deploy to Staging

1. Deploy to staging environment first
2. Test all functionality:
   - [ ] API endpoints accessible from frontend
   - [ ] No CORS errors in browser console
   - [ ] Forms submit successfully with CSRF protection
   - [ ] Rate limiting works on login endpoints
   - [ ] Security headers visible in browser dev tools

### Step 7: Production Deployment

1. Ensure all environment variables are set
2. Verify HTTPS is enabled
3. Deploy the application
4. Run security header tests:
   - https://securityheaders.com
   - https://observatory.mozilla.org

## Rollback Plan

If issues occur, you can temporarily relax security while fixing:

1. **CORS Issues**: Add problematic origin to CORS_ALLOW_ORIGINS
2. **CSP Issues**: Switch to development mode temporarily
3. **CSRF Issues**: Remove @csrf_protect decorator (not recommended)

## Common Issues and Solutions

### Issue: "CORS origin not allowed"

**Solution**: Add the origin to CORS_ALLOW_ORIGINS in backend .env

### Issue: "CSP violation: inline script blocked"

**Solution**: 
- Move inline scripts to external files
- Or temporarily add 'unsafe-inline' to script-src (not recommended for production)

### Issue: "CSRF token missing"

**Solution**: 
- Ensure form includes csrf_token field
- Check that sessions are working properly

### Issue: "Rate limit exceeded"

**Solution**:
- Increase rate limit in configuration
- Implement proper retry logic in frontend

## Monitoring

After deployment, monitor:

1. **Error Logs**: Watch for CORS or CSP violations
2. **Security Headers**: Regular checks with online tools
3. **Rate Limiting**: Monitor for legitimate users hitting limits
4. **Performance**: Ensure security headers don't impact performance

## Need Help?

If you encounter issues during migration:

1. Check the detailed configuration guide: `SECURITY_HEADERS_CONFIGURATION.md`
2. Review error logs for specific security violations
3. Test with browser developer tools open
4. Start with development environment settings and gradually tighten