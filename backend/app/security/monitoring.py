"""
Security Monitoring and Alerting System

This module provides comprehensive security monitoring including:
- Real-time security event tracking
- Alert generation for suspicious activities
- Performance metrics collection
- Security dashboard data
- Automated response triggers
"""

import asyncio
import json
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
from collections import defaultdict, deque

import redis.asyncio as redis
from pydantic import BaseModel

from .rate_limiter import SecurityEvent, SecurityEventType


logger = logging.getLogger(__name__)


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class MetricType(str, Enum):
    """Metric types for monitoring."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    RATE = "rate"


@dataclass
class SecurityAlert:
    """Security alert data structure."""
    alert_id: str
    alert_type: str
    severity: AlertSeverity
    title: str
    description: str
    client_id: str
    ip_address: str
    endpoint: str
    timestamp: datetime
    metadata: Dict[str, Any]
    acknowledged: bool = False
    resolved: bool = False


@dataclass
class SecurityMetric:
    """Security metric data structure."""
    name: str
    type: MetricType
    value: float
    timestamp: datetime
    labels: Dict[str, str]
    description: Optional[str] = None


class SecurityMonitor:
    """
    Security monitoring system with real-time alerting and metrics.
    """
    
    def __init__(
        self,
        redis_client: redis.Redis,
        alert_handlers: Optional[List[Callable]] = None,
        metrics_retention_hours: int = 168,  # 7 days
        events_retention_hours: int = 72,    # 3 days
        enable_auto_response: bool = True
    ):
        self.redis = redis_client
        self.alert_handlers = alert_handlers or []
        self.metrics_retention_hours = metrics_retention_hours
        self.events_retention_hours = events_retention_hours
        self.enable_auto_response = enable_auto_response
        
        # In-memory tracking for performance
        self.event_counters: Dict[str, int] = defaultdict(int)
        self.recent_events: deque = deque(maxlen=1000)
        self.metrics_cache: Dict[str, SecurityMetric] = {}
        
        # Alert thresholds
        self.alert_thresholds = {
            "failed_auth_attempts": {"threshold": 10, "window": 300, "severity": AlertSeverity.HIGH},
            "rate_limit_violations": {"threshold": 5, "window": 300, "severity": AlertSeverity.MEDIUM},
            "large_payload_attempts": {"threshold": 3, "window": 600, "severity": AlertSeverity.MEDIUM},
            "concurrent_limit_violations": {"threshold": 5, "window": 300, "severity": AlertSeverity.HIGH},
            "suspicious_activity": {"threshold": 1, "window": 60, "severity": AlertSeverity.HIGH},
            "ip_block_events": {"threshold": 1, "window": 60, "severity": AlertSeverity.CRITICAL},
        }
        
        # Performance tracking
        self.performance_metrics = {
            "request_count": 0,
            "rate_limit_checks": 0,
            "blocked_requests": 0,
            "security_violations": 0,
            "response_times": deque(maxlen=1000),
        }
        
        # Start background tasks
        asyncio.create_task(self._start_monitoring_tasks())
    
    async def record_security_event(self, event: SecurityEvent):
        """
        Record a security event and trigger monitoring logic.
        
        Args:
            event: Security event to record
        """
        try:
            # Store event in Redis
            event_key = f"security:events:{event.client_id}:{int(time.time())}"
            event_data = asdict(event)
            event_data['timestamp'] = event.timestamp.isoformat()
            
            await self.redis.setex(
                event_key,
                self.events_retention_hours * 3600,
                json.dumps(event_data)
            )
            
            # Update in-memory tracking
            self.recent_events.append(event)
            self.event_counters[event.event_type] += 1
            self.performance_metrics["security_violations"] += 1
            
            # Update metrics
            await self._update_event_metrics(event)
            
            # Check for alert conditions
            await self._check_alert_conditions(event)
            
            # Log event
            logger.info(
                f"Security event recorded: {event.event_type} from {event.ip_address} "
                f"on {event.endpoint}"
            )
            
        except Exception as e:
            logger.error(f"Failed to record security event: {e}")
    
    async def record_metric(self, metric: SecurityMetric):
        """
        Record a security metric.
        
        Args:
            metric: Security metric to record
        """
        try:
            # Store metric in Redis
            metric_key = f"security:metrics:{metric.name}:{int(time.time())}"
            metric_data = asdict(metric)
            metric_data['timestamp'] = metric.timestamp.isoformat()
            
            await self.redis.setex(
                metric_key,
                self.metrics_retention_hours * 3600,
                json.dumps(metric_data)
            )
            
            # Update cache
            self.metrics_cache[metric.name] = metric
            
            # Update performance counters
            if metric.name == "request_processing_time":
                self.performance_metrics["response_times"].append(metric.value)
            elif metric.name == "rate_limit_checks":
                self.performance_metrics["rate_limit_checks"] += int(metric.value)
            
        except Exception as e:
            logger.error(f"Failed to record metric: {e}")
    
    async def create_alert(
        self,
        alert_type: str,
        severity: AlertSeverity,
        title: str,
        description: str,
        client_id: str,
        ip_address: str,
        endpoint: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> SecurityAlert:
        """
        Create and process a security alert.
        
        Args:
            alert_type: Type of alert
            severity: Alert severity level
            title: Alert title
            description: Alert description
            client_id: Associated client ID
            ip_address: Source IP address
            endpoint: Affected endpoint
            metadata: Additional alert metadata
            
        Returns:
            Created security alert
        """
        alert = SecurityAlert(
            alert_id=f"alert_{int(time.time())}_{hash(client_id)}",
            alert_type=alert_type,
            severity=severity,
            title=title,
            description=description,
            client_id=client_id,
            ip_address=ip_address,
            endpoint=endpoint,
            timestamp=datetime.now(),
            metadata=metadata or {}
        )
        
        try:
            # Store alert in Redis
            alert_key = f"security:alerts:{alert.alert_id}"
            alert_data = asdict(alert)
            alert_data['timestamp'] = alert.timestamp.isoformat()
            
            await self.redis.setex(
                alert_key,
                86400 * 7,  # 7 days retention
                json.dumps(alert_data)
            )
            
            # Add to active alerts list
            await self.redis.zadd(
                "security:active_alerts",
                {alert.alert_id: time.time()}
            )
            
            # Trigger alert handlers
            await self._trigger_alert_handlers(alert)
            
            # Auto-response for critical alerts
            if self.enable_auto_response and severity == AlertSeverity.CRITICAL:
                await self._trigger_auto_response(alert)
            
            logger.warning(
                f"Security alert created: {alert.alert_type} ({severity}) - {title}"
            )
            
            return alert
            
        except Exception as e:
            logger.error(f"Failed to create security alert: {e}")
            return alert
    
    async def get_security_dashboard_data(self) -> Dict[str, Any]:
        """
        Get comprehensive security dashboard data.
        
        Returns:
            Dictionary containing dashboard metrics and data
        """
        try:
            now = time.time()
            
            # Recent events summary (last 24 hours)
            events_summary = await self._get_events_summary(24)
            
            # Active alerts
            active_alerts = await self._get_active_alerts()
            
            # Rate limiting statistics
            rate_limit_stats = await self._get_rate_limit_statistics()
            
            # Performance metrics
            performance_stats = self._get_performance_statistics()
            
            # Top blocked IPs
            blocked_ips = await self._get_blocked_ips_summary()
            
            # Threat intelligence
            threat_summary = await self._get_threat_summary()
            
            return {
                "timestamp": datetime.now().isoformat(),
                "events_summary": events_summary,
                "active_alerts": active_alerts,
                "rate_limit_stats": rate_limit_stats,
                "performance_stats": performance_stats,
                "blocked_ips": blocked_ips,
                "threat_summary": threat_summary,
                "system_health": {
                    "redis_connected": await self._check_redis_health(),
                    "monitoring_active": True,
                    "auto_response_enabled": self.enable_auto_response
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get dashboard data: {e}")
            return {"error": str(e), "timestamp": datetime.now().isoformat()}
    
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """
        Acknowledge a security alert.
        
        Args:
            alert_id: Alert ID to acknowledge
            acknowledged_by: User who acknowledged the alert
            
        Returns:
            True if alert was successfully acknowledged
        """
        try:
            alert_key = f"security:alerts:{alert_id}"
            alert_data = await self.redis.get(alert_key)
            
            if not alert_data:
                return False
            
            alert_dict = json.loads(alert_data)
            alert_dict['acknowledged'] = True
            alert_dict['acknowledged_by'] = acknowledged_by
            alert_dict['acknowledged_at'] = datetime.now().isoformat()
            
            await self.redis.setex(
                alert_key,
                86400 * 7,
                json.dumps(alert_dict)
            )
            
            logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to acknowledge alert {alert_id}: {e}")
            return False
    
    async def resolve_alert(self, alert_id: str, resolved_by: str, resolution_notes: str) -> bool:
        """
        Resolve a security alert.
        
        Args:
            alert_id: Alert ID to resolve
            resolved_by: User who resolved the alert
            resolution_notes: Notes about the resolution
            
        Returns:
            True if alert was successfully resolved
        """
        try:
            alert_key = f"security:alerts:{alert_id}"
            alert_data = await self.redis.get(alert_key)
            
            if not alert_data:
                return False
            
            alert_dict = json.loads(alert_data)
            alert_dict['resolved'] = True
            alert_dict['resolved_by'] = resolved_by
            alert_dict['resolved_at'] = datetime.now().isoformat()
            alert_dict['resolution_notes'] = resolution_notes
            
            await self.redis.setex(
                alert_key,
                86400 * 7,
                json.dumps(alert_dict)
            )
            
            # Remove from active alerts
            await self.redis.zrem("security:active_alerts", alert_id)
            
            logger.info(f"Alert {alert_id} resolved by {resolved_by}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to resolve alert {alert_id}: {e}")
            return False
    
    async def _update_event_metrics(self, event: SecurityEvent):
        """Update metrics based on security event."""
        # Event type counter
        await self.record_metric(SecurityMetric(
            name=f"security_events_{event.event_type}",
            type=MetricType.COUNTER,
            value=1,
            timestamp=datetime.now(),
            labels={"event_type": event.event_type, "client_id": event.client_id}
        ))
        
        # IP-based metrics
        await self.record_metric(SecurityMetric(
            name="security_events_by_ip",
            type=MetricType.COUNTER,
            value=1,
            timestamp=datetime.now(),
            labels={"ip_address": event.ip_address, "event_type": event.event_type}
        ))
        
        # Endpoint-based metrics
        await self.record_metric(SecurityMetric(
            name="security_events_by_endpoint",
            type=MetricType.COUNTER,
            value=1,
            timestamp=datetime.now(),
            labels={"endpoint": event.endpoint, "event_type": event.event_type}
        ))
    
    async def _check_alert_conditions(self, event: SecurityEvent):
        """Check if event triggers any alert conditions."""
        event_type_key = f"alert_trigger_{event.event_type}"
        
        if event_type_key not in self.alert_thresholds:
            return
        
        threshold_config = self.alert_thresholds[event_type_key]
        threshold = threshold_config["threshold"]
        window = threshold_config["window"]
        severity = threshold_config["severity"]
        
        # Count recent events of this type from this client
        recent_count = await self._count_recent_events(
            event.client_id,
            event.event_type,
            window
        )
        
        if recent_count >= threshold:
            await self.create_alert(
                alert_type=f"threshold_exceeded_{event.event_type}",
                severity=severity,
                title=f"Security Event Threshold Exceeded",
                description=f"Client {event.client_id} exceeded threshold for {event.event_type}: "
                           f"{recent_count} events in {window} seconds",
                client_id=event.client_id,
                ip_address=event.ip_address,
                endpoint=event.endpoint,
                metadata={
                    "event_type": event.event_type,
                    "threshold": threshold,
                    "actual_count": recent_count,
                    "window_seconds": window
                }
            )
    
    async def _count_recent_events(
        self,
        client_id: str,
        event_type: SecurityEventType,
        window_seconds: int
    ) -> int:
        """Count recent events of a specific type from a client."""
        try:
            now = time.time()
            pattern = f"security:events:{client_id}:*"
            count = 0
            
            async for key in self.redis.scan_iter(match=pattern):
                event_data = await self.redis.get(key)
                if event_data:
                    event_dict = json.loads(event_data)
                    event_time = datetime.fromisoformat(event_dict['timestamp']).timestamp()
                    
                    if (now - event_time <= window_seconds and 
                        event_dict.get('event_type') == event_type):
                        count += 1
            
            return count
            
        except Exception as e:
            logger.error(f"Failed to count recent events: {e}")
            return 0
    
    async def _trigger_alert_handlers(self, alert: SecurityAlert):
        """Trigger all registered alert handlers."""
        for handler in self.alert_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(alert)
                else:
                    handler(alert)
            except Exception as e:
                logger.error(f"Alert handler failed: {e}")
    
    async def _trigger_auto_response(self, alert: SecurityAlert):
        """Trigger automated response for critical alerts."""
        try:
            # Auto-block IP for critical security events
            if alert.severity == AlertSeverity.CRITICAL:
                # Import here to avoid circular imports
                from .rate_limiter import get_rate_limiter
                
                rate_limiter = get_rate_limiter()
                if rate_limiter:
                    await rate_limiter.block_ip(
                        alert.ip_address,
                        3600  # 1 hour block
                    )
                    
                    logger.warning(
                        f"Auto-response: Blocked IP {alert.ip_address} due to "
                        f"critical alert {alert.alert_id}"
                    )
        
        except Exception as e:
            logger.error(f"Auto-response failed: {e}")
    
    async def _get_events_summary(self, hours: int) -> Dict[str, Any]:
        """Get summary of security events for the specified time period."""
        try:
            now = time.time()
            cutoff = now - (hours * 3600)
            
            event_counts = defaultdict(int)
            ip_counts = defaultdict(int)
            endpoint_counts = defaultdict(int)
            
            # Scan recent events
            pattern = "security:events:*"
            async for key in self.redis.scan_iter(match=pattern):
                event_data = await self.redis.get(key)
                if event_data:
                    event_dict = json.loads(event_data)
                    event_time = datetime.fromisoformat(event_dict['timestamp']).timestamp()
                    
                    if event_time >= cutoff:
                        event_type = event_dict.get('event_type', 'unknown')
                        ip_address = event_dict.get('ip_address', 'unknown')
                        endpoint = event_dict.get('endpoint', 'unknown')
                        
                        event_counts[event_type] += 1
                        ip_counts[ip_address] += 1
                        endpoint_counts[endpoint] += 1
            
            return {
                "time_period_hours": hours,
                "total_events": sum(event_counts.values()),
                "events_by_type": dict(event_counts),
                "top_source_ips": dict(sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)[:10]),
                "top_endpoints": dict(sorted(endpoint_counts.items(), key=lambda x: x[1], reverse=True)[:10])
            }
            
        except Exception as e:
            logger.error(f"Failed to get events summary: {e}")
            return {"error": str(e)}
    
    async def _get_active_alerts(self) -> List[Dict[str, Any]]:
        """Get list of active (unresolved) alerts."""
        try:
            alert_ids = await self.redis.zrange("security:active_alerts", 0, -1)
            alerts = []
            
            for alert_id in alert_ids:
                alert_key = f"security:alerts:{alert_id.decode()}"
                alert_data = await self.redis.get(alert_key)
                
                if alert_data:
                    alert_dict = json.loads(alert_data)
                    if not alert_dict.get('resolved', False):
                        alerts.append(alert_dict)
            
            # Sort by timestamp (newest first)
            alerts.sort(key=lambda x: x['timestamp'], reverse=True)
            return alerts
            
        except Exception as e:
            logger.error(f"Failed to get active alerts: {e}")
            return []
    
    async def _get_rate_limit_statistics(self) -> Dict[str, Any]:
        """Get rate limiting statistics."""
        return {
            "total_checks": self.performance_metrics["rate_limit_checks"],
            "blocked_requests": self.performance_metrics["blocked_requests"],
            "block_rate": (
                self.performance_metrics["blocked_requests"] / 
                max(1, self.performance_metrics["rate_limit_checks"])
            ) * 100
        }
    
    def _get_performance_statistics(self) -> Dict[str, Any]:
        """Get performance statistics."""
        response_times = list(self.performance_metrics["response_times"])
        
        if response_times:
            avg_response_time = sum(response_times) / len(response_times)
            max_response_time = max(response_times)
            min_response_time = min(response_times)
        else:
            avg_response_time = max_response_time = min_response_time = 0
        
        return {
            "total_requests": self.performance_metrics["request_count"],
            "security_violations": self.performance_metrics["security_violations"],
            "avg_response_time_ms": avg_response_time * 1000,
            "max_response_time_ms": max_response_time * 1000,
            "min_response_time_ms": min_response_time * 1000,
            "violation_rate": (
                self.performance_metrics["security_violations"] / 
                max(1, self.performance_metrics["request_count"])
            ) * 100
        }
    
    async def _get_blocked_ips_summary(self) -> List[Dict[str, Any]]:
        """Get summary of currently blocked IPs."""
        try:
            blocked_ips = []
            pattern = "rate_limit:blocked_ip:*"
            
            async for key in self.redis.scan_iter(match=pattern):
                ip = key.decode().split(":")[-1]
                ttl = await self.redis.ttl(key)
                blocked_until_str = await self.redis.get(key)
                
                if blocked_until_str and ttl > 0:
                    blocked_until = int(blocked_until_str)
                    blocked_ips.append({
                        "ip_address": ip,
                        "blocked_until": datetime.fromtimestamp(blocked_until).isoformat(),
                        "remaining_seconds": ttl
                    })
            
            return sorted(blocked_ips, key=lambda x: x['remaining_seconds'], reverse=True)
            
        except Exception as e:
            logger.error(f"Failed to get blocked IPs: {e}")
            return []
    
    async def _get_threat_summary(self) -> Dict[str, Any]:
        """Get threat intelligence summary."""
        # Analyze recent patterns for threat intelligence
        high_risk_ips = set()
        suspicious_patterns = []
        
        # Analyze recent events for patterns
        for event in list(self.recent_events)[-100:]:  # Last 100 events
            if event.event_type in [SecurityEventType.SUSPICIOUS_ACTIVITY, SecurityEventType.IP_BLOCKED]:
                high_risk_ips.add(event.ip_address)
            
            if event.event_type == SecurityEventType.RATE_LIMIT_EXCEEDED:
                suspicious_patterns.append({
                    "pattern": "rate_limit_abuse",
                    "ip": event.ip_address,
                    "endpoint": event.endpoint
                })
        
        return {
            "high_risk_ip_count": len(high_risk_ips),
            "high_risk_ips": list(high_risk_ips)[:10],  # Top 10
            "suspicious_pattern_count": len(suspicious_patterns),
            "threat_level": self._calculate_threat_level(len(high_risk_ips), len(suspicious_patterns))
        }
    
    def _calculate_threat_level(self, high_risk_count: int, pattern_count: int) -> str:
        """Calculate overall threat level."""
        total_score = high_risk_count * 2 + pattern_count
        
        if total_score >= 20:
            return "HIGH"
        elif total_score >= 10:
            return "MEDIUM"
        elif total_score >= 5:
            return "LOW"
        else:
            return "MINIMAL"
    
    async def _check_redis_health(self) -> bool:
        """Check if Redis connection is healthy."""
        try:
            await self.redis.ping()
            return True
        except Exception:
            return False
    
    async def _start_monitoring_tasks(self):
        """Start background monitoring tasks."""
        try:
            # Start periodic cleanup
            asyncio.create_task(self._periodic_cleanup())
            
            # Start metrics aggregation
            asyncio.create_task(self._periodic_metrics_aggregation())
            
            logger.info("Security monitoring tasks started")
            
        except Exception as e:
            logger.error(f"Failed to start monitoring tasks: {e}")
    
    async def _periodic_cleanup(self):
        """Periodic cleanup of old data."""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Clean up old events
                cutoff_time = time.time() - (self.events_retention_hours * 3600)
                pattern = "security:events:*"
                
                deleted_count = 0
                async for key in self.redis.scan_iter(match=pattern):
                    # Extract timestamp from key
                    try:
                        timestamp = int(key.decode().split(":")[-1])
                        if timestamp < cutoff_time:
                            await self.redis.delete(key)
                            deleted_count += 1
                    except (ValueError, IndexError):
                        continue
                
                logger.info(f"Cleaned up {deleted_count} old security events")
                
            except Exception as e:
                logger.error(f"Periodic cleanup failed: {e}")
    
    async def _periodic_metrics_aggregation(self):
        """Periodic aggregation of metrics."""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                # Aggregate performance metrics
                now = datetime.now()
                
                # Request rate metric
                await self.record_metric(SecurityMetric(
                    name="request_rate_per_minute",
                    type=MetricType.RATE,
                    value=self.performance_metrics["request_count"] / 5,  # 5-minute window
                    timestamp=now,
                    labels={"aggregation": "5min"}
                ))
                
                # Reset counters
                self.performance_metrics["request_count"] = 0
                
                logger.debug("Completed metrics aggregation")
                
            except Exception as e:
                logger.error(f"Metrics aggregation failed: {e}")


# Global monitor instance
security_monitor: Optional[SecurityMonitor] = None


def get_security_monitor() -> SecurityMonitor:
    """Get the global security monitor instance."""
    if security_monitor is None:
        raise RuntimeError("Security monitor not initialized")
    return security_monitor


def init_security_monitor(
    redis_client: redis.Redis,
    alert_handlers: Optional[List[Callable]] = None,
    **kwargs
) -> SecurityMonitor:
    """Initialize the global security monitor instance."""
    global security_monitor
    security_monitor = SecurityMonitor(redis_client, alert_handlers, **kwargs)
    return security_monitor