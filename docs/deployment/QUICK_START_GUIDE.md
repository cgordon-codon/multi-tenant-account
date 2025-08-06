# Quick Start Guide

Get the Multi-Tenant SaaS Platform running in under 5 minutes.

## 🚀 5-Minute Setup

### Prerequisites
- Docker and Docker Compose installed
- curl or similar HTTP client
- Web browser

### 1. Clone and Start (2 minutes)

```bash
# Clone the repository
git clone <repository-url>
cd multi-tenant-accounts

# Start all services
docker-compose up -d

# Wait for services to be healthy (check status)
docker-compose ps
```

**Expected Output:**
```
NAME           STATUS                    PORTS
saas_backend   Up (healthy)             0.0.0.0:8000->8000/tcp
saas_db        Up (healthy)             0.0.0.0:5433->5432/tcp  
saas_redis     Up (healthy)             0.0.0.0:6380->6379/tcp
saas_ui        Up (healthy)             0.0.0.0:5001->5000/tcp
```

### 2. Verify Installation (1 minute)

```bash
# Test backend API
curl http://localhost:8000/health

# Expected response:
# {"status":"healthy","database":"connected","timestamp":"...","version":"0.1.0"}

# Test UI application
curl http://localhost:5001/health

# Expected response:
# {"status":"healthy","backend_status":"healthy","service":"ui","timestamp":"..."}
```

### 3. Access Applications (1 minute)

**Web Interface**: http://localhost:5001
- Modern Bootstrap UI for organization and user management
- Registration and login forms
- Admin dashboard

**API Documentation**: http://localhost:8000/docs
- Interactive Swagger UI
- Complete API reference
- Try endpoints directly

### 4. Test API Functionality (1 minute)

```bash
# Create an organization
ORG_RESPONSE=$(curl -s -X POST http://localhost:8000/orgs/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Test Company"}')

echo $ORG_RESPONSE

# Extract API credentials (using jq if available)
API_KEY=$(echo $ORG_RESPONSE | jq -r '.api_key')
API_SECRET=$(echo $ORG_RESPONSE | jq -r '.api_secret')
ORG_ID=$(echo $ORG_RESPONSE | jq -r '.id')

# Create a user
curl -s -X POST http://localhost:8000/orgs/$ORG_ID/users/ \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -H "X-API-Secret: $API_SECRET" \
  -d '{
    "email": "test@example.com",
    "password": "SecurePassword123@",
    "first_name": "Test",
    "last_name": "User"
  }'

# List users for the organization
curl -s -X GET http://localhost:8000/users/ \
  -H "X-API-Key: $API_KEY" \
  -H "X-API-Secret: $API_SECRET"
```

## ✅ Success Indicators

You've successfully set up the platform when:
- All 4 services show "Up (healthy)" status
- Backend health endpoint returns "healthy" status
- UI health endpoint returns "healthy" status  
- You can create organizations and users via API
- Web interface loads properly

## 🎯 What You Have Running

### Services
- **Backend API** (FastAPI): http://localhost:8000
- **Web UI** (Flask): http://localhost:5001  
- **Database** (PostgreSQL): localhost:5433
- **Cache** (Redis): localhost:6380

### Features Available
- ✅ Multi-tenant organization management
- ✅ User creation and management
- ✅ API key authentication
- ✅ Web-based admin interface
- ✅ Database with proper multi-tenant isolation
- ✅ Comprehensive API documentation

## 🧪 Testing Multi-Tenant Isolation

Verify that organizations can only see their own data:

```bash
# Create second organization
ORG2_RESPONSE=$(curl -s -X POST http://localhost:8000/orgs/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Another Company"}')

ORG2_API_KEY=$(echo $ORG2_RESPONSE | jq -r '.api_key')
ORG2_API_SECRET=$(echo $ORG2_RESPONSE | jq -r '.api_secret')

# List users with second organization's credentials
# Should return empty array (no access to first organization's users)
curl -s -X GET http://localhost:8000/users/ \
  -H "X-API-Key: $ORG2_API_KEY" \
  -H "X-API-Secret: $ORG2_API_SECRET"
```

## 🔧 Common Quick Start Issues

### Issue: Services Not Starting
```bash
# Check logs
docker-compose logs

# Common solutions:
# 1. Port conflicts - change ports in docker-compose.yml
# 2. Insufficient memory - ensure Docker has enough resources
# 3. Permission issues - check Docker permissions
```

### Issue: "Port Already in Use"
```bash
# Find which process is using the port
lsof -i :8000   # or :5001, :5433, :6380

# Stop conflicting services or change ports in docker-compose.yml
```

### Issue: Health Checks Failing
```bash
# Wait longer for services to start
sleep 30
docker-compose ps

# Check individual service logs
docker-compose logs backend
docker-compose logs db
```

### Issue: Database Connection Errors
```bash
# Restart services in order
docker-compose down
docker-compose up -d db
sleep 10
docker-compose up -d
```

## 🛠️ Development Workflow

### Making Changes

```bash
# View logs in real-time
docker-compose logs -f

# Restart individual services
docker-compose restart backend
docker-compose restart ui

# Rebuild after code changes
docker-compose up -d --build
```

### Running Tests

```bash
# Run all tests
docker-compose exec backend python -m pytest

# Run specific test files
docker-compose exec backend python -m pytest test_security.py -v
docker-compose exec backend python -m pytest integration_tests.py -v
```

### Database Operations

```bash
# Access database directly
docker-compose exec db psql -U saasuser -d saas_db

# Run migrations
docker-compose exec backend alembic upgrade head

# Check migration status
docker-compose exec backend alembic current
```

## 📊 Monitoring Your Installation

### Service Health
```bash
# Check all services status
docker-compose ps

# View resource usage
docker stats

# Check service logs
docker-compose logs -f backend
```

### Database Health
```bash
# Check database connectivity
docker-compose exec backend python -c "from app.core import engine; print('DB Connected:', engine.connect())"

# View database tables
docker-compose exec db psql -U saasuser -d saas_db -c "\dt"

# Check organization count
docker-compose exec db psql -U saasuser -d saas_db -c "SELECT COUNT(*) FROM organizations;"
```

## 🎓 Next Steps

After completing the quick start:

### 1. Explore the API (10 minutes)
- Open http://localhost:8000/docs
- Try different endpoints in the Swagger UI
- Review the complete API documentation

### 2. Use the Web Interface (10 minutes)
- Visit http://localhost:5001
- Create organizations through the UI
- Manage users through the web interface

### 3. Review the Architecture (15 minutes)
- Read the main [README.md](README.md)
- Understand the multi-tenant architecture
- Review the security features

### 4. Run the Test Suite (5 minutes)
```bash
# Run comprehensive tests
docker-compose exec backend python -m pytest --cov=app tests/ -v
```

### 5. Prepare for Production (when ready)
- Review [PRODUCTION_READINESS_ASSESSMENT.md](PRODUCTION_READINESS_ASSESSMENT.md)
- Complete [SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md)
- Follow [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md)

## 📖 Documentation

- **[README.md](README.md)** - Complete documentation
- **[API_DOCUMENTATION.md](API_DOCUMENTATION.md)** - API reference
- **[PRODUCTION_READINESS_ASSESSMENT.md](PRODUCTION_READINESS_ASSESSMENT.md)** - Production guide

## 🆘 Getting Help

If you encounter issues:

1. **Check the logs**: `docker-compose logs service-name`
2. **Verify prerequisites**: Docker version, available ports, system resources
3. **Review troubleshooting**: Check the main README.md troubleshooting section
4. **Clean restart**: `docker-compose down -v && docker-compose up -d`

## 🎉 Success!

You now have a fully functional multi-tenant SaaS platform running locally. The system includes:

- ✅ Secure multi-tenant architecture
- ✅ RESTful API with authentication
- ✅ Modern web interface
- ✅ Comprehensive testing
- ✅ Production-ready foundation

**Total Setup Time**: ~5 minutes  
**Next Steps**: Explore the features and review the complete documentation!