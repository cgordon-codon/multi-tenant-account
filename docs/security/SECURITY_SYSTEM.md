# Advanced Security and Rate Limiting System

This document describes the comprehensive security and rate limiting system implemented for the FastAPI backend.

## Overview

The security system provides:

- **Redis-based distributed rate limiting**
- **Organization-specific rate limits with tiered pricing**
- **IP-based global rate limiting**
- **Concurrent request limiting**
- **Request size validation**
- **Abuse detection and automatic IP blocking**
- **Security event monitoring and alerting**
- **Real-time security dashboard**
- **Environment-based configuration**
- **Comprehensive logging and metrics**

## Architecture

### Core Components

1. **AdvancedRateLimiter** (`app/security/rate_limiter.py`)
   - Redis-based rate limiting with Lua scripts for atomic operations
   - Sliding window rate limiting algorithm
   - Concurrent request tracking
   - IP blocking and abuse detection
   - Security event logging

2. **AdvancedSecurityMiddleware** (`app/security/middleware.py`)
   - FastAPI middleware that intercepts all requests
   - Applies rate limiting, size validation, and security checks
   - Integrates with all security components
   - Graceful degradation when Redis is unavailable

3. **SecurityMonitor** (`app/security/monitoring.py`)
   - Real-time security event tracking
   - Alert generation and management
   - Security metrics collection
   - Dashboard data aggregation

4. **SecurityConfigManager** (`app/security/config.py`)
   - Environment-based configuration management
   - Runtime configuration updates
   - Validation and security best practices enforcement

5. **SecurityIntegration** (`app/security/integration.py`)
   - Easy integration with FastAPI applications
   - Lifecycle management (startup/shutdown)
   - API endpoints for security management

## Features

### 1. Rate Limiting

#### Global Rate Limits (IP-based)
- **Default**: 1000 requests/hour per IP
- **Authentication endpoints**: 5 requests/5 minutes per IP
- **Strict mode**: 100 requests/hour for suspicious IPs

#### Organization-Specific Limits
- **Free Tier**: 100 requests/hour
- **Basic Tier**: 1000 requests/hour  
- **Premium Tier**: 5000 requests/hour
- **Enterprise Tier**: 50000 requests/hour

#### Endpoint-Specific Limits
- **Admin login**: 5 requests/5 minutes
- **Organization creation**: 10 requests/hour
- Custom limits can be configured per endpoint

### 2. Advanced Security Features

#### Request Size Limits
- **Global limit**: 10MB per request
- **JSON payload limit**: 1MB for JSON requests
- **Configurable per content type**

#### Concurrent Request Limits
- **Per IP**: 10 concurrent requests
- **Per Organization**: 50 concurrent requests
- **Prevents resource exhaustion attacks**

#### Abuse Detection
- **Suspicious activity threshold**: 50 requests/minute
- **Auto-block threshold**: 100 requests/minute
- **Automatic IP blocking**: 1 hour duration
- **Pattern-based detection**

#### Request Validation
- **Size validation**: Prevent large payload attacks
- **Signature validation**: Optional HMAC request signing
- **Timestamp validation**: Prevent replay attacks
- **Content-type validation**

### 3. Monitoring and Alerting

#### Security Events
- Rate limit violations
- Suspicious activity detection
- Large payload attempts
- Concurrent limit violations
- IP blocking events
- Authentication failures

#### Alert Levels
- **LOW**: Information events
- **MEDIUM**: Warning conditions
- **HIGH**: Security violations
- **CRITICAL**: Immediate threats

#### Alert Handlers
- **Log Handler**: Structured logging
- **Email Handler**: Email notifications (configurable)
- **Webhook Handler**: HTTP webhook calls
- **Custom handlers**: Extensible system

### 4. Security Dashboard

The system provides comprehensive security metrics:

```json
{
  "events_summary": {
    "time_period_hours": 24,
    "total_events": 1250,
    "events_by_type": {
      "rate_limit_exceeded": 850,
      "suspicious_activity": 25,
      "large_payload": 5
    },
    "top_source_ips": {
      "192.168.1.100": 45,
      "10.0.0.50": 23
    }
  },
  "active_alerts": [...],
  "rate_limit_stats": {
    "total_checks": 50000,
    "blocked_requests": 1250,
    "block_rate": 2.5
  },
  "performance_stats": {
    "avg_response_time_ms": 25.5,
    "violation_rate": 1.2
  },
  "blocked_ips": [...],
  "threat_summary": {
    "threat_level": "MEDIUM",
    "high_risk_ip_count": 5
  }
}
```

## Configuration

### Environment Variables

```bash
# Redis Configuration
REDIS_URL=redis://localhost:6379/0
REDIS_PASSWORD=your_redis_password
REDIS_SSL=false

# Rate Limiting
GLOBAL_RATE_LIMIT_REQUESTS=1000
GLOBAL_RATE_LIMIT_WINDOW=3600
AUTH_RATE_LIMIT_REQUESTS=5
AUTH_RATE_LIMIT_WINDOW=300

# Organization Tiers
FREE_TIER_REQUESTS=100
BASIC_TIER_REQUESTS=1000
PREMIUM_TIER_REQUESTS=5000
ENTERPRISE_TIER_REQUESTS=50000

# Security Features
ENABLE_RATE_LIMITING=true
ENABLE_ORGANIZATION_LIMITS=true
ENABLE_CONCURRENT_LIMITS=true
ENABLE_ABUSE_DETECTION=true
ENABLE_IP_BLOCKING=true
ENABLE_REQUEST_SIZE_VALIDATION=true
ENABLE_SIGNATURE_VALIDATION=false

# Request Limits
MAX_REQUEST_SIZE=10485760  # 10MB
MAX_JSON_PAYLOAD_SIZE=1048576  # 1MB
MAX_CONCURRENT_PER_IP=10
MAX_CONCURRENT_PER_ORG=50

# Abuse Detection
SUSPICIOUS_ACTIVITY_THRESHOLD=50
AUTO_BLOCK_THRESHOLD=100
BLOCKED_IP_DURATION=3600

# Monitoring
ENABLE_SECURITY_LOGGING=true
LOG_SUCCESSFUL_REQUESTS=false  # Set to true in development
EVENTS_RETENTION_HOURS=72
METRICS_RETENTION_HOURS=168

# Whitelisting
WHITELISTED_IPS=127.0.0.1,::1
EXCLUDED_PATHS=/health,/docs,/redoc
```

### Environment-Specific Defaults

#### Development
- More lenient rate limits
- Request logging enabled
- Auto-response disabled
- Shorter data retention

#### Testing
- Very high limits
- Blocking disabled
- Minimal retention

#### Staging
- Production-like settings
- Most features enabled
- Moderate retention

#### Production
- Strict security settings
- All features enabled
- Long retention for forensics
- Request logging disabled for performance

## API Endpoints

The system adds the following management endpoints:

### Security Dashboard
```
GET /security/dashboard
```
Returns comprehensive security metrics and dashboard data.

### Configuration Management
```
GET /security/config
POST /security/config
```
Get or update security configuration at runtime.

### Alert Management
```
GET /security/alerts
POST /security/alerts/{alert_id}/acknowledge
POST /security/alerts/{alert_id}/resolve
```
Manage security alerts and incidents.

### Rate Limit Management
```
GET /security/rate-limits/{client_id}
POST /security/rate-limits/{client_id}/reset
```
View and manage rate limits for specific clients.

### IP Management
```
GET /security/blocked-ips
POST /security/ip/{ip_address}/unblock
```
Manage blocked IP addresses.

## Usage Examples

### Basic Integration

```python
from fastapi import FastAPI
from app.security import add_security_to_app, SecuritySettings

app = FastAPI()

# Add security with default settings
security_integration = add_security_to_app(app)
```

### Custom Configuration

```python
from app.security import SecuritySettings, add_security_to_app

# Custom security settings
settings = SecuritySettings(
    environment="production",
    security_level="high",
    redis_url="redis://localhost:6379/0",
    global_rate_limit_requests=500,
    enable_signature_validation=True,
    signature_secret="your-secret-key"
)

app = FastAPI()
security_integration = add_security_to_app(app, settings)
```

### Custom Alert Handlers

```python
async def slack_alert_handler(alert):
    """Send alerts to Slack"""
    if alert.severity == "critical":
        # Send to Slack webhook
        pass

async def database_alert_handler(alert):
    """Store alerts in database"""
    # Save to your database
    pass

# Add custom handlers
security_integration = add_security_to_app(
    app, 
    alert_handlers=[slack_alert_handler, database_alert_handler]
)
```

### Runtime Configuration Updates

```python
# Update rate limits at runtime
security_integration.update_config({
    "global_rate_limit_requests": 2000,
    "enable_ip_blocking": False
})
```

## Performance Considerations

### Redis Usage
- Uses Lua scripts for atomic operations
- Sliding window algorithm for accuracy
- Automatic cleanup of expired data
- Connection pooling and failover

### Memory Management
- In-memory caching for performance
- Configurable data retention
- Automatic cleanup of old events
- Bounded collections to prevent memory leaks

### Performance Impact
- Sub-millisecond rate limit checks
- <1% performance overhead in benchmarks
- Graceful degradation when Redis unavailable
- Optimized middleware ordering

## Security Best Practices

### Production Deployment
1. **Use Redis with persistence** for rate limit data
2. **Enable signature validation** for API endpoints
3. **Configure proper CORS** settings
4. **Use TLS/SSL** for Redis connections
5. **Set up monitoring** and alerting
6. **Regularly review** security logs
7. **Keep rate limits** appropriate for your use case
8. **Test failover scenarios**

### Monitoring Recommendations
1. **Set up alerts** for critical security events
2. **Monitor** Redis performance and availability
3. **Track** rate limit effectiveness
4. **Review** blocked IPs regularly
5. **Analyze** security trends
6. **Test** emergency response procedures

## Testing

The system includes comprehensive tests:

```bash
# Run all tests
pytest test_security_system.py -v

# Run specific test categories
pytest test_security_system.py::TestRateLimiter -v
pytest test_security_system.py::TestSecurityMiddleware -v
pytest test_security_system.py::TestSecurityMonitoring -v

# Run integration tests (requires Redis)
pytest test_security_system.py -m integration -v
```

## Troubleshooting

### Common Issues

1. **Redis Connection Errors**
   - Check Redis URL and credentials
   - Verify Redis server is running
   - Check network connectivity
   - Review firewall settings

2. **Rate Limits Too Restrictive**
   - Check configuration values
   - Review rate limit logs
   - Adjust limits for your use case
   - Consider organization tiers

3. **Performance Issues**
   - Monitor Redis performance
   - Check middleware ordering
   - Review rate limit algorithms
   - Consider Redis clustering

4. **False Positives in Abuse Detection**
   - Adjust thresholds
   - Review IP whitelisting
   - Check for legitimate bulk operations
   - Tune detection algorithms

### Debug Mode

Enable debug logging for troubleshooting:

```python
import logging
logging.getLogger('app.security').setLevel(logging.DEBUG)
```

### Health Checks

The system provides health check information:

```python
# Check system health
dashboard_data = await security_integration.get_dashboard_data()
system_health = dashboard_data["system_health"]
```

## Migration from Basic Middleware

If upgrading from the basic rate limiting middleware:

1. **Install Redis** and configure connection
2. **Update imports** to use new security system
3. **Configure** environment variables
4. **Test** rate limiting behavior
5. **Monitor** security events
6. **Gradually enable** advanced features

The system is designed to gracefully fall back to basic middleware if Redis is unavailable, ensuring no service disruption during migration.

## Support and Maintenance

### Monitoring Checklist
- [ ] Redis server health and performance
- [ ] Rate limiting effectiveness
- [ ] Security alert volume and types
- [ ] IP blocking accuracy
- [ ] Performance impact metrics
- [ ] Configuration drift detection

### Regular Tasks
- Review and archive old security events
- Update rate limits based on usage patterns
- Analyze security trends and threats
- Test failover and recovery procedures
- Update IP whitelists and blacklists
- Review and tune abuse detection thresholds

For additional support, refer to the test suite and inline documentation in the source code.