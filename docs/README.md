# Multi-Tenant SaaS Platform

A comprehensive, production-ready multi-tenant SaaS application built with FastAPI, Flask, PostgreSQL, and Docker. Features robust multi-tenant isolation, comprehensive API authentication, and a modern web interface.

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose
- Git
- curl (for API testing)

### Development Setup (5 minutes)

1. **Clone and Start**
   ```bash
   git clone <repository-url>
   cd multi-tenant-accounts
   docker-compose up -d
   ```

2. **Verify Installation**
   ```bash
   # Check all services are running
   docker-compose ps
   
   # Test API health
   curl http://localhost:8000/health
   
   # Test UI health  
   curl http://localhost:5001/health
   ```

3. **Access Applications**
   - **API Documentation**: http://localhost:8000/docs
   - **Web Interface**: http://localhost:5001
   - **Database**: localhost:5433 (user: saasuser, password: saaspass123)
   - **Redis**: localhost:6380

## 📋 Table of Contents

- [Architecture Overview](#architecture-overview)
- [Features](#features)
- [API Usage](#api-usage)
- [Development Guide](#development-guide)
- [Testing](#testing)
- [Production Deployment](#production-deployment)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## 🏗️ Architecture Overview

### System Components

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Web UI        │    │   FastAPI       │    │   PostgreSQL    │
│   (Flask)       │◄──►│   Backend       │◄──►│   Database      │
│   Port: 5001    │    │   Port: 8000    │    │   Port: 5433    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │   Redis Cache   │
                    │   Port: 6380    │
                    └─────────────────┘
```

### Multi-Tenant Architecture

- **Tenant Isolation**: Organization-based data separation using tenant_id
- **Row Level Security**: PostgreSQL RLS policies for data isolation
- **API Authentication**: API key/secret pairs per organization
- **Secure Defaults**: Strong password policies and encrypted secrets

### Technology Stack

**Backend (FastAPI)**
- Python 3.11 with asyncio support
- SQLAlchemy ORM with Alembic migrations
- Pydantic for data validation
- bcrypt for password hashing
- JWT for authentication tokens

**Frontend (Flask)**
- Bootstrap 5 for responsive UI
- Jinja2 templating
- RESTful API integration
- Form validation and error handling

**Database & Caching**
- PostgreSQL 15 with Row Level Security
- Redis for caching and sessions
- Automated migrations with Alembic
- Connection pooling and optimization

**Infrastructure**
- Docker containers with health checks
- nginx reverse proxy (production)
- Automated backups
- Monitoring and logging

## ✨ Features

### Core Functionality
- ✅ **Multi-tenant Architecture**: Complete data isolation per organization
- ✅ **API Authentication**: Secure API key/secret authentication
- ✅ **User Management**: Create, read, update users within organizations
- ✅ **Organization Management**: Organization creation and configuration
- ✅ **Web Interface**: Modern Bootstrap-based UI
- ✅ **Database Migrations**: Versioned schema management with Alembic

### Security Features
- ✅ **Password Security**: Strong password policies with complexity requirements
- ✅ **Data Encryption**: bcrypt password hashing, encrypted API secrets
- ✅ **Input Validation**: Comprehensive Pydantic validation
- ✅ **CORS Protection**: Configurable cross-origin request policies
- ✅ **SQL Injection Prevention**: Parameterized queries and ORM protection
- ✅ **Rate Limiting Ready**: Architecture prepared for rate limiting

### Developer Experience
- ✅ **Comprehensive Testing**: Integration, security, and workflow tests
- ✅ **API Documentation**: Auto-generated OpenAPI/Swagger docs
- ✅ **Docker Development**: Full containerized development environment
- ✅ **Health Monitoring**: Health endpoints for all services
- ✅ **Structured Logging**: JSON logging with proper levels
- ✅ **Error Handling**: Consistent error responses and exception handling

## 🔌 API Usage

### Authentication
All API endpoints (except organization creation) require API key authentication:

```bash
# Headers required for authenticated requests
X-API-Key: your-api-key
X-API-Secret: your-api-secret
```

### Core Endpoints

#### Create Organization
```bash
curl -X POST http://localhost:8000/orgs/ \\
  -H "Content-Type: application/json" \\
  -d '{\"name\": \"My Company\"}'

# Response includes API credentials for the organization
{
  \"id\": \"123e4567-e89b-12d3-a456-426614174000\",
  \"name\": \"My Company\",
  \"api_key\": \"your-generated-api-key\",
  \"api_secret\": \"your-generated-api-secret\",
  \"created_at\": \"2025-08-04T19:00:00Z\"
}
```

#### Create User
```bash
curl -X POST http://localhost:8000/orgs/{org_id}/users/ \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: your-api-key" \\
  -H "X-API-Secret: your-api-secret" \\
  -d '{
    \"email\": \"user@company.com\",
    \"password\": \"SecurePassword123@\",
    \"first_name\": \"John\",
    \"last_name\": \"Doe\"
  }'
```

#### List Users
```bash
curl -X GET http://localhost:8000/users/ \\
  -H "X-API-Key: your-api-key" \\
  -H "X-API-Secret: your-api-secret"
```

### Password Requirements
- Minimum 8 characters (configurable, default in simple_config.py)
- Must contain uppercase and lowercase letters
- Must contain at least one number
- Special characters recommended but configurable

## 🛠️ Development Guide

### Project Structure
```
multi-tenant-accounts/
├── backend/                 # FastAPI backend application
│   ├── app/
│   │   ├── main.py         # FastAPI application entry point
│   │   ├── models.py       # SQLAlchemy database models
│   │   ├── schemas.py      # Pydantic schemas for validation
│   │   ├── crud.py         # Database operations
│   │   ├── core.py         # Database configuration and utilities
│   │   ├── simple_config.py # Configuration management
│   │   └── auth.py         # Authentication utilities
│   ├── alembic/            # Database migrations
│   ├── tests/              # Backend tests
│   └── Dockerfile          # Backend container configuration
├── ui/                     # Flask UI application
│   ├── app.py              # Flask application
│   ├── templates/          # Jinja2 templates
│   └── Dockerfile          # UI container configuration
├── db/init/                # Database initialization scripts
├── docker-compose.yml      # Development environment
├── docker-compose.prod.yml # Production overrides
└── docs/                   # Documentation
```

### Development Workflow

#### 1. Environment Setup
```bash
# Start development environment
docker-compose up -d

# View logs
docker-compose logs -f

# Access individual services
docker-compose exec backend bash
docker-compose exec ui bash
docker-compose exec db psql -U saasuser -d saas_db
```

#### 2. Database Operations
```bash
# Create new migration
docker-compose exec backend alembic revision --autogenerate -m \"Description\"

# Apply migrations
docker-compose exec backend alembic upgrade head

# Check migration status
docker-compose exec backend alembic current

# Rollback migration
docker-compose exec backend alembic downgrade -1
```

#### 3. Testing
```bash
# Run all tests
docker-compose exec backend python -m pytest

# Run specific test file
docker-compose exec backend python -m pytest test_security.py -v

# Run with coverage
docker-compose exec backend python -m pytest --cov=app tests/

# Run integration tests
docker-compose exec backend python -m pytest integration_tests.py
```

#### 4. Code Quality
```bash
# Format code
docker-compose exec backend black app/
docker-compose exec backend isort app/

# Lint code
docker-compose exec backend flake8 app/
docker-compose exec backend mypy app/
```

### Adding New Features

#### 1. Database Changes
```python
# 1. Update models.py
class NewModel(Base):
    __tablename__ = \"new_table\"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # ... other fields

# 2. Create migration
docker-compose exec backend alembic revision --autogenerate -m \"Add new model\"

# 3. Apply migration
docker-compose exec backend alembic upgrade head
```

#### 2. API Endpoints
```python
# 1. Add schema in schemas.py
class NewModelCreate(BaseModel):
    field: str = Field(..., description=\"Field description\")

# 2. Add CRUD operations in crud.py
def create_new_model(db: Session, data: NewModelCreate):
    # Implementation

# 3. Add endpoint in main.py
@app.post(\"/new-endpoint/\", response_model=NewModelOut)
async def create_new_model_endpoint(data: NewModelCreate, db: Session = Depends(get_db)):
    # Implementation
```

#### 3. UI Pages
```python
# 1. Add route in ui/app.py
@app.route('/new-page')
def new_page():
    return render_template('new_page.html')

# 2. Create template in ui/templates/new_page.html
{% extends \"base.html\" %}
{% block content %}
<!-- Page content -->
{% endblock %}
```

## 🧪 Testing

### Test Coverage
The application includes comprehensive testing:

- **Integration Tests**: End-to-end API workflow testing
- **Security Tests**: Authentication, authorization, and data isolation
- **Unit Tests**: Individual component testing
- **Workflow Tests**: Multi-step business process testing

### Running Tests

#### Full Test Suite
```bash
# Run all tests with coverage
docker-compose exec backend python -m pytest --cov=app tests/ -v

# Generate HTML coverage report
docker-compose exec backend python -m pytest --cov=app --cov-report=html tests/
```

#### Specific Test Categories
```bash
# Security tests
docker-compose exec backend python -m pytest test_security.py -v

# Integration tests
docker-compose exec backend python -m pytest integration_tests.py -v

# Workflow tests
docker-compose exec backend python -m pytest test_workflows.py -v
```

### Test Organization
- `test_security.py` - Authentication, authorization, data isolation
- `integration_tests.py` - End-to-end API testing
- `test_workflows.py` - Multi-step business processes
- `test_alembic_setup.py` - Database migration testing
- `conftest.py` - Test configuration and fixtures

## 🚀 Production Deployment

### ⚠️ Production Readiness Status

**Current Status**: ⚠️ **REQUIRES PREPARATION** - See [PRODUCTION_READINESS_ASSESSMENT.md](PRODUCTION_READINESS_ASSESSMENT.md) for detailed analysis.

**Critical Requirements Before Production:**
- SSL/HTTPS configuration
- Secret management system
- Production database setup
- Monitoring and alerting
- Rate limiting implementation

### Quick Production Setup

#### 1. Review Requirements
```bash
# Read the comprehensive production assessment
cat PRODUCTION_READINESS_ASSESSMENT.md

# Review security checklist
cat SECURITY_CHECKLIST.md

# Follow deployment checklist  
cat DEPLOYMENT_CHECKLIST.md
```

#### 2. Production Configuration
```bash
# Create production environment file
cp .env.example .env.prod

# Generate secure secrets
SECRET_KEY=$(openssl rand -hex 32)
JWT_SECRET_KEY=$(openssl rand -hex 32)
POSTGRES_PASSWORD=$(openssl rand -base64 32)

# Update .env.prod with production values
```

#### 3. Deploy with Production Settings
```bash
# Deploy with production overrides
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Verify deployment
docker-compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

### Infrastructure Requirements

**Minimum Production Requirements:**
- **Compute**: 2 CPU cores, 4GB RAM
- **Storage**: 20GB SSD for database, 10GB for application
- **Network**: Load balancer with SSL termination
- **Monitoring**: Health checks, error tracking, performance monitoring

**Recommended Infrastructure:**
- **Load Balancer**: nginx or cloud load balancer with SSL
- **Database**: Managed PostgreSQL with automated backups
- **Monitoring**: Prometheus + Grafana or cloud monitoring
- **Secrets**: AWS Secrets Manager, Azure Key Vault, or HashiCorp Vault
- **Error Tracking**: Sentry or similar service

### Scaling Considerations

**Horizontal Scaling:**
```yaml
# Scale services independently
docker-compose up -d --scale backend=3 --scale ui=2
```

**Database Scaling:**
- Read replicas for read-heavy workloads
- Connection pooling for high concurrency
- Query optimization and indexing

**Caching Strategy:**
- Redis for session storage
- API response caching
- Database query caching

## 🔧 Troubleshooting

### Common Issues

#### Services Won't Start
```bash
# Check service status
docker-compose ps

# View service logs
docker-compose logs backend
docker-compose logs ui
docker-compose logs db

# Check port conflicts
lsof -i :8000  # backend
lsof -i :5001  # ui
lsof -i :5433  # database
```

#### Database Connection Issues
```bash
# Test database connectivity
docker-compose exec backend python -c \"from app.core import engine; print(engine.connect())\"

# Check database is accepting connections
docker-compose exec db pg_isready -U saasuser

# Reset database (WARNING: destroys data)
docker-compose down -v
docker-compose up -d
```

#### Authentication Issues
```bash
# Verify API credentials are correctly formatted
# Check headers are properly set
# Ensure organization exists in database

# Test authentication manually
curl -v -H \"X-API-Key: your-key\" -H \"X-API-Secret: your-secret\" http://localhost:8000/users/
```

#### Performance Issues
```bash
# Monitor resource usage
docker stats

# Check database performance
docker-compose exec db psql -U saasuser -d saas_db -c \"SELECT * FROM pg_stat_activity;\"

# View slow queries (if enabled)
docker-compose exec db psql -U saasuser -d saas_db -c \"SELECT query, mean_time FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10;\"
```

### Configuration Issues

#### Environment Variables
```bash
# Check environment variables are loaded correctly
docker-compose exec backend env | grep -E \"(DATABASE|SECRET|CORS)\"

# Verify configuration
docker-compose exec backend python -c \"from app.simple_config import *; print(f'DB: {DATABASE_URL}')\"
```

#### CORS Issues
```bash
# Test CORS policy
curl -H \"Origin: http://localhost:3000\" -H \"Access-Control-Request-Method: POST\" -H \"Access-Control-Request-Headers: X-Requested-With\" -X OPTIONS http://localhost:8000/orgs/
```

### Development Issues

#### Hot Reload Not Working
```bash
# Ensure volumes are properly mounted
docker-compose exec backend ls -la /app

# Check file permissions
docker-compose exec backend ls -la /app/app/

# Restart with forced rebuild
docker-compose down
docker-compose up -d --build
```

#### Database Migration Issues
```bash
# Check current migration status
docker-compose exec backend alembic current

# View migration history
docker-compose exec backend alembic history

# Check for conflicts
docker-compose exec backend alembic check

# Force migration (use with caution)
docker-compose exec backend alembic stamp head
```

### Getting Help

1. **Check Logs**: Always start with `docker-compose logs service-name`
2. **Review Documentation**: Check relevant documentation files
3. **Test Individually**: Test components in isolation
4. **Check Network**: Verify services can communicate
5. **Verify Configuration**: Ensure environment variables are correct

### Diagnostic Commands

```bash
# Complete system status
docker-compose ps
docker-compose exec backend curl -s http://localhost:8000/health | jq .
docker-compose exec ui curl -s http://localhost:5000/health | jq .

# Database connectivity test
docker-compose exec backend python -c \"
from app.core import SessionLocal
from app.models import Organization
try:
    db = SessionLocal()
    count = db.query(Organization).count()
    print(f'Database connected. Organizations: {count}')
except Exception as e:
    print(f'Database error: {e}')
finally:
    db.close()
\"

# Service connectivity test
docker-compose exec ui python -c \"
import requests
try:
    response = requests.get('http://backend:8000/health')
    print(f'Backend connectivity: {response.status_code}')
except Exception as e:
    print(f'Backend connectivity error: {e}')
\"
```

## 📖 Documentation

### Available Documentation
- **[PRODUCTION_READINESS_ASSESSMENT.md](PRODUCTION_READINESS_ASSESSMENT.md)** - Comprehensive production readiness analysis
- **[SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md)** - Complete security checklist for production
- **[DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md)** - Step-by-step deployment guide
- **[API_DOCUMENTATION.md](API_DOCUMENTATION.md)** - Complete API reference
- **[DOCKER_README.md](DOCKER_README.md)** - Docker-specific documentation

### API Documentation
- **Swagger UI**: http://localhost:8000/docs (when running)
- **ReDoc**: http://localhost:8000/redoc (when running)

## 🤝 Contributing

### Development Setup
1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make changes and test thoroughly
4. Run the full test suite: `docker-compose exec backend python -m pytest`
5. Submit a pull request

### Code Standards
- **Python**: Follow PEP 8, use Black for formatting
- **Documentation**: Update documentation for new features
- **Testing**: Maintain >90% test coverage
- **Security**: Security review required for authentication changes

### Commit Guidelines
- Use conventional commits: `feat:`, `fix:`, `docs:`, `test:`
- Include tests for new features
- Update documentation as needed

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🏷️ Version

**Current Version**: 0.1.0  
**API Version**: v1  
**Database Schema Version**: Latest migration in alembic/versions/

## 🔗 Links

- **Repository**: [GitHub Repository URL]
- **Issues**: [GitHub Issues URL]  
- **Discussions**: [GitHub Discussions URL]
- **Documentation**: [Documentation Site URL]

---

**Status**: ✅ Development Ready | ⚠️ Production Requires Setup | 🚀 Scalable Architecture

For production deployment, please review the [Production Readiness Assessment](PRODUCTION_READINESS_ASSESSMENT.md) and complete the [Deployment Checklist](DEPLOYMENT_CHECKLIST.md) before proceeding.