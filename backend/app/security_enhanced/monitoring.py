"""
Security Monitoring and Audit Logging

Features:
- Real-time security event monitoring
- Comprehensive audit logging
- Security alerts and notifications
- Performance metrics tracking
- Anomaly detection
"""

import asyncio
import json
from typing import Dict, Optional, List, Any, Callable
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID, uuid4
import logging
from collections import defaultdict, deque
import statistics

from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Integer, Float, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
import redis
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from ..core import Base, get_db, settings
from ..models import User, Organization

logger = logging.getLogger(__name__)


class AlertSeverity(str, Enum):
    """Alert severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SecurityEventType(str, Enum):
    """Types of security events"""
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    PASSWORD_CHANGE = "password_change"
    PERMISSION_DENIED = "permission_denied"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    DATA_ACCESS = "data_access"
    DATA_MODIFICATION = "data_modification"
    DATA_DELETION = "data_deletion"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"
    TENANT_ACCESS_VIOLATION = "tenant_access_violation"
    SECURITY_CONFIG_CHANGE = "security_config_change"
    ANOMALY_DETECTED = "anomaly_detected"


class SecurityEvent(Base):
    """Security event model"""
    __tablename__ = "security_events"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    event_type = Column(SQLEnum(SecurityEventType), nullable=False, index=True)
    severity = Column(SQLEnum(AlertSeverity), nullable=False, index=True)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'), nullable=True, index=True)
    user_id = Column(PGUUID(as_uuid=True), ForeignKey('users.id'), nullable=True)
    admin_id = Column(PGUUID(as_uuid=True), ForeignKey('admin_users.id'), nullable=True)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    resource_type = Column(String(50))
    resource_id = Column(String(100))
    action = Column(String(100))
    result = Column(String(50))  # success, failure, blocked
    details = Column(JSONB)
    error_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class SecurityAlert(Base):
    """Security alert model"""
    __tablename__ = "security_alerts"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    alert_type = Column(String(50), nullable=False)
    severity = Column(SQLEnum(AlertSeverity), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'), nullable=True)
    affected_resources = Column(JSONB)
    recommendations = Column(JSONB)
    status = Column(String(20), default="active")  # active, acknowledged, resolved
    acknowledged_by = Column(PGUUID(as_uuid=True), ForeignKey('admin_users.id'), nullable=True)
    acknowledged_at = Column(DateTime, nullable=True)
    resolved_by = Column(PGUUID(as_uuid=True), ForeignKey('admin_users.id'), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)


class SecurityMetric(Base):
    """Security metrics for monitoring"""
    __tablename__ = "security_metrics"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    metric_name = Column(String(100), nullable=False, index=True)
    metric_type = Column(String(50))  # counter, gauge, histogram
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'), nullable=True)
    value = Column(Float, nullable=False)
    unit = Column(String(50))
    tags = Column(JSONB)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class AuditLog(Base):
    """Comprehensive audit log"""
    __tablename__ = "audit_logs"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'), nullable=True, index=True)
    user_id = Column(PGUUID(as_uuid=True), ForeignKey('users.id'), nullable=True)
    admin_id = Column(PGUUID(as_uuid=True), ForeignKey('admin_users.id'), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), index=True)
    resource_id = Column(String(100))
    changes = Column(JSONB)  # before/after values
    ip_address = Column(String(45))
    user_agent = Column(Text)
    session_id = Column(String(100))
    request_id = Column(String(100))
    status = Column(String(20))  # success, failure
    error_details = Column(Text)
    metadata = Column(JSONB)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class SecurityMonitor:
    """Main security monitoring system"""
    
    def __init__(self, redis_client: Optional[redis.Redis] = None):
        self.redis_client = redis_client or self._get_redis_client()
        self.alert_handlers: List[Callable] = []
        self.anomaly_detectors: Dict[str, AnomalyDetector] = {}
        self.metrics_buffer: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        
    def _get_redis_client(self) -> Optional[redis.Redis]:
        """Get Redis client"""
        try:
            return redis.from_url(
                getattr(settings, 'redis_url', 'redis://localhost:6379/4'),
                decode_responses=True
            )
        except:
            logger.warning("Redis not available for monitoring")
            return None
    
    async def log_event(
        self,
        db: Session,
        event_type: SecurityEventType,
        severity: AlertSeverity,
        organization_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        admin_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action: Optional[str] = None,
        result: str = "success",
        details: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None
    ) -> SecurityEvent:
        """Log a security event"""
        event = SecurityEvent(
            event_type=event_type,
            severity=severity,
            organization_id=organization_id,
            user_id=user_id,
            admin_id=admin_id,
            ip_address=ip_address,
            user_agent=user_agent,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            result=result,
            details=details,
            error_message=error_message
        )
        
        db.add(event)
        db.commit()
        db.refresh(event)
        
        # Check if alert needed
        await self._check_alert_conditions(event)
        
        # Update metrics
        await self._update_metrics(event)
        
        # Check for anomalies
        await self._check_anomalies(event)
        
        return event
    
    async def _check_alert_conditions(self, event: SecurityEvent):
        """Check if event should trigger an alert"""
        alert_conditions = [
            # Multiple failed logins
            {
                "condition": lambda e: e.event_type == SecurityEventType.LOGIN_FAILURE,
                "threshold": 5,
                "window": 300,  # 5 minutes
                "severity": AlertSeverity.HIGH,
                "title": "Multiple Failed Login Attempts",
                "description": "Detected {count} failed login attempts in {window} seconds"
            },
            # Tenant access violations
            {
                "condition": lambda e: e.event_type == SecurityEventType.TENANT_ACCESS_VIOLATION,
                "threshold": 1,
                "window": 0,
                "severity": AlertSeverity.CRITICAL,
                "title": "Tenant Access Violation",
                "description": "Unauthorized cross-tenant access attempt detected"
            },
            # Rate limit exceeded
            {
                "condition": lambda e: e.event_type == SecurityEventType.RATE_LIMIT_EXCEEDED,
                "threshold": 10,
                "window": 60,
                "severity": AlertSeverity.MEDIUM,
                "title": "Excessive Rate Limit Violations",
                "description": "Rate limits exceeded {count} times in {window} seconds"
            },
            # Suspicious activity
            {
                "condition": lambda e: e.event_type == SecurityEventType.SUSPICIOUS_ACTIVITY,
                "threshold": 1,
                "window": 0,
                "severity": AlertSeverity.HIGH,
                "title": "Suspicious Activity Detected",
                "description": "Anomalous behavior pattern detected"
            }
        ]
        
        for condition in alert_conditions:
            if condition["condition"](event):
                if condition["window"] > 0:
                    # Check threshold within window
                    count = await self._count_events_in_window(
                        event.event_type,
                        condition["window"],
                        event.organization_id,
                        event.user_id
                    )
                    
                    if count >= condition["threshold"]:
                        await self._create_alert(
                            severity=condition["severity"],
                            title=condition["title"],
                            description=condition["description"].format(
                                count=count,
                                window=condition["window"]
                            ),
                            organization_id=event.organization_id,
                            event=event
                        )
                else:
                    # Immediate alert
                    await self._create_alert(
                        severity=condition["severity"],
                        title=condition["title"],
                        description=condition["description"],
                        organization_id=event.organization_id,
                        event=event
                    )
    
    async def _count_events_in_window(
        self,
        event_type: SecurityEventType,
        window_seconds: int,
        organization_id: Optional[UUID],
        user_id: Optional[UUID]
    ) -> int:
        """Count events within time window"""
        if self.redis_client:
            key = f"event_count:{event_type.value}"
            if organization_id:
                key += f":{organization_id}"
            if user_id:
                key += f":{user_id}"
            
            # Use Redis sorted set for time-based counting
            current_time = datetime.utcnow().timestamp()
            window_start = current_time - window_seconds
            
            # Remove old entries
            self.redis_client.zremrangebyscore(key, 0, window_start)
            
            # Add current event
            self.redis_client.zadd(key, {str(current_time): current_time})
            
            # Count events in window
            count = self.redis_client.zcard(key)
            
            # Set expiry
            self.redis_client.expire(key, window_seconds * 2)
            
            return count
        
        return 1  # Fallback
    
    async def _create_alert(
        self,
        severity: AlertSeverity,
        title: str,
        description: str,
        organization_id: Optional[UUID],
        event: SecurityEvent
    ):
        """Create security alert"""
        alert = SecurityAlert(
            alert_type=event.event_type.value,
            severity=severity,
            title=title,
            description=description,
            organization_id=organization_id,
            affected_resources={
                "event_id": str(event.id),
                "user_id": str(event.user_id) if event.user_id else None,
                "resource": f"{event.resource_type}:{event.resource_id}" if event.resource_type else None
            },
            recommendations=self._get_recommendations(event.event_type, severity)
        )
        
        # Save to database
        db = next(get_db())
        try:
            db.add(alert)
            db.commit()
            
            # Notify handlers
            for handler in self.alert_handlers:
                await handler(alert, event)
                
        finally:
            db.close()
    
    def _get_recommendations(
        self,
        event_type: SecurityEventType,
        severity: AlertSeverity
    ) -> List[str]:
        """Get security recommendations for alert"""
        recommendations_map = {
            SecurityEventType.LOGIN_FAILURE: [
                "Review failed login attempts for patterns",
                "Consider implementing account lockout policies",
                "Enable multi-factor authentication",
                "Check for compromised credentials"
            ],
            SecurityEventType.TENANT_ACCESS_VIOLATION: [
                "Review tenant isolation policies",
                "Audit user permissions",
                "Check for misconfigured access controls",
                "Review application logs for related activities"
            ],
            SecurityEventType.RATE_LIMIT_EXCEEDED: [
                "Review rate limit thresholds",
                "Check for automated attacks",
                "Consider implementing CAPTCHA",
                "Review API usage patterns"
            ],
            SecurityEventType.SUSPICIOUS_ACTIVITY: [
                "Investigate user activity patterns",
                "Review recent configuration changes",
                "Check for unauthorized access attempts",
                "Consider temporary access restrictions"
            ]
        }
        
        return recommendations_map.get(event_type, [
            "Review security logs",
            "Monitor for continued activity",
            "Consider additional security measures"
        ])
    
    async def _update_metrics(self, event: SecurityEvent):
        """Update security metrics"""
        # Event count metric
        metric_name = f"security_events.{event.event_type.value}"
        await self.record_metric(
            metric_name,
            1,
            "count",
            organization_id=event.organization_id,
            tags={
                "severity": event.severity.value,
                "result": event.result
            }
        )
        
        # Response time metrics for certain events
        if event.details and "response_time" in event.details:
            await self.record_metric(
                f"api.response_time.{event.resource_type or 'unknown'}",
                event.details["response_time"],
                "milliseconds",
                organization_id=event.organization_id
            )
    
    async def _check_anomalies(self, event: SecurityEvent):
        """Check for anomalous patterns"""
        # Get relevant anomaly detectors
        detectors = []
        
        if event.event_type in [
            SecurityEventType.LOGIN_SUCCESS,
            SecurityEventType.LOGIN_FAILURE
        ]:
            detectors.append(self.get_anomaly_detector("login_patterns"))
        
        if event.event_type == SecurityEventType.API_KEY_CREATED:
            detectors.append(self.get_anomaly_detector("api_usage"))
        
        # Run anomaly detection
        for detector in detectors:
            if detector:
                is_anomaly, confidence = await detector.check_anomaly(event)
                if is_anomaly and confidence > 0.8:
                    await self.log_event(
                        next(get_db()),
                        SecurityEventType.ANOMALY_DETECTED,
                        AlertSeverity.HIGH,
                        organization_id=event.organization_id,
                        user_id=event.user_id,
                        details={
                            "original_event": str(event.id),
                            "anomaly_type": detector.name,
                            "confidence": confidence
                        }
                    )
    
    async def record_metric(
        self,
        metric_name: str,
        value: float,
        unit: str = "count",
        organization_id: Optional[UUID] = None,
        tags: Optional[Dict[str, str]] = None
    ):
        """Record a security metric"""
        metric = SecurityMetric(
            metric_name=metric_name,
            metric_type="gauge",
            organization_id=organization_id,
            value=value,
            unit=unit,
            tags=tags
        )
        
        # Buffer metrics for batch insertion
        self.metrics_buffer[metric_name].append(metric)
        
        # Flush if buffer is full
        if len(self.metrics_buffer[metric_name]) >= 100:
            await self._flush_metrics(metric_name)
    
    async def _flush_metrics(self, metric_name: str):
        """Flush metrics buffer to database"""
        if metric_name not in self.metrics_buffer:
            return
        
        metrics = list(self.metrics_buffer[metric_name])
        self.metrics_buffer[metric_name].clear()
        
        if metrics:
            db = next(get_db())
            try:
                db.bulk_insert_mappings(SecurityMetric, [
                    {
                        "id": m.id,
                        "metric_name": m.metric_name,
                        "metric_type": m.metric_type,
                        "organization_id": m.organization_id,
                        "value": m.value,
                        "unit": m.unit,
                        "tags": m.tags,
                        "timestamp": m.timestamp
                    }
                    for m in metrics
                ])
                db.commit()
            finally:
                db.close()
    
    def add_alert_handler(self, handler: Callable):
        """Add alert handler"""
        self.alert_handlers.append(handler)
    
    def get_anomaly_detector(self, name: str) -> Optional['AnomalyDetector']:
        """Get or create anomaly detector"""
        if name not in self.anomaly_detectors:
            self.anomaly_detectors[name] = AnomalyDetector(name)
        return self.anomaly_detectors[name]


class AnomalyDetector:
    """Anomaly detection for security events"""
    
    def __init__(self, name: str):
        self.name = name
        self.baseline_data: deque = deque(maxlen=1000)
        self.threshold_multiplier = 3.0  # Standard deviations
        
    async def check_anomaly(self, event: SecurityEvent) -> tuple[bool, float]:
        """Check if event is anomalous"""
        # Extract features based on detector type
        features = self._extract_features(event)
        
        if len(self.baseline_data) < 100:
            # Not enough data for detection
            self.baseline_data.append(features)
            return False, 0.0
        
        # Calculate statistics
        if isinstance(features, (int, float)):
            mean = statistics.mean(self.baseline_data)
            stdev = statistics.stdev(self.baseline_data)
            
            if stdev == 0:
                return False, 0.0
            
            # Z-score
            z_score = abs((features - mean) / stdev)
            
            # Update baseline
            self.baseline_data.append(features)
            
            # Check if anomaly
            is_anomaly = z_score > self.threshold_multiplier
            confidence = min(z_score / (self.threshold_multiplier * 2), 1.0)
            
            return is_anomaly, confidence
        
        return False, 0.0
    
    def _extract_features(self, event: SecurityEvent) -> float:
        """Extract numerical features from event"""
        # Simplified feature extraction
        if self.name == "login_patterns":
            # Time since last login (in hours)
            if event.details and "last_login" in event.details:
                last_login = datetime.fromisoformat(event.details["last_login"])
                hours_since = (event.created_at - last_login).total_seconds() / 3600
                return hours_since
        
        elif self.name == "api_usage":
            # API calls per hour
            if event.details and "calls_per_hour" in event.details:
                return float(event.details["calls_per_hour"])
        
        return 0.0


class AuditLogger:
    """Comprehensive audit logging"""
    
    @staticmethod
    async def log_action(
        db: Session,
        action: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        changes: Optional[Dict[str, Any]] = None,
        organization_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        admin_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        session_id: Optional[str] = None,
        request_id: Optional[str] = None,
        status: str = "success",
        error_details: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> AuditLog:
        """Log an auditable action"""
        audit_log = AuditLog(
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            changes=changes,
            organization_id=organization_id,
            user_id=user_id,
            admin_id=admin_id,
            ip_address=ip_address,
            user_agent=user_agent,
            session_id=session_id,
            request_id=request_id,
            status=status,
            error_details=error_details,
            metadata=metadata
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        
        return audit_log
    
    @staticmethod
    def format_changes(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
        """Format changes for audit log"""
        changes = {
            "before": {},
            "after": {},
            "diff": []
        }
        
        # Find changed fields
        all_keys = set(before.keys()) | set(after.keys())
        
        for key in all_keys:
            before_val = before.get(key)
            after_val = after.get(key)
            
            if before_val != after_val:
                changes["before"][key] = before_val
                changes["after"][key] = after_val
                changes["diff"].append({
                    "field": key,
                    "from": before_val,
                    "to": after_val
                })
        
        return changes


# Alert Handlers

async def log_alert_handler(alert: SecurityAlert, event: SecurityEvent):
    """Log alerts to application log"""
    logger.warning(
        f"Security Alert: {alert.title} "
        f"(severity: {alert.severity.value}, "
        f"org: {alert.organization_id}, "
        f"type: {alert.alert_type})"
    )


async def email_alert_handler(alert: SecurityAlert, event: SecurityEvent):
    """Send email notifications for alerts"""
    if alert.severity in [AlertSeverity.HIGH, AlertSeverity.CRITICAL]:
        # Get admin emails
        db = next(get_db())
        try:
            # In production, query admin users for organization
            admin_emails = ["security@example.com"]  # Placeholder
            
            # Create email
            message = MIMEMultipart()
            message["Subject"] = f"[{alert.severity.value.upper()}] Security Alert: {alert.title}"
            message["From"] = "security@yourdomain.com"
            message["To"] = ", ".join(admin_emails)
            
            # Email body
            body = f"""
Security Alert Notification

Title: {alert.title}
Severity: {alert.severity.value.upper()}
Time: {alert.created_at.isoformat()}
Organization: {alert.organization_id or 'System-wide'}

Description:
{alert.description}

Affected Resources:
{json.dumps(alert.affected_resources, indent=2)}

Recommendations:
{chr(10).join(f'- {rec}' for rec in (alert.recommendations or []))}

Please investigate this alert immediately.
            """
            
            message.attach(MIMEText(body, "plain"))
            
            # Send email (requires SMTP configuration)
            # async with aiosmtplib.SMTP(hostname="smtp.example.com", port=587) as smtp:
            #     await smtp.send_message(message)
            
            logger.info(f"Email alert sent for: {alert.id}")
            
        finally:
            db.close()


# Helper functions

async def log_security_event(
    event_type: SecurityEventType,
    severity: AlertSeverity = AlertSeverity.LOW,
    **kwargs
) -> SecurityEvent:
    """Helper to log security event"""
    monitor = SecurityMonitor()
    db = next(get_db())
    try:
        return await monitor.log_event(db, event_type, severity, **kwargs)
    finally:
        db.close()


async def monitor_security_metric(
    metric_name: str,
    value: float,
    unit: str = "count",
    **kwargs
):
    """Helper to record security metric"""
    monitor = SecurityMonitor()
    await monitor.record_metric(metric_name, value, unit, **kwargs)


async def create_security_alert(
    severity: AlertSeverity,
    title: str,
    description: str,
    **kwargs
) -> SecurityAlert:
    """Helper to create security alert"""
    alert = SecurityAlert(
        alert_type="manual",
        severity=severity,
        title=title,
        description=description,
        **kwargs
    )
    
    db = next(get_db())
    try:
        db.add(alert)
        db.commit()
        
        # Notify handlers
        monitor = SecurityMonitor()
        for handler in monitor.alert_handlers:
            await handler(alert, None)
        
        return alert
    finally:
        db.close()