# Deployment Checklist

## Pre-Deployment Requirements

### Critical Security Configuration

#### SSL/TLS Setup
- [ ] **SSL Certificate**: Obtain SSL certificate (Let's Encrypt recommended for development)
- [ ] **nginx Configuration**: Configure nginx as reverse proxy with SSL termination
- [ ] **HTTP to HTTPS Redirect**: Ensure all HTTP requests redirect to HTTPS
- [ ] **SSL Headers**: Configure security headers (HSTS, CSP, etc.)

#### Secret Management
- [ ] **Generate Production Secrets**: Replace all default/development secrets
  ```bash
  # Generate secure secrets
  SECRET_KEY=$(openssl rand -hex 32)
  JWT_SECRET_KEY=$(openssl rand -hex 32)
  UI_SECRET_KEY=$(openssl rand -hex 32)
  ```
- [ ] **Database Credentials**: Create dedicated production database user
- [ ] **API Keys**: Generate production API keys for external services
- [ ] **Environment File**: Create `.env.prod` with all production secrets

#### CORS Configuration
- [ ] **Production Domains**: Update CORS allowed origins to production domains only
- [ ] **Remove Wildcards**: Remove any `*` wildcards from CORS configuration
- [ ] **Test CORS**: Verify CORS policy blocks unauthorized origins

### Infrastructure Setup

#### Database Configuration
- [ ] **Production Database**: Set up production PostgreSQL instance
- [ ] **SSL Connection**: Enable SSL for database connections
- [ ] **Connection Limits**: Configure appropriate connection pool limits
- [ ] **Backup Schedule**: Set up automated daily backups
- [ ] **Monitoring**: Enable database performance monitoring

#### Monitoring & Alerting
- [ ] **Health Monitoring**: Set up service health monitoring
- [ ] **Performance Metrics**: Configure application performance monitoring
- [ ] **Error Tracking**: Set up error tracking service (Sentry recommended)
- [ ] **Log Aggregation**: Configure centralized logging
- [ ] **Alert Rules**: Create alerts for critical issues

#### Container Configuration
- [ ] **Resource Limits**: Set CPU and memory limits for all containers
- [ ] **Security Context**: Run containers as non-root user
- [ ] **Restart Policies**: Configure appropriate restart policies
- [ ] **Health Checks**: Verify all health checks are working

## Deployment Steps

### 1. Environment Preparation

```bash
# Create production environment file
cp .env.example .env.prod

# Update with production values
SECRET_KEY=<your-production-secret>
POSTGRES_PASSWORD=<secure-database-password>
POSTGRES_USER=saas_prod_user
POSTGRES_DB=saas_production
JWT_SECRET_KEY=<your-jwt-secret>

# Set environment
export ENVIRONMENT=production
```

### 2. Database Setup

```bash
# Run production migration
docker-compose -f docker-compose.yml -f docker-compose.prod.yml exec backend alembic upgrade head

# Verify database structure
docker-compose -f docker-compose.yml -f docker-compose.prod.yml exec db psql -U saas_prod_user -d saas_production -c "\\dt"
```

### 3. Service Deployment

```bash
# Build and start production services
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# Verify all services are healthy
docker-compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

### 4. SSL Configuration

```bash
# Create nginx directory structure
mkdir -p nginx/ssl nginx/conf.d

# Generate or copy SSL certificates
# For Let's Encrypt:
certbot certonly --standalone -d yourdomain.com

# Copy certificates to nginx directory
cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem nginx/ssl/
cp /etc/letsencrypt/live/yourdomain.com/privkey.pem nginx/ssl/
```

### 5. Load Balancer Setup

Create `nginx/nginx.conf`:

```nginx
events {
    worker_connections 1024;
}

http {
    upstream backend {
        server backend:8000;
    }
    
    upstream ui {
        server ui:5000;
    }
    
    server {
        listen 80;
        server_name yourdomain.com;
        return 301 https://$server_name$request_uri;
    }
    
    server {
        listen 443 ssl http2;
        server_name yourdomain.com;
        
        ssl_certificate /etc/nginx/ssl/fullchain.pem;
        ssl_certificate_key /etc/nginx/ssl/privkey.pem;
        
        # Security headers
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload";
        add_header X-Frame-Options DENY;
        add_header X-Content-Type-Options nosniff;
        add_header X-XSS-Protection "1; mode=block";
        
        location /api/ {
            proxy_pass http://backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
        }
        
        location / {
            proxy_pass http://ui;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
        }
    }
}
```

## Post-Deployment Verification

### Health Checks
- [ ] **Backend API**: `curl https://yourdomain.com/api/health`
- [ ] **UI Application**: `curl https://yourdomain.com/health`
- [ ] **Database**: Verify database connectivity through API
- [ ] **SSL Certificate**: Check SSL certificate validity

### Security Verification
- [ ] **HTTPS Redirect**: Verify HTTP requests redirect to HTTPS
- [ ] **Security Headers**: Check security headers are present
- [ ] **CORS Policy**: Test CORS policy blocks unauthorized origins
- [ ] **Rate Limiting**: Verify rate limiting is working (if implemented)

### Functional Testing
- [ ] **Organization Creation**: Test organization creation via API
- [ ] **User Management**: Test user creation and listing
- [ ] **Authentication**: Test API key authentication
- [ ] **UI Functionality**: Test web interface functionality
- [ ] **Multi-tenant Isolation**: Verify tenant data isolation

### Performance Testing
- [ ] **Response Times**: Check API response times under load
- [ ] **Database Performance**: Monitor database query performance
- [ ] **Memory Usage**: Monitor container memory usage
- [ ] **Connection Limits**: Test connection pool limits

## Monitoring Setup

### Basic Monitoring
```bash
# Check service status
docker-compose -f docker-compose.yml -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.yml -f docker-compose.prod.yml logs -f

# Monitor resource usage
docker stats
```

### Advanced Monitoring (Recommended)
- [ ] **Prometheus**: Set up metrics collection
- [ ] **Grafana**: Create monitoring dashboards
- [ ] **Alert Manager**: Configure alert rules
- [ ] **Log Aggregation**: Set up ELK stack or similar

## Backup Procedures

### Database Backup
```bash
# Create backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
docker-compose exec db pg_dump -U saas_prod_user saas_production > backup_${DATE}.sql
```

### Configuration Backup
- [ ] **Environment Files**: Backup `.env.prod` securely
- [ ] **nginx Configuration**: Backup nginx config files
- [ ] **SSL Certificates**: Backup SSL certificates
- [ ] **Docker Compose**: Backup compose files

## Rollback Procedures

### Emergency Rollback
```bash
# Stop current deployment
docker-compose -f docker-compose.yml -f docker-compose.prod.yml down

# Restore previous version
git checkout <previous-working-commit>

# Deploy previous version
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

### Database Rollback
```bash
# Restore from backup
docker-compose exec db psql -U saas_prod_user -d saas_production < backup_<timestamp>.sql

# Or rollback migrations
docker-compose exec backend alembic downgrade -1
```

## Maintenance Tasks

### Daily
- [ ] Check service health status
- [ ] Review error logs
- [ ] Monitor resource usage

### Weekly
- [ ] Review backup status
- [ ] Check for security updates
- [ ] Monitor performance metrics

### Monthly
- [ ] Update dependencies
- [ ] Review SSL certificate expiration
- [ ] Analyze usage patterns

## Troubleshooting Guide

### Common Issues

#### Service Won't Start
```bash
# Check logs
docker-compose logs service-name

# Check resource usage
docker stats

# Verify configuration
docker-compose config
```

#### Database Connection Issues
```bash
# Test database connectivity
docker-compose exec backend python -c "from app.core import engine; engine.connect()"

# Check database logs
docker-compose logs db
```

#### SSL Certificate Issues
```bash
# Check certificate validity
openssl x509 -in nginx/ssl/fullchain.pem -text -noout

# Test SSL configuration
curl -I https://yourdomain.com
```

### Emergency Contacts
- **DevOps Team**: [contact-info]
- **Security Team**: [contact-info]
- **Database Administrator**: [contact-info]

## Sign-off

- [ ] **Deployment Completed By**: _____________ Date: _______
- [ ] **Health Checks Passed**: _____________ Date: _______
- [ ] **Security Review**: _____________ Date: _______
- [ ] **Approved for Production**: _____________ Date: _______

## Next Steps

After successful deployment:
1. **Monitor** the application for the first 24 hours
2. **Document** any issues and resolutions
3. **Schedule** the next security review
4. **Plan** upcoming feature releases
5. **Set up** automated monitoring alerts