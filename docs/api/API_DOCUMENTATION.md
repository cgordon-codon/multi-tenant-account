# Multi-Tenant SaaS API Documentation

A production-ready FastAPI backend implementation for multi-tenant SaaS applications with complete CRUD operations, authentication, and tenant isolation.

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 2. Set Up Database (PostgreSQL)
```bash
# Create database
createdb saas_db

# Run migrations
alembic upgrade head
```

### 3. Start the Server
```bash
# From project root
python run_server.py

# Or directly with uvicorn
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Test the API
```bash
# Run comprehensive test suite
python test_api.py
```

## 📚 API Reference

### Base URL
- **Development**: `http://localhost:8000`
- **API Docs**: `http://localhost:8000/docs` (Swagger)
- **ReDoc**: `http://localhost:8000/redoc`

## 🏢 Organizations

### Create Organization
Create a new tenant organization and receive API credentials.

**Endpoint**: `POST /orgs/`

**Request Body**:
```json
{
    "name": "Acme Corporation",
    "description": "Optional description"
}
```

**Response** (201 Created):
```json
{
    "id": "123e4567-e89b-12d3-a456-426614174000",
    "name": "Acme Corporation", 
    "api_key": "abc123def456...",
    "api_secret": "xyz789uvw012...",
    "created_at": "2024-01-01T12:00:00Z"
}
```

**Important**: Save the `api_secret` immediately - it's only returned once during creation.

## 👤 Users

All user operations require authentication via headers:
- `X-API-Key`: Organization API key
- `X-API-Secret`: Organization API secret

### Create User
Create a new user within the authenticated organization.

**Endpoint**: `POST /orgs/{org_id}/users/`

**Headers**:
```
X-API-Key: your_api_key
X-API-Secret: your_api_secret
Content-Type: application/json
```

**Request Body**:
```json
{
    "email": "john.doe@acmecorp.com",
    "password": "SecurePass123!",
    "first_name": "John",
    "last_name": "Doe",
    "is_active": true
}
```

**Password Requirements**:
- Minimum 8 characters
- At least one uppercase letter
- At least one lowercase letter
- At least one number
- At least one special character (@$!%*?&)

**Response** (201 Created):
```json
{
    "id": "456e7890-e12b-34d5-a678-901234567890",
    "email": "john.doe@acmecorp.com",
    "first_name": "John",
    "last_name": "Doe", 
    "is_active": true,
    "organization_id": "123e4567-e89b-12d3-a456-426614174000",
    "created_at": "2024-01-01T12:30:00Z"
}
```

### List Users
List all users for the authenticated organization with pagination.

**Endpoint**: `GET /users/`

**Headers**:
```
X-API-Key: your_api_key
X-API-Secret: your_api_secret
```

**Query Parameters**:
- `page` (optional): Page number (default: 1)
- `page_size` (optional): Items per page (default: 20, max: 100)

**Response** (200 OK):
```json
[
    {
        "id": "456e7890-e12b-34d5-a678-901234567890",
        "email": "john.doe@acmecorp.com",
        "first_name": "John",
        "last_name": "Doe",
        "is_active": true,
        "organization_id": "123e4567-e89b-12d3-a456-426614174000",
        "created_at": "2024-01-01T12:30:00Z"
    }
]
```

## 🔒 Authentication

The API uses header-based authentication with API key and secret pairs:

1. **Create Organization**: Receive `api_key` and `api_secret`
2. **Store Credentials**: Save both securely (secret is only shown once)
3. **Authenticate Requests**: Include both in headers for protected endpoints

**Authentication Headers**:
```
X-API-Key: your_organization_api_key
X-API-Secret: your_organization_api_secret
```

## 🏗️ Multi-Tenant Architecture

### Tenant Isolation
- **Database Level**: All data is filtered by `organization_id`
- **API Level**: Authentication ensures users can only access their organization's data
- **Shared Schema**: All tenants share the same database schema for efficiency

### Security Features
- **Password Hashing**: bcrypt with salt for all passwords
- **API Secret Hashing**: API secrets are stored hashed, never in plain text
- **Tenant Boundaries**: Strict enforcement of organizational boundaries
- **Input Validation**: Comprehensive validation with Pydantic schemas

## 🔧 System Endpoints

### Health Check
Check API and database connectivity.

**Endpoint**: `GET /health`

**Response** (200 OK):
```json
{
    "status": "healthy",
    "database": "connected",
    "timestamp": "2024-01-01T12:00:00Z",
    "version": "0.1.0"
}
```

**Response** (503 Service Unavailable):
```json
{
    "status": "unhealthy",
    "database": "disconnected", 
    "error": "Database connection failed"
}
```

## ⚠️ Error Responses

All errors follow a consistent format:

**Validation Error** (422):
```json
{
    "code": "validation_error",
    "message": "Validation failed",
    "details": [
        {
            "loc": ["body", "email"],
            "msg": "field required",
            "type": "value_error.missing"
        }
    ]
}
```

**Authentication Error** (401):
```json
{
    "detail": "Invalid API credentials"
}
```

**Authorization Error** (403):
```json
{
    "detail": "Cannot create user for different organization"
}
```

**Not Found Error** (404):
```json
{
    "detail": "Organization not found"
}
```

**Business Logic Error** (400):
```json
{
    "detail": "User with email 'john@example.com' already exists in organization 'Acme Corp'"
}
```

## 📊 Usage Examples

### Complete Workflow Example

```bash
# 1. Create Organization
curl -X POST "http://localhost:8000/orgs/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Company",
    "description": "A test organization"
  }'

# Response:
# {
#   "id": "org-uuid",
#   "name": "Test Company", 
#   "api_key": "abc123...",
#   "api_secret": "xyz789...",
#   "created_at": "2024-01-01T12:00:00Z"
# }

# 2. Create User (using credentials from step 1)
curl -X POST "http://localhost:8000/orgs/org-uuid/users/" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: abc123..." \
  -H "X-API-Secret: xyz789..." \
  -d '{
    "email": "user@testcompany.com",
    "password": "SecurePass123!",
    "first_name": "Test",
    "last_name": "User"
  }'

# 3. List Users
curl -X GET "http://localhost:8000/users/" \
  -H "X-API-Key: abc123..." \
  -H "X-API-Secret: xyz789..."
```

### Python Client Example

```python
import requests

# Configuration
base_url = "http://localhost:8000"

# 1. Create Organization
org_response = requests.post(f"{base_url}/orgs/", json={
    "name": "My Company",
    "description": "Test organization"
})
org_data = org_response.json()

# 2. Set up authentication headers
headers = {
    "X-API-Key": org_data["api_key"],
    "X-API-Secret": org_data["api_secret"]
}

# 3. Create User
user_response = requests.post(
    f"{base_url}/orgs/{org_data['id']}/users/",
    json={
        "email": "user@mycompany.com",
        "password": "SecurePass123!",
        "first_name": "Jane",
        "last_name": "Smith"
    },
    headers=headers
)

# 4. List Users
users_response = requests.get(f"{base_url}/users/", headers=headers)
users = users_response.json()
print(f"Created {len(users)} users")
```

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the backend directory:

```env
# Database
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/saas_db
ASYNC_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/saas_db

# Security
SECRET_KEY=your-super-secret-key-change-in-production

# Environment
ENVIRONMENT=development
DEBUG=true
```

### Database Models

#### Organization
- `id`: UUID primary key
- `name`: Unique organization name
- `api_key`: Unique API key for authentication
- `api_secret_hash`: Hashed API secret
- `description`: Optional description
- `is_active`: Active status
- `created_at/updated_at`: Timestamps

#### User
- `id`: UUID primary key
- `email`: Email (unique per organization)
- `password_hash`: Hashed password
- `organization_id`: Foreign key to organization
- `first_name/last_name`: Optional names
- `is_active`: Active status
- `is_admin`: Admin privileges flag
- `email_verified`: Email verification status
- `created_at/updated_at`: Timestamps

## 🚀 Production Deployment

### Security Checklist
- [ ] Change default SECRET_KEY
- [ ] Use environment variables for sensitive data
- [ ] Enable HTTPS/TLS
- [ ] Configure proper CORS origins
- [ ] Set up database connection pooling
- [ ] Implement rate limiting
- [ ] Add request logging and monitoring
- [ ] Regular security updates

### Performance Optimization
- [ ] Database indexing (already included)
- [ ] Connection pooling
- [ ] Caching layer (Redis)
- [ ] Load balancing
- [ ] Database read replicas
- [ ] API rate limiting

## 🧪 Testing

Run the comprehensive test suite:

```bash
# Make sure server is running
python run_server.py

# In another terminal, run tests
python test_api.py
```

The test suite covers:
- ✅ Health check functionality
- ✅ Organization creation with API credentials
- ✅ User creation with proper authentication
- ✅ User listing with pagination
- ✅ Authentication failure handling
- ✅ Multi-tenant data isolation

## 📝 API Design Principles

1. **RESTful Design**: Following REST conventions for predictable API behavior
2. **Multi-Tenant Security**: Strict tenant isolation at all levels
3. **Production Ready**: Comprehensive error handling, logging, and validation
4. **Scalable Architecture**: Designed for horizontal scaling and high availability
5. **Developer Experience**: Clear documentation, consistent responses, helpful error messages

## 🔍 Monitoring and Observability

### Health Monitoring
- `/health` endpoint for load balancer health checks
- Database connectivity verification
- Structured error responses for debugging

### Logging
- Structured logging with different levels
- Security event logging (authentication attempts)
- Request/response logging for debugging
- Error tracking with full context

### Metrics (Recommended for Production)
- Request latency and throughput
- Authentication success/failure rates
- Database query performance
- Error rates by endpoint
- Tenant usage statistics

This API provides a solid foundation for building scalable multi-tenant SaaS applications with proper security, isolation, and production-ready features.