# Docker Deployment Guide - Multi-tenant SaaS Platform

## Overview

This guide provides comprehensive instructions for deploying the enhanced multi-tenant SaaS platform using Docker. The platform includes FastAPI backend, FastUI frontend, advanced SDV data generator with GPU support, real-time analytics, enhanced PostgreSQL with RLS, Redis for caching, and comprehensive monitoring.

## 🏗️ Architecture Overview

### Core Services
- **FastAPI Backend**: Enhanced with FastUI integration and security modules
- **FastUI Frontend**: Modern Python-based reactive frontend
- **PostgreSQL**: Enhanced with Row-Level Security (RLS) and replication
- **Redis**: Caching and real-time features
- **Nginx**: Load balancer and reverse proxy

### Analytics & Data Generation
- **SDV (Synthetic Data Vault)**: Advanced data generation with GPU support
- **Real-time Analytics**: WebSocket-enabled dashboard
- **Data Quality Validation**: Comprehensive validation framework

### Monitoring & Observability
- **Prometheus**: Metrics collection and alerting
- **Grafana**: Monitoring dashboards and visualization
- **ELK Stack**: Log aggregation and analysis (Elasticsearch, Logstash, Kibana)
- **Jaeger**: Distributed tracing
- **MinIO**: S3-compatible object storage

### Development Tools
- **PgAdmin**: Database management interface
- **Redis Commander**: Redis management interface
- **Hot Reload**: Development environment with auto-reload

## 📁 File Structure

```
backend/
├── docker-compose.yml              # Development environment
├── docker-compose.prod.yml         # Production environment
├── Dockerfile                      # Standard backend container
├── Dockerfile.gpu                  # GPU-enabled container
├── .env.example                    # Development environment template
├── .env.production.example         # Production environment template
├── deploy.sh                       # Production deployment script
├── dev-setup.sh                    # Development setup script
└── docker/
    ├── config/
    │   ├── nginx/
    │   │   ├── dev.conf             # Development Nginx config
    │   │   └── prod.conf            # Production Nginx config
    │   ├── prometheus/
    │   │   ├── prometheus.yml       # Development Prometheus config
    │   │   ├── prometheus-prod.yml  # Production Prometheus config
    │   │   └── rules/
    │   │       └── alerts.yml       # Prometheus alerting rules
    │   ├── grafana/
    │   │   ├── datasources/         # Grafana data source configs
    │   │   └── dashboards/          # Grafana dashboard configs
    │   ├── postgres/                # PostgreSQL configuration
    │   ├── redis/                   # Redis configuration
    │   └── logstash/                # Logstash configuration
    └── scripts/
        ├── health-check.sh          # Comprehensive health checks
        └── backup.sh                # Database and file backups
```

## 🚀 Quick Start

### Development Environment

1. **Clone and Setup Environment**:
   ```bash
   # Copy environment template
   cp .env.example .env
   
   # Edit environment variables (use development defaults)
   nano .env
   ```

2. **Run Development Setup**:
   ```bash
   # Automated setup (recommended)
   ./dev-setup.sh
   
   # Or with GPU support
   ./dev-setup.sh --gpu
   
   # Or manual setup
   docker-compose up -d --build
   ```

3. **Access Services**:
   - **Application**: http://localhost:8000
   - **API Documentation**: http://localhost:8000/docs
   - **Grafana**: http://localhost:3000 (admin/admin)
   - **Prometheus**: http://localhost:9090
   - **PgAdmin**: http://localhost:5050

### Production Environment

1. **Prepare Production Configuration**:
   ```bash
   # Copy production template
   cp .env.production.example .env
   
   # IMPORTANT: Update all CHANGE_ME values with secure passwords
   nano .env
   ```

2. **Deploy to Production**:
   ```bash
   # Automated production deployment
   ./deploy.sh
   
   # With custom options
   ./deploy.sh --skip-build --force
   ```

## 🔧 Configuration

### Environment Variables

#### Development (.env)
The `.env.example` file contains development-friendly defaults:
- Development passwords and secrets
- CORS enabled for localhost
- Debug mode enabled
- Relaxed security settings

#### Production (.env.production.example)
Production configuration requires secure values:
- **ALL `CHANGE_ME` VALUES MUST BE REPLACED**
- Strong passwords and secrets
- Strict CORS configuration
- Production-optimized settings
- SSL/TLS enabled

### Key Configuration Sections

#### Database Configuration
```env
# PostgreSQL settings
POSTGRES_DB=saas_platform
POSTGRES_USER=postgres
POSTGRES_PASSWORD=SECURE_PASSWORD_HERE
DATABASE_URL=postgresql://user:password@host/database
ASYNC_DATABASE_URL=postgresql+asyncpg://user:password@host/database

# Connection pooling
DB_POOL_SIZE=20
DB_MAX_OVERFLOW=10
```

#### Security Configuration
```env
# JWT settings
JWT_SECRET_KEY=VERY_LONG_RANDOM_SECRET_KEY_HERE
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Password policy
PASSWORD_MIN_LENGTH=12
PASSWORD_REQUIRE_UPPERCASE=true
MAX_LOGIN_ATTEMPTS=3
```

#### Feature Flags
```env
# Enable/disable features
ENABLE_ADVANCED_ANALYTICS=true
ENABLE_WEBHOOKS=true
ENABLE_GPU=false  # Set to true if GPU available
FASTUI_ENABLED=true
```

## 🖥️ GPU Support

### Prerequisites
- NVIDIA GPU with compute capability 7.0+
- NVIDIA Docker runtime installed
- CUDA-compatible drivers

### Enable GPU Support
1. **Set Environment Variables**:
   ```env
   ENABLE_GPU=true
   CUDA_VISIBLE_DEVICES=0
   ```

2. **Start GPU-enabled Services**:
   ```bash
   # Development
   docker-compose --profile gpu up -d
   
   # Or use setup script
   ./dev-setup.sh --gpu
   ```

3. **Verify GPU Access**:
   ```bash
   docker-compose exec backend-gpu nvidia-smi
   ```

## 📊 Monitoring & Observability

### Prometheus Metrics
- **Application Metrics**: Custom business logic metrics
- **Infrastructure Metrics**: CPU, memory, disk, network
- **Database Metrics**: Connection pools, query performance
- **Redis Metrics**: Memory usage, hit rates
- **GPU Metrics**: Utilization, temperature, memory (if enabled)

### Grafana Dashboards
Pre-configured dashboards for:
- Application performance and health
- Infrastructure resource usage
- Database performance monitoring
- Business metrics and analytics
- Security monitoring

### Log Aggregation
- **Elasticsearch**: Centralized log storage
- **Logstash**: Log processing and enrichment
- **Kibana**: Log visualization and search

### Alerting
Comprehensive alerting rules for:
- Service downtime
- High resource usage
- Database issues
- Security events
- Performance degradation

## 🔒 Security Features

### Production Security Hardening
- **Container Security**: Non-root users, minimal base images
- **Network Security**: Internal networks, service isolation
- **SSL/TLS**: HTTPS termination at load balancer
- **Secrets Management**: Docker secrets for sensitive data
- **Rate Limiting**: API and authentication rate limits
- **CORS Configuration**: Strict origin controls

### Security Monitoring
- **Failed Login Attempts**: Automated detection and alerting
- **Suspicious API Activity**: 403/401 response monitoring
- **Rate Limit Violations**: Threshold-based alerts
- **Security Headers**: Comprehensive HTTP security headers

## 💾 Backup & Recovery

### Automated Backups
```bash
# Full backup (database + files)
./docker/scripts/backup.sh

# Database only
./docker/scripts/backup.sh --type db-only

# Files only
./docker/scripts/backup.sh --type files-only
```

### Backup Features
- **PostgreSQL**: Full database dumps with compression
- **Redis**: RDB snapshots
- **Application Files**: Configuration and uploads
- **S3 Integration**: Automatic upload to object storage
- **Retention Policy**: Configurable cleanup of old backups
- **Integrity Verification**: Automatic backup validation

## 🏥 Health Monitoring

### Comprehensive Health Checks
```bash
# Run all health checks
./docker/scripts/health-check.sh

# Verbose output
./docker/scripts/health-check.sh --verbose

# Custom timeout
./docker/scripts/health-check.sh --timeout 60
```

### Health Check Coverage
- **Container Status**: All service containers
- **Network Connectivity**: TCP/HTTP endpoint checks
- **Database Connectivity**: PostgreSQL connection tests
- **Cache Connectivity**: Redis ping tests
- **API Endpoints**: Application health checks
- **Performance Tests**: Response time validation
- **Resource Usage**: Container resource monitoring

## 🔧 Maintenance & Operations

### Common Operations

#### View Service Logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f backend

# Last 100 lines
docker-compose logs --tail=100 backend
```

#### Restart Services
```bash
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart backend

# Restart with rebuild
docker-compose up -d --build backend
```

#### Database Operations
```bash
# Run migrations
docker-compose exec backend alembic upgrade head

# Create admin user
docker-compose exec backend python create_first_admin.py

# Database shell
docker-compose exec postgres psql -U postgres -d saas_platform
```

#### Scale Services
```bash
# Scale backend to 3 instances
docker-compose up -d --scale backend=3

# Production scaling (Docker Swarm)
docker service scale saas-platform_backend=5
```

### Performance Tuning

#### Database Optimization
- Connection pooling configuration
- Query performance monitoring
- Index optimization
- Read replica utilization

#### Application Optimization
- Gunicorn worker tuning
- Redis caching strategies
- Static file optimization
- WebSocket connection management

#### Infrastructure Optimization
- Container resource limits
- Network optimization
- Storage performance
- Load balancer configuration

## 🚨 Troubleshooting

### Common Issues

#### Service Won't Start
1. Check container logs: `docker-compose logs [service]`
2. Verify environment variables
3. Check port conflicts
4. Validate configuration files

#### Database Connection Issues
1. Verify PostgreSQL is running: `docker-compose ps postgres`
2. Check connection parameters in `.env`
3. Test database connectivity: `docker-compose exec backend pg_isready`
4. Review database logs: `docker-compose logs postgres`

#### High Resource Usage
1. Monitor container stats: `docker stats`
2. Check application metrics in Grafana
3. Review Prometheus alerts
4. Optimize queries and caching

#### SSL/TLS Issues (Production)
1. Verify certificate files exist and are readable
2. Check Nginx configuration
3. Validate certificate chain
4. Review SSL logs

### Debug Mode

#### Enable Debug Logging
```env
DEBUG=true
LOG_LEVEL=DEBUG
```

#### Access Container Shell
```bash
# Backend container
docker-compose exec backend bash

# Database container
docker-compose exec postgres bash

# Run commands in container
docker-compose exec backend python -c "from app.main import app; print(app)"
```

## 📈 Scaling & Production Deployment

### Docker Swarm Deployment
```bash
# Initialize swarm (manager node)
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.prod.yml saas-platform

# Scale services
docker service scale saas-platform_backend=5
docker service scale saas-platform_postgres-replica=2
```

### Kubernetes Deployment
For Kubernetes deployment, convert Docker Compose files using:
```bash
# Install kompose
curl -L https://github.com/kubernetes/kompose/releases/download/v1.28.0/kompose-linux-amd64 -o kompose

# Convert to Kubernetes manifests
kompose convert -f docker-compose.prod.yml
```

### Load Balancing & High Availability
- **Multiple Backend Instances**: Horizontal scaling
- **Database Replication**: Master-slave setup
- **Redis Clustering**: High availability caching
- **Geographic Distribution**: Multi-region deployment
- **CDN Integration**: Static asset optimization

## 🎯 Best Practices

### Development
- Use `.env` file for local configuration
- Run health checks regularly
- Monitor resource usage during development
- Use hot reload for rapid iteration
- Test with production-like data

### Production
- **Never use default passwords**
- **Always use HTTPS in production**
- **Implement proper backup strategies**
- **Monitor all critical metrics**
- **Use secrets management**
- **Regularly update dependencies**
- **Test disaster recovery procedures**

### Security

- Regular security audits
- Dependency vulnerability scanning
- Network segmentation
- Access control and authentication
- Audit logging and monitoring
- Incident response procedures

## 📞 Support & Documentation

### Additional Resources
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [FastUI Documentation](https://docs.pydantic.dev/fastui/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Prometheus Monitoring](https://prometheus.io/docs/)
- [Grafana Dashboards](https://grafana.com/docs/)

### Getting Help
1. Check service logs for error messages
2. Run health checks to identify issues
3. Review monitoring dashboards
4. Consult troubleshooting section
5. Check configuration files for errors

---

**Note**: This deployment guide provides a comprehensive foundation for both development and production environments. Always test thoroughly in a staging environment before deploying to production, and ensure all security configurations are properly implemented.