# Multi-Tenant SaaS Platform - Docker Setup

This document provides comprehensive instructions for running the Multi-Tenant SaaS Platform using Docker and Docker Compose.

## 🏗️ Architecture Overview

The application consists of the following services:

- **PostgreSQL 15**: Primary database with initialization scripts
- **FastAPI Backend**: API server with async support and hot reload
- **Flask UI**: Web interface with development server
- **Redis**: Caching and session storage (optional)

## 📋 Prerequisites

- Docker 20.10+ 
- Docker Compose 2.0+
- Git

## 🚀 Quick Start

1. **Clone and navigate to the project:**
   ```bash
   git clone <repository-url>
   cd multi-tenant-accounts
   ```

2. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Start all services:**
   ```bash
   ./docker-dev.sh up
   ```

4. **Access the application:**
   - Frontend UI: http://localhost:5000
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

## 🛠️ Development Workflow

### Using the Development Script

The `docker-dev.sh` script provides convenient commands for development:

```bash
# Build all services
./docker-dev.sh build

# Start all services
./docker-dev.sh up

# View logs
./docker-dev.sh logs
./docker-dev.sh logs backend  # Specific service

# Restart a service
./docker-dev.sh restart backend

# Check service status
./docker-dev.sh status

# Run database migrations
./docker-dev.sh migrate

# Create new migration
./docker-dev.sh create-migration "add user table"

# Access shells
./docker-dev.sh db-shell      # PostgreSQL shell
./docker-dev.sh backend-shell # Backend container
./docker-dev.sh ui-shell      # UI container

# Clean up everything
./docker-dev.sh clean

# Stop all services
./docker-dev.sh down
```

### Manual Docker Compose Commands

```bash
# Build services
docker-compose build

# Start services
docker-compose up -d

# View logs
docker-compose logs -f
docker-compose logs -f backend

# Stop services
docker-compose down

# Remove volumes (careful!)
docker-compose down -v
```

## 📁 Project Structure

```
multi-tenant-accounts/
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── main.py            # FastAPI app
│   │   ├── core.py            # Configuration
│   │   ├── models.py          # Database models
│   │   └── schemas.py         # Pydantic schemas
│   ├── alembic/               # Database migrations
│   ├── Dockerfile             # Backend container
│   └── requirements.txt       # Python dependencies
├── ui/                        # Flask UI
│   ├── app.py                 # Flask app
│   ├── templates/             # HTML templates
│   ├── Dockerfile             # UI container
│   └── requirements.txt       # Python dependencies
├── db/
│   └── init/                  # Database initialization
│       └── 01-init.sql        # Initial SQL setup
├── docker-compose.yml         # Development configuration
├── docker-compose.prod.yml    # Production overrides
├── docker-dev.sh             # Development script
├── .env                      # Environment variables
├── .env.example              # Environment template
└── .dockerignore             # Docker ignore file
```

## 🔧 Configuration

### Environment Variables

Key environment variables in `.env`:

```bash
# Database
POSTGRES_DB=saas_db
POSTGRES_USER=saasuser
POSTGRES_PASSWORD=saaspass123

# Security (CHANGE IN PRODUCTION!)
SECRET_KEY=your-backend-secret-key
UI_SECRET_KEY=your-ui-secret-key

# Application
ENVIRONMENT=development
DEBUG=true

# URLs
BACKEND_API_URL=http://backend:8000
API_BASE_URL=http://localhost:8000
```

### Service Configuration

#### Backend (FastAPI)
- **Port**: 8000
- **Hot Reload**: Enabled in development
- **Health Check**: `/health` endpoint
- **API Docs**: `/docs` and `/redoc`

#### UI (Flask)
- **Port**: 5000
- **Debug Mode**: Enabled in development
- **Templates**: Bootstrap 5 with responsive design
- **Health Check**: `/health` endpoint

#### Database (PostgreSQL)
- **Port**: 5432
- **Version**: PostgreSQL 15
- **Extensions**: uuid-ossp, pg_trgm, btree_gin
- **Initialization**: Automatic on first run

#### Redis
- **Port**: 6379
- **Persistence**: AOF enabled
- **Memory Policy**: allkeys-lru with 256MB limit

## 🏥 Health Checks

All services include health checks:

- **Database**: `pg_isready` command
- **Backend**: HTTP GET to `/health`
- **UI**: HTTP GET to `/health`
- **Redis**: `redis-cli ping`

Health check status:
```bash
docker-compose ps
```

## 📊 Monitoring and Logs

### View Logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend
docker-compose logs -f ui
docker-compose logs -f db
```

### Service Status
```bash
./docker-dev.sh status
```

## 🗄️ Database Management

### Migrations
```bash
# Run migrations
./docker-dev.sh migrate

# Create new migration
./docker-dev.sh create-migration "description"

# Access database shell
./docker-dev.sh db-shell
```

### Backup and Restore
```bash
# Backup
docker-compose exec db pg_dump -U saasuser saas_db > backup.sql

# Restore
docker-compose exec -T db psql -U saasuser saas_db < backup.sql
```

## 🚀 Production Deployment

### Production Configuration

1. **Use production compose file:**
   ```bash
   docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
   ```

2. **Set production environment variables:**
   ```bash
   ENVIRONMENT=production
   DEBUG=false
   SECRET_KEY=strong-production-secret
   ```

3. **Security considerations:**
   - Change all default passwords
   - Use strong secret keys
   - Configure SSL/TLS
   - Set up proper firewall rules
   - Enable security headers

### Production Features

- **Multi-worker setup**: Gunicorn with 4 workers
- **No volume mounts**: Code baked into images
- **Optimized PostgreSQL**: Production-tuned configuration
- **Redis persistence**: AOF and RDB enabled
- **Nginx reverse proxy**: SSL termination and load balancing
- **Health checks**: Enhanced monitoring

## 🔍 Troubleshooting

### Common Issues

1. **Port conflicts:**
   ```bash
   # Check what's using the port
   lsof -i :8000
   lsof -i :5000
   lsof -i :5432
   ```

2. **Database connection issues:**
   ```bash
   # Check database logs
   docker-compose logs db
   
   # Test connection
   docker-compose exec backend python -c "import asyncpg; print('Database accessible')"
   ```

3. **Permission issues:**
   ```bash
   # Fix ownership
   sudo chown -R $USER:$USER .
   ```

4. **Clean slate restart:**
   ```bash
   ./docker-dev.sh clean
   ./docker-dev.sh build
   ./docker-dev.sh up
   ```

### Debug Mode

Enable debug logging:
```bash
# In .env
DEBUG=true
LOG_LEVEL=DEBUG
```

### Health Check Endpoints

- Backend: http://localhost:8000/health
- UI: http://localhost:5000/health
- API Status: http://localhost:5000/api/status

## 📚 Additional Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Flask Documentation](https://flask.palletsprojects.com/)
- [Docker Compose Reference](https://docs.docker.com/compose/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)

## 🤝 Contributing

1. Make changes to the code
2. Test with `./docker-dev.sh up`
3. Check logs with `./docker-dev.sh logs`
4. Create migrations if needed
5. Submit pull request

## 📄 License

This project is licensed under the MIT License.