# Comprehensive Input Validation and Sanitization Framework - Integration Guide

This guide explains how to integrate and use the enhanced validation framework across both FastAPI backend and Flask UI applications.

## Overview

The framework provides comprehensive protection against:
- SQL injection attacks
- XSS (Cross-Site Scripting) attacks  
- Command injection attacks
- Path traversal attacks
- File upload security threats
- Password security weaknesses
- Business logic violations
- Rate limiting bypass attempts

## Framework Components

### Backend (FastAPI) Components

#### 1. Core Validation Framework (`app/validation/`)
- **`core.py`**: Core exceptions and validation context
- **`sanitizers.py`**: Comprehensive sanitization functions
- **`validators.py`**: Business logic and security validators
- **`security_validators.py`**: Advanced Pydantic validators
- **`decorators.py`**: FastAPI endpoint decorators
- **`error_handlers.py`**: Secure error handling

#### 2. Enhanced Schemas (`app/schemas_enhanced.py`)
- Drop-in replacement for existing `schemas.py`
- All models enhanced with security validation
- Comprehensive error messages
- Business logic validation

### Frontend (Flask) Components

#### 1. Flask Validation Framework (`flask_ui/validation/`)
- **`validators.py`**: Enhanced WTForms validators
- **`forms.py`**: Secure form implementations
- **`security.py`**: Security utilities and helpers

## Installation

### 1. Install Dependencies

**Backend:**
```bash
cd backend/
pip install -r requirements.txt
```

**Flask UI:**
```bash
cd backend/flask_ui/
pip install -r requirements.txt
```

### 2. Replace Existing Schemas

**Backend Integration:**
```python
# Replace existing schemas import
# from .schemas import OrgCreate, UserCreate, AdminUserCreate
from .schemas_enhanced import OrgCreate, UserCreate, AdminUserCreate
```

**Add Error Handlers to FastAPI App:**
```python
from app.validation.error_handlers import (
    create_validation_error_handler,
    create_security_error_handler,
    create_generic_error_handler
)

# Add to your FastAPI app
app.add_exception_handler(RequestValidationError, create_validation_error_handler())
app.add_exception_handler(SecurityValidationError, create_security_error_handler())
app.add_exception_handler(Exception, create_generic_error_handler())
```

### 3. Update Flask Forms

**Replace existing forms:**
```python
# Replace imports in Flask app
from flask_ui.validation.forms import (
    SecureLoginForm, SecureOrganizationForm, SecureUserForm
)

# Update routes to use new forms
@app.route('/login', methods=['GET', 'POST'])
def login():
    form = SecureLoginForm()  # Enhanced security validation
    if form.validate_on_submit():
        # Form data is already sanitized and validated
        email = form.email.data
        password = form.password.data
        # ... rest of login logic
```

## Usage Examples

### 1. FastAPI Endpoint with Validation

```python
from fastapi import FastAPI, Depends, HTTPException
from app.validation.decorators import validate_and_sanitize, sanitize_inputs
from app.validation.sanitizers import sanitize_html, sanitize_sql
from app.schemas_enhanced import OrgCreate, OrgCreateResponse

@app.post("/orgs/", response_model=OrgCreateResponse)
@validate_and_sanitize(
    sanitizers={
        'name': sanitize_html,
        'description': sanitize_html
    }
)
async def create_organization(org_data: OrgCreate):
    # org_data is fully validated and sanitized
    # Security validation has already been applied
    return create_org_logic(org_data)
```

### 2. Flask Form with Security Validation

```python
from flask import render_template, redirect, flash
from flask_ui.validation.forms import SecureOrganizationForm

@app.route('/orgs/create', methods=['GET', 'POST'])
def create_organization():
    form = SecureOrganizationForm()
    
    if form.validate_on_submit():
        # All data is validated and sanitized
        org_data = {
            'name': form.name.data,           # Already sanitized
            'description': form.description.data  # Already sanitized
        }
        
        # Make API call with clean data
        response = make_api_request('POST', '/orgs/', data=org_data)
        
        if response and response.status_code == 201:
            flash('Organization created successfully!', 'success')
            return redirect(url_for('list_organizations'))
        else:
            flash('Failed to create organization', 'error')
    
    return render_template('orgs/create.html', form=form)
```

### 3. Custom Validation

```python
# Custom business logic validator
from app.validation.validators import validate_business_logic

def validate_organization_name_uniqueness(name, form):
    """Custom validator for organization name uniqueness."""
    existing_orgs = get_existing_organization_names()  # Your function
    return name.lower() not in [org.lower() for org in existing_orgs]

# Use in form
from flask_ui.validation.validators import BusinessLogicValidator

class CustomOrganizationForm(SecureOrganizationForm):
    name = StringField('Organization Name', validators=[
        DataRequired(),
        SecureLength(min=2, max=100),
        NoSQLInjection(),
        NoXSS(),
        BusinessLogicValidator(
            validate_organization_name_uniqueness,
            message="Organization name already exists"
        )
    ])
```

### 4. File Upload Security

```python
# Flask file upload with security
from flask_ui.validation.forms import SecureFileUploadForm
from flask_ui.validation.security import validate_file_security

@app.route('/upload', methods=['GET', 'POST'])
def upload_file():
    form = SecureFileUploadForm()
    
    if form.validate_on_submit():
        file = form.file.data
        
        # Additional security validation
        is_valid, error_msg = validate_file_security(
            file, 
            max_size=10*1024*1024,  # 10MB
            allowed_types=['image/jpeg', 'image/png', 'application/pdf']
        )
        
        if is_valid:
            # File is safe to process
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            flash('File uploaded successfully!', 'success')
        else:
            flash(f'File upload failed: {error_msg}', 'error')
    
    return render_template('upload.html', form=form)
```

## Security Features

### 1. Input Sanitization

**Automatic HTML Sanitization:**
```python
# All string inputs are automatically sanitized
user_input = "<script>alert('xss')</script>Safe content"
sanitized = sanitize_html(user_input)
# Result: "&lt;script&gt;alert('xss')&lt;/script&gt;Safe content"
```

**SQL Injection Prevention:**
```python
# SQL patterns are detected and blocked
malicious_input = "'; DROP TABLE users; --"
try:
    sanitized = sanitize_sql(malicious_input)
except SanitizationError as e:
    # Malicious SQL content detected and blocked
    log_security_event("sql_injection_attempt", {"input": malicious_input})
```

### 2. Password Security

**Strong Password Enforcement:**
```python
# Passwords are validated for strength
password = "WeakPass123"
result = validate_password_strength(password)
if not result.is_valid:
    for error in result.errors:
        print(f"Password error: {error.message}")
```

**Admin Password Requirements:**
```python
# Admin passwords have stricter requirements
admin_password = "AdminSecureP@ssw0rd123!"
result = validate_password_strength(admin_password, is_admin=True)
```

### 3. File Upload Security

**Comprehensive File Validation:**
```python
file_content = b"file content here"
filename = "document.pdf"
content_type = "application/pdf"

result = validate_file_upload(file_content, filename, content_type)
if result.is_valid:
    print("File is safe to process")
    file_info = result.sanitized_value
else:
    for error in result.errors:
        print(f"File security error: {error.message}")
```

### 4. Rate Limiting

**Request Rate Limiting:**
```python
from flask_ui.validation.security import check_rate_limit, record_attempt

# Check if user can make request
user_id = session.get('user_id', request.remote_addr)
is_allowed, remaining = check_rate_limit(user_id, max_attempts=5, window_minutes=15)

if is_allowed:
    # Process request
    record_attempt(user_id)  # Record successful attempt
else:
    flash(f'Too many attempts. Try again later.', 'error')
```

## Security Monitoring

### 1. Security Event Logging

```python
from flask_ui.validation.security import log_security_event

# Log security incidents
log_security_event(
    "sql_injection_attempt", 
    {
        "field": "organization_name",
        "malicious_input": "'; DROP TABLE orgs; --",
        "user_id": session.get('user_id'),
        "ip_address": request.remote_addr
    },
    severity="error"
)
```

### 2. Error Handling

**Secure Error Messages:**
- Never expose internal system details
- Log full details for security monitoring
- Provide user-friendly messages
- Classify security risks appropriately

## Testing

### Run Security Tests

```bash
# Backend security tests
cd backend/
python -m pytest tests/test_validation_security.py -v

# Test specific security features
python -m pytest tests/test_validation_security.py::TestSQLInjectionPrevention -v
python -m pytest tests/test_validation_security.py::TestXSSPrevention -v
python -m pytest tests/test_validation_security.py::TestFileUploadSecurity -v
```

### Manual Security Testing

```bash
# Test SQL injection attempts
curl -X POST "http://localhost:8000/orgs/" \
  -H "Content-Type: application/json" \
  -d '{"name": "Test Org'; DROP TABLE organizations; --"}'

# Test XSS attempts  
curl -X POST "http://localhost:8000/orgs/" \
  -H "Content-Type: application/json" \
  -d '{"name": "<script>alert('\''xss'\'')</script>", "description": "Safe description"}'
```

## Performance Considerations

### 1. Validation Caching
- Form tokens are cached with expiration
- Rate limiting uses in-memory storage (use Redis in production)
- Validation results can be cached for repeated inputs

### 2. Optimization Tips
- Use `@sanitize_inputs` decorator for automatic sanitization
- Enable validation caching for repeated patterns
- Configure appropriate rate limiting windows
- Use async validation where possible

## Production Deployment

### 1. Environment Configuration

```bash
# Security settings
ENABLE_SECURITY_VALIDATION=true
LOG_SECURITY_EVENTS=true
CSRF_ENABLED=true
RATE_LIMITING_ENABLED=true

# Redis for caching (production)
REDIS_URL=redis://localhost:6379/0
```

### 2. Monitoring Setup

```python
# Add security monitoring
import structlog

security_logger = structlog.get_logger("security")

# Monitor validation failures
@app.middleware("http")
async def log_validation_failures(request, call_next):
    try:
        response = await call_next(request)
        return response
    except ValidationError as e:
        security_logger.error("validation_failure", 
                            ip=request.client.host,
                            error=str(e))
        raise
```

### 3. Database Security

```sql
-- Enable Row Level Security
ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Create security policies (if using RLS)
CREATE POLICY org_isolation ON organizations 
  USING (id = current_setting('app.current_org_id')::uuid);
```

## Troubleshooting

### Common Issues

1. **Validation Too Strict**: Adjust validation parameters in forms/schemas
2. **False Positives**: Refine security patterns in `validators.py`
3. **Performance Issues**: Enable caching and optimize validation logic
4. **Integration Errors**: Check import paths and dependency versions

### Debug Mode

```python
# Enable debug logging for validation
import logging
logging.getLogger('app.validation').setLevel(logging.DEBUG)

# Test validation in isolation
from app.validation.validators import validate_password_strength
result = validate_password_strength("test_password", is_admin=True)
print(f"Valid: {result.is_valid}")
for error in result.errors:
    print(f"Error: {error.message}")
```

## Migration from Existing Code

### 1. Schema Migration

```python
# Old code
from .schemas import UserCreate

# New code  
from .schemas_enhanced import UserCreate
# All existing functionality preserved with enhanced security
```

### 2. Form Migration

```python
# Old Flask form
class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])

# New secure form
from flask_ui.validation.forms import SecureLoginForm
# Use SecureLoginForm instead - all security enhancements included
```

### 3. Gradual Migration

1. Start with new forms for critical endpoints (login, registration)
2. Migrate schemas one model at a time  
3. Add error handlers incrementally
4. Enable security monitoring
5. Run comprehensive testing

## Support and Maintenance

### 1. Security Updates
- Regularly update validation patterns
- Monitor security logs for new attack patterns
- Update dependencies for security patches
- Review and update business logic rules

### 2. Performance Monitoring
- Monitor validation response times
- Track false positive rates
- Optimize frequently used validators
- Cache validation results where appropriate

This framework provides comprehensive protection while maintaining usability and performance. All components are designed to work together seamlessly while providing detailed security monitoring and logging capabilities.