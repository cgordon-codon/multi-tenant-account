# Enhanced Flask Backend APIs - Multi-Tenant SaaS Platform

## Overview

This enhancement transforms the Flask UI from a basic interface into a fully functional, data-driven application with comprehensive API endpoints supporting:

- **SDV Data Generation**: Real-time synthetic data generation with progress tracking
- **Advanced Analytics**: Dashboard metrics, usage trends, and performance monitoring
- **Real-time Features**: WebSocket and Server-Sent Events for live updates
- **Enhanced Data Management**: Advanced search, filtering, and export capabilities
- **User Experience**: Notifications, preferences, and activity feeds

## New Components

### 1. API Routes (`api_routes.py`)
Comprehensive API endpoints organized into categories:

**SDV Data Generation APIs:**
- `POST /api/sdv/generate` - Start data generation with parameters
- `GET /api/sdv/progress/{job_id}` - Real-time progress tracking
- `GET /api/sdv/quality/{job_id}` - Quality metrics and assessment
- `GET /api/sdv/history` - Generation history with statistics
- `POST /api/sdv/export` - Export generated data in various formats

**Analytics APIs:**
- `GET /api/analytics/dashboard` - Dashboard metrics and KPIs
- `GET /api/analytics/usage` - Usage trends and statistics
- `GET /api/analytics/performance` - System performance metrics
- `GET /api/analytics/security` - Security events and audit logs
- `GET /api/analytics/organizations` - Multi-tenant analytics (admin only)

**Enhanced Data Management:**
- `GET /api/users/search` - Advanced user search with filters
- `POST /api/users/bulk` - Bulk user operations (export, delete, update)
- `GET /api/organizations/stats` - Organization statistics
- `POST /api/data/export` - Data export in multiple formats

**User Experience APIs:**
- `GET /api/notifications` - User notifications and alerts
- `POST /api/preferences` - Save user preferences (theme, settings)
- `GET /api/activity` - Recent activity feed
- `POST /api/feedback` - User feedback collection

### 2. Real-time Features (`realtime_features.py`)
WebSocket and Server-Sent Events implementation:

**WebSocket Support:**
- Real-time job progress updates
- Dashboard live updates
- System alerts and notifications
- User presence and activity tracking

**Server-Sent Events (SSE):**
- `/api/stream/dashboard` - Dashboard updates stream
- `/api/stream/notifications` - Notifications stream
- `/api/stream/jobs/{job_id}` - Job progress stream

**Background Processing:**
- Simulated SDV data generation with progress updates
- Periodic system status broadcasts
- Job queue management and status tracking

### 3. Enhanced Flask App Integration
Updated `app.py` with:
- Redis connection for caching and sessions
- API blueprint registration
- Real-time features initialization
- New dashboard routes for analytics and SDV
- Configuration for enhanced features

## Features

### 🔄 Real-time Data Generation
- **Interactive SDV Interface**: Start generation with custom parameters
- **Live Progress Tracking**: Real-time updates via WebSocket/SSE
- **Quality Assessment**: Comprehensive metrics and recommendations
- **Export Options**: CSV, JSON, Excel formats
- **Generation History**: Track all past generations with statistics

### 📊 Advanced Analytics
- **Dashboard Metrics**: Real-time KPIs and system overview
- **Usage Analytics**: API calls, user activity, feature usage
- **Performance Monitoring**: Response times, error rates, system health
- **Security Dashboard**: Threat detection, audit logs, vulnerability scans
- **Multi-tenant Insights**: Organization-level analytics (admin only)

### 🚀 Enhanced User Experience
- **Smart Notifications**: Real-time alerts and system updates
- **User Preferences**: Theme, settings, dashboard customization
- **Activity Feeds**: Track user actions and system events
- **Advanced Search**: Filter users with multiple criteria
- **Bulk Operations**: Export, delete, update multiple records
- **Data Export**: Multiple formats with scheduling options

### 🔒 Enterprise Security
- **Authentication**: Session-based auth with CSRF protection
- **Authorization**: Role-based access control (admin, org, user)
- **Rate Limiting**: API endpoint protection
- **Input Validation**: Comprehensive data sanitization
- **Audit Logging**: Complete activity tracking
- **Security Monitoring**: Real-time threat detection

## Installation & Setup

### 1. Install Dependencies
```bash
cd /Users/cgordon/workstation/multi-tenant-accounts/ui
pip install -r requirements.txt
```

### 2. Redis Setup (Optional but Recommended)
```bash
# Install Redis (macOS)
brew install redis

# Start Redis
brew services start redis

# Or run manually
redis-server
```

### 3. Environment Configuration
Create/update `.env` file:
```bash
# Core Configuration
UI_SECRET_KEY=your-secret-key-here
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=your-bcrypt-hash-here
BACKEND_API_URL=http://localhost:8000

# Enhanced Features
ENABLE_REALTIME=true
ENABLE_ANALYTICS=true
ENABLE_SDV=true

# Redis Configuration
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# Session Configuration
SESSION_TIMEOUT_MINUTES=60
```

### 4. Generate Admin Password Hash
```bash
python -c "import bcrypt; print(bcrypt.hashpw(b'your-password', bcrypt.gensalt()).decode())"
```

## Running the Application

### Development Mode
```bash
python app.py
```

### Production Mode
```bash
# With Gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 --timeout 120 app:app

# With eventlet for WebSocket support
gunicorn -w 1 -k eventlet -b 0.0.0.0:5000 --timeout 120 app:app
```

### With Docker
```bash
# Build image
docker build -t saas-ui-enhanced .

# Run container
docker run -p 5000:5000 \
  -e UI_SECRET_KEY=your-secret-key \
  -e ADMIN_USERNAME=admin \
  -e ADMIN_PASSWORD_HASH=your-hash \
  saas-ui-enhanced
```

## API Testing

### Automated Testing
```bash
# Test all endpoints
python api_test.py --url http://localhost:5000

# Save results to file
python api_test.py --url http://localhost:5000 --output test_results.json
```

### Manual Testing with curl

**Test Health Endpoint:**
```bash
curl http://localhost:5000/health
```

**Test Analytics (requires auth):**
```bash
# Login first to get session cookies
curl -c cookies.txt -X POST http://localhost:5000/org/login \
  -d "api_key=your-api-key&api_secret=your-secret"

# Then test analytics
curl -b cookies.txt http://localhost:5000/api/analytics/dashboard
```

**Test SDV Generation:**
```bash
curl -b cookies.txt -X POST http://localhost:5000/api/sdv/generate \
  -H "Content-Type: application/json" \
  -d '{"dataset_type": "customer", "num_records": 1000}'
```

## Architecture

### Data Flow
```
Frontend UI → Flask Routes → API Blueprint → Redis Cache → Background Jobs
     ↓              ↓              ↓              ↓              ↓
WebSocket/SSE ← Real-time Manager ← Job Simulator ← Progress Updates
```

### Security Layers
```
Request → Rate Limiting → CSRF Protection → Authentication → Authorization → API Logic
```

### Caching Strategy
```
Redis Primary → Memory Fallback → API Response Caching → Session Storage
```

## Configuration Options

### Feature Toggles
- `ENABLE_REALTIME`: WebSocket/SSE features
- `ENABLE_ANALYTICS`: Analytics dashboards
- `ENABLE_SDV`: Synthetic data generation

### Performance Tuning
- Redis connection pooling
- Background job management
- Rate limiting configuration
- Session timeout settings

### Security Options
- CSRF protection
- Session security
- Rate limiting
- Input validation

## API Documentation

### Authentication
All API endpoints require authentication via session cookies or API keys.

### Response Format
```json
{
  "success": true,
  "data": {...},
  "timestamp": "2023-12-07T10:30:00Z",
  "meta": {
    "page": 1,
    "total": 100
  }
}
```

### Error Handling
```json
{
  "error": "Error description",
  "code": "ERROR_CODE",
  "timestamp": "2023-12-07T10:30:00Z"
}
```

## Monitoring & Observability

### Health Checks
- `/health` - Application health
- `/api/status` - API status with backend connectivity

### Metrics
- Response times
- Error rates
- Active connections
- Cache hit rates
- Job queue status

### Logging
- Structured JSON logging
- Request/response logging
- Error tracking
- Performance monitoring

## Troubleshooting

### Common Issues

**Redis Connection Failed:**
```bash
# Check Redis is running
redis-cli ping

# Check connection settings
echo $REDIS_HOST $REDIS_PORT
```

**WebSocket Not Working:**
```bash
# Install eventlet for async support
pip install eventlet

# Run with eventlet worker
gunicorn -k eventlet app:app
```

**Authentication Issues:**
```bash
# Verify password hash
python -c "import bcrypt; print(bcrypt.checkpw(b'password', b'hash'))"

# Check session configuration
grep SESSION .env
```

### Performance Issues
- Enable Redis caching
- Use production WSGI server (Gunicorn)
- Configure proper connection pooling
- Monitor background job queue

## Development

### Adding New Endpoints
1. Add route to `api_routes.py`
2. Implement authentication/authorization
3. Add rate limiting if needed
4. Update tests in `api_test.py`
5. Document in README

### Testing
```bash
# Run unit tests
pytest

# Run API tests
python api_test.py

# Check code quality
flake8 *.py
black --check *.py
```

## Production Deployment

### Requirements
- Python 3.8+
- Redis 6.0+
- PostgreSQL 12+ (for backend)
- Load balancer (nginx/Apache)

### Security Checklist
- [ ] Strong secret keys
- [ ] HTTPS enabled
- [ ] Rate limiting configured
- [ ] CSRF protection enabled
- [ ] Session security hardened
- [ ] Input validation implemented
- [ ] Audit logging active

### Performance Optimization
- [ ] Redis caching enabled
- [ ] Connection pooling configured
- [ ] Background jobs optimized
- [ ] Static files served via CDN
- [ ] Database queries optimized

## License

This enhanced backend API implementation is part of the Multi-Tenant SaaS Platform and follows the same licensing terms.