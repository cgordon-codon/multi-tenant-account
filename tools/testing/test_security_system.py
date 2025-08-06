"""
Comprehensive Test Suite for Advanced Security System

This test suite covers:
- Rate limiting functionality
- Security middleware behavior
- Abuse detection and IP blocking
- Organization-specific limits
- Concurrent request limiting
- Request size validation
- Security monitoring and alerting
"""

import asyncio
import pytest
import time
import json
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

import redis.asyncio as redis
from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.security.rate_limiter import (
    AdvancedRateLimiter,
    RateLimitConfig,
    RateLimitType,
    SecurityEvent,
    SecurityEventType,
    RateLimit,
    OrganizationTier
)
from app.security.middleware import AdvancedSecurityMiddleware, SecurityConfig
from app.security.monitoring import SecurityMonitor, SecurityAlert, AlertSeverity
from app.security.config import SecurityConfigManager, SecuritySettings, Environment
from app.security.integration import add_security_to_app, SecurityIntegration


@pytest.fixture
async def redis_client():
    """Create a test Redis client."""
    try:
        client = redis.from_url("redis://localhost:6379/15")  # Use DB 15 for tests
        await client.ping()
        yield client
        # Cleanup
        await client.flushdb()
        await client.close()
    except redis.ConnectionError:
        pytest.skip("Redis not available for testing")


@pytest.fixture
def rate_limit_config():
    """Create test rate limit configuration."""
    return RateLimitConfig(
        global_limits={
            "default": RateLimit(requests=10, window_seconds=60),
            "auth": RateLimit(requests=3, window_seconds=300, block_duration_seconds=600),
        },
        organization_limits={
            OrganizationTier.FREE: RateLimit(requests=5, window_seconds=60),
            OrganizationTier.PREMIUM: RateLimit(requests=50, window_seconds=60),
        },
        endpoint_limits={
            "/test": RateLimit(requests=2, window_seconds=60),
        },
        max_request_size=1024,  # 1KB for testing
        max_concurrent_requests_per_ip=3,
        suspicious_activity_threshold=5,
        auto_block_threshold=8,
    )


@pytest.fixture
async def rate_limiter(redis_client, rate_limit_config):
    """Create test rate limiter."""
    return AdvancedRateLimiter(redis_client, rate_limit_config)


@pytest.fixture
def security_config():
    """Create test security configuration."""
    return SecurityConfig(
        redis_url="redis://localhost:6379/15",
        enable_rate_limiting=True,
        enable_organization_limits=True,
        enable_concurrent_limits=True,
        enable_abuse_detection=True,
        enable_request_size_validation=True,
        auto_block_threshold=8,
    )


@pytest.fixture
async def security_monitor(redis_client):
    """Create test security monitor."""
    return SecurityMonitor(redis_client, enable_auto_response=False)


class TestRateLimiter:
    """Test suite for the AdvancedRateLimiter class."""
    
    @pytest.mark.asyncio
    async def test_basic_rate_limiting(self, rate_limiter):
        """Test basic rate limiting functionality."""
        client_id = "test_client"
        rate_limit = RateLimit(requests=3, window_seconds=60)
        
        # First 3 requests should be allowed
        for i in range(3):
            allowed, remaining, reset_time = await rate_limiter.check_rate_limit(
                client_id, RateLimitType.GLOBAL, rate_limit
            )
            assert allowed is True
            assert remaining == 2 - i
        
        # 4th request should be denied
        allowed, remaining, reset_time = await rate_limiter.check_rate_limit(
            client_id, RateLimitType.GLOBAL, rate_limit
        )
        assert allowed is False
        assert remaining == 0
    
    @pytest.mark.asyncio
    async def test_sliding_window(self, rate_limiter):
        """Test sliding window rate limiting."""
        client_id = "sliding_test"
        rate_limit = RateLimit(requests=2, window_seconds=2)  # 2 requests per 2 seconds
        
        # Make 2 requests - should be allowed
        for i in range(2):
            allowed, _, _ = await rate_limiter.check_rate_limit(
                client_id, RateLimitType.GLOBAL, rate_limit
            )
            assert allowed is True
        
        # 3rd request should be denied
        allowed, _, _ = await rate_limiter.check_rate_limit(
            client_id, RateLimitType.GLOBAL, rate_limit  
        )
        assert allowed is False
        
        # Wait for window to slide
        await asyncio.sleep(2.1)
        
        # Should be allowed again
        allowed, _, _ = await rate_limiter.check_rate_limit(
            client_id, RateLimitType.GLOBAL, rate_limit
        )
        assert allowed is True
    
    @pytest.mark.asyncio
    async def test_concurrent_limiting(self, rate_limiter):
        """Test concurrent request limiting."""
        client_id = "concurrent_test"
        max_concurrent = 2
        
        # Reserve 2 slots
        allowed1, remaining1 = await rate_limiter.check_concurrent_limit(
            client_id, max_concurrent, "req1"
        )
        assert allowed1 is True
        assert remaining1 == 1
        
        allowed2, remaining2 = await rate_limiter.check_concurrent_limit(
            client_id, max_concurrent, "req2"
        )
        assert allowed2 is True
        assert remaining2 == 0
        
        # 3rd request should be denied
        allowed3, remaining3 = await rate_limiter.check_concurrent_limit(
            client_id, max_concurrent, "req3"
        )
        assert allowed3 is False
        assert remaining3 == 0
        
        # Release one slot
        await rate_limiter.release_concurrent_slot(client_id, "req1")
        
        # Should be able to get a slot now
        allowed4, remaining4 = await rate_limiter.check_concurrent_limit(
            client_id, max_concurrent, "req4"
        )
        assert allowed4 is True
        assert remaining4 == 0
    
    @pytest.mark.asyncio
    async def test_ip_blocking(self, rate_limiter):
        """Test IP blocking functionality."""
        ip_address = "192.168.1.100"
        
        # IP should not be blocked initially
        blocked = await rate_limiter.is_ip_blocked(ip_address)
        assert blocked is False
        
        # Block the IP
        await rate_limiter.block_ip(ip_address, 5)  # 5 seconds
        
        # IP should now be blocked
        blocked = await rate_limiter.is_ip_blocked(ip_address)
        assert blocked is True
        
        # Wait for block to expire
        await asyncio.sleep(5.1)
        
        # IP should not be blocked anymore
        blocked = await rate_limiter.is_ip_blocked(ip_address)
        assert blocked is False
    
    @pytest.mark.asyncio
    async def test_suspicious_activity_detection(self, rate_limiter):
        """Test suspicious activity detection."""
        ip_address = "192.168.1.101"
        endpoint = "/test"
        
        # Generate suspicious activity (many requests quickly)
        for i in range(6):  # Threshold is 5
            suspicious = await rate_limiter.detect_suspicious_activity(
                ip_address, endpoint, time_window=60
            )
            if i < 5:
                assert suspicious is False
            else:
                assert suspicious is True
    
    @pytest.mark.asyncio  
    async def test_request_size_validation(self, rate_limiter):
        """Test request size validation."""
        # Mock request with large content-length
        mock_request = Mock()
        mock_request.headers = {"content-length": "2048"}  # 2KB > 1KB limit
        
        valid = await rate_limiter.validate_request_size(mock_request, max_size=1024)
        assert valid is False
        
        # Mock request with acceptable size
        mock_request.headers = {"content-length": "512"}  # 512B < 1KB limit
        valid = await rate_limiter.validate_request_size(mock_request, max_size=1024)
        assert valid is True


class TestSecurityMiddleware:
    """Test suite for the AdvancedSecurityMiddleware class."""
    
    @pytest.fixture
    def test_app(self, security_config, rate_limit_config):
        """Create test FastAPI app with security middleware."""
        app = FastAPI()
        
        @app.get("/test")
        async def test_endpoint():
            return {"message": "success"}
        
        @app.post("/test-post")
        async def test_post(data: dict):
            return {"received": data}
        
        # Add security middleware
        app.add_middleware(
            AdvancedSecurityMiddleware,
            config=security_config,
            rate_limit_config=rate_limit_config
        )
        
        return app
    
    @pytest.mark.asyncio
    async def test_rate_limiting_middleware(self, test_app):
        """Test rate limiting through middleware."""
        async with AsyncClient(app=test_app, base_url="http://test") as client:
            # Make requests up to the limit
            responses = []
            for i in range(12):  # Limit is 10
                response = await client.get("/test")
                responses.append(response)
            
            # First 10 should succeed
            for i in range(10):
                assert responses[i].status_code == 200
            
            # Next requests should be rate limited
            for i in range(10, 12):
                assert responses[i].status_code == 429
                assert "rate_limit_exceeded" in responses[i].json()["error"]
    
    @pytest.mark.asyncio
    async def test_request_size_middleware(self, test_app):
        """Test request size validation through middleware."""
        async with AsyncClient(app=test_app, base_url="http://test") as client:
            # Large payload should be rejected
            large_data = {"data": "x" * 2000}  # > 1KB limit
            response = await client.post("/test-post", json=large_data)
            assert response.status_code == 413
            
            # Small payload should be accepted
            small_data = {"data": "small"}
            response = await client.post("/test-post", json=small_data)
            assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_security_headers(self, test_app):
        """Test security headers are added."""
        async with AsyncClient(app=test_app, base_url="http://test") as client:
            response = await client.get("/test")
            
            assert "X-Request-ID" in response.headers
            assert "X-Process-Time" in response.headers
            assert "X-Content-Type-Options" in response.headers
            assert "X-Frame-Options" in response.headers
            assert "X-XSS-Protection" in response.headers
    
    @pytest.mark.asyncio
    async def test_excluded_paths(self, test_app):
        """Test that excluded paths bypass security checks."""
        # Add health endpoint
        @test_app.get("/health")
        async def health():
            return {"status": "ok"}
        
        async with AsyncClient(app=test_app, base_url="http://test") as client:
            # Health endpoint should always work even with many requests
            for i in range(20):  # Way over rate limit
                response = await client.get("/health")
                assert response.status_code == 200


class TestSecurityMonitoring:
    """Test suite for the SecurityMonitor class."""
    
    @pytest.mark.asyncio
    async def test_security_event_recording(self, security_monitor):
        """Test recording security events."""
        event = SecurityEvent(
            event_type=SecurityEventType.RATE_LIMIT_EXCEEDED,
            client_id="test_client",
            ip_address="192.168.1.1",
            user_agent="test-agent",
            endpoint="/test",
            timestamp=datetime.now(),
            details={"limit": 10, "actual": 11}
        )
        
        await security_monitor.record_security_event(event)
        
        # Check that event was recorded
        assert len(security_monitor.recent_events) == 1
        assert security_monitor.event_counters[SecurityEventType.RATE_LIMIT_EXCEEDED] == 1
    
    @pytest.mark.asyncio
    async def test_alert_creation(self, security_monitor):
        """Test security alert creation."""
        alert = await security_monitor.create_alert(
            alert_type="test_alert",
            severity=AlertSeverity.HIGH,
            title="Test Alert",
            description="This is a test alert",
            client_id="test_client",
            ip_address="192.168.1.1",
            endpoint="/test"
        )
        
        assert alert.alert_type == "test_alert"
        assert alert.severity == AlertSeverity.HIGH
        assert alert.title == "Test Alert"
        assert not alert.acknowledged
        assert not alert.resolved
    
    @pytest.mark.asyncio
    async def test_alert_acknowledgment(self, security_monitor):
        """Test alert acknowledgment."""
        # Create alert
        alert = await security_monitor.create_alert(
            alert_type="test_alert",
            severity=AlertSeverity.MEDIUM,
            title="Test Alert",
            description="Test",
            client_id="test",
            ip_address="192.168.1.1",
            endpoint="/test"
        )
        
        # Acknowledge alert
        success = await security_monitor.acknowledge_alert(alert.alert_id, "admin")
        assert success is True
    
    @pytest.mark.asyncio
    async def test_dashboard_data(self, security_monitor):
        """Test security dashboard data generation."""
        # Generate some test events
        for i in range(5):
            event = SecurityEvent(
                event_type=SecurityEventType.RATE_LIMIT_EXCEEDED,
                client_id=f"client_{i}",
                ip_address=f"192.168.1.{i}",
                user_agent="test-agent",
                endpoint="/test",
                timestamp=datetime.now(),
                details={"test": True}
            )
            await security_monitor.record_security_event(event)
        
        dashboard_data = await security_monitor.get_security_dashboard_data()
        
        assert "events_summary" in dashboard_data
        assert "active_alerts" in dashboard_data
        assert "rate_limit_stats" in dashboard_data
        assert "performance_stats" in dashboard_data
        assert "system_health" in dashboard_data


class TestSecurityConfiguration:
    """Test suite for security configuration management."""
    
    def test_development_config(self):
        """Test development environment configuration."""
        settings = SecuritySettings(environment=Environment.DEVELOPMENT)
        config_manager = SecurityConfigManager(settings)
        
        # Development should have more lenient settings
        assert config_manager.settings.global_rate_limit_requests > 1000
        assert config_manager.settings.enable_auto_response is False
    
    def test_production_config(self):
        """Test production environment configuration."""
        settings = SecuritySettings(environment=Environment.PRODUCTION)
        config_manager = SecurityConfigManager(settings)
        
        # Production should have strict settings
        assert config_manager.settings.enable_signature_validation is True
        assert config_manager.settings.enable_auto_response is True
        assert config_manager.settings.enable_ip_blocking is True
    
    def test_runtime_config_update(self):
        """Test runtime configuration updates."""
        config_manager = SecurityConfigManager()
        
        original_limit = config_manager.settings.global_rate_limit_requests
        updates = {"global_rate_limit_requests": 2000}
        
        applied = config_manager.update_runtime_config(updates)
        
        assert "global_rate_limit_requests" in applied
        assert config_manager.settings.global_rate_limit_requests == 2000
        assert applied["global_rate_limit_requests"]["old"] == original_limit
        assert applied["global_rate_limit_requests"]["new"] == 2000
    
    def test_config_validation(self):
        """Test configuration validation."""
        # Invalid configuration should raise error
        settings = SecuritySettings(
            enable_signature_validation=True,
            signature_secret=None  # Required when validation enabled
        )
        
        with pytest.raises(ValueError):
            SecurityConfigManager(settings)


class TestSecurityIntegration:
    """Test suite for security integration."""
    
    @pytest.fixture
    def test_app_with_security(self):
        """Create test app with integrated security."""
        app = FastAPI(title="Test API")
        
        @app.get("/api/test")
        async def test_endpoint():
            return {"message": "success"}
        
        # Use test settings
        settings = SecuritySettings(
            environment=Environment.TESTING,
            redis_url="redis://localhost:6379/15"
        )
        
        try:
            security_integration = add_security_to_app(app, settings)
            return app, security_integration
        except Exception:
            pytest.skip("Could not initialize security integration")
    
    def test_security_integration_initialization(self, test_app_with_security):
        """Test that security integration initializes properly."""
        app, security_integration = test_app_with_security
        
        assert security_integration is not None
        assert security_integration.config_manager is not None
        assert len(app.middleware_stack) > 0  # Security middleware added
    
    @pytest.mark.asyncio
    async def test_integrated_rate_limiting(self, test_app_with_security):
        """Test rate limiting in integrated app."""
        app, security_integration = test_app_with_security
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            # Make many requests to trigger rate limiting
            responses = []
            for i in range(15):
                try:
                    response = await client.get("/api/test")
                    responses.append(response)
                except Exception as e:
                    # Some requests might fail due to rate limiting
                    pass
            
            # Should have at least some successful responses
            successful = [r for r in responses if r.status_code == 200]
            rate_limited = [r for r in responses if r.status_code == 429]
            
            assert len(successful) > 0
            assert len(rate_limited) > 0  # Some should be rate limited


class TestSecurityMetrics:
    """Test suite for security metrics and performance."""
    
    @pytest.mark.asyncio
    async def test_performance_impact(self, redis_client):
        """Test that security middleware doesn't significantly impact performance."""
        app = FastAPI()
        
        @app.get("/test")
        async def test_endpoint():
            return {"message": "success"}
        
        # Test without security
        start_time = time.time()
        async with AsyncClient(app=app, base_url="http://test") as client:
            for i in range(10):
                await client.get("/test")
        baseline_time = time.time() - start_time
        
        # Add security middleware
        config = SecurityConfig(redis_url="redis://localhost:6379/15")
        app.add_middleware(AdvancedSecurityMiddleware, config=config)
        
        # Test with security
        start_time = time.time()
        async with AsyncClient(app=app, base_url="http://test") as client:
            for i in range(10):
                await client.get("/test")
        security_time = time.time() - start_time
        
        # Performance impact should be reasonable (less than 50% overhead)
        performance_impact = (security_time - baseline_time) / baseline_time
        assert performance_impact < 0.5  # Less than 50% overhead
    
    @pytest.mark.asyncio
    async def test_memory_usage(self, rate_limiter):
        """Test memory usage doesn't grow excessively."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Generate many rate limit checks
        for i in range(1000):
            await rate_limiter.check_rate_limit(
                f"client_{i % 100}",  # Reuse some client IDs
                RateLimitType.GLOBAL,
                RateLimit(requests=100, window_seconds=60)
            )
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (less than 50MB)
        assert memory_increase < 50 * 1024 * 1024  # 50MB


# Integration tests with real Redis
@pytest.mark.integration
class TestRedisIntegration:
    """Integration tests requiring actual Redis instance."""
    
    @pytest.mark.asyncio
    async def test_redis_failover(self):
        """Test behavior when Redis is unavailable."""
        # Test with invalid Redis URL
        config = SecurityConfig(redis_url="redis://invalid:6379")
        
        # Middleware should handle Redis failure gracefully
        app = FastAPI()
        
        @app.get("/test")
        async def test_endpoint():
            return {"message": "success"}
        
        app.add_middleware(AdvancedSecurityMiddleware, config=config)
        
        # Requests should still work (fail-open behavior)
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.get("/test")
            assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_redis_persistence(self, redis_client):
        """Test that rate limit data persists in Redis."""
        rate_limiter = AdvancedRateLimiter(redis_client)
        
        # Make some rate limited requests
        client_id = "persistent_test"
        rate_limit = RateLimit(requests=5, window_seconds=300)
        
        for i in range(3):
            await rate_limiter.check_rate_limit(client_id, RateLimitType.GLOBAL, rate_limit)
        
        # Check that data exists in Redis
        keys = await redis_client.keys("rate_limit:*")
        assert len(keys) > 0
        
        # Create new rate limiter instance (simulating restart)
        new_rate_limiter = AdvancedRateLimiter(redis_client)
        
        # Rate limit state should be preserved
        allowed, remaining, _ = await new_rate_limiter.check_rate_limit(
            client_id, RateLimitType.GLOBAL, rate_limit
        )
        assert allowed is True
        assert remaining == 1  # 3 requests already made, 2 remaining out of 5


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])