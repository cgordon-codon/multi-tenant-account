"""
Comprehensive audit logging system for security and compliance.

This module provides:
- Security event logging
- Data access auditing  
- Change tracking
- Compliance reporting
- Audit log retention
"""

from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from enum import Enum
import json
import logging
import hashlib
from dataclasses import dataclass, asdict

from sqlalchemy import Column, String, DateTime, JSON, Boolean, Integer, Index, text
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import Session
from redis import Redis

from ..core import Base, get_db
from ..models import User, Organization
from .encryption import DataEncryptor, CryptoUtils

logger = logging.getLogger(__name__)


class AuditEventType(str, Enum):
    """Types of audit events."""
    
    # Authentication events
    LOGIN_SUCCESS = "auth.login_success"
    LOGIN_FAILED = "auth.login_failed"
    LOGOUT = "auth.logout"
    PASSWORD_CHANGED = "auth.password_changed"
    MFA_ENABLED = "auth.mfa_enabled"
    MFA_DISABLED = "auth.mfa_disabled"
    
    # Authorization events
    ACCESS_GRANTED = "authz.access_granted"
    ACCESS_DENIED = "authz.access_denied"
    PERMISSION_CHANGED = "authz.permission_changed"
    ROLE_ASSIGNED = "authz.role_assigned"
    ROLE_REMOVED = "authz.role_removed"
    
    # Data events
    DATA_CREATED = "data.created"
    DATA_READ = "data.read"
    DATA_UPDATED = "data.updated"
    DATA_DELETED = "data.deleted"
    DATA_EXPORTED = "data.exported"
    DATA_IMPORTED = "data.imported"
    
    # Security events
    SECURITY_ALERT = "security.alert"
    SUSPICIOUS_ACTIVITY = "security.suspicious"
    POLICY_VIOLATION = "security.violation"
    ENCRYPTION_KEY_ROTATED = "security.key_rotated"
    
    # Administrative events
    USER_CREATED = "admin.user_created"
    USER_UPDATED = "admin.user_updated"
    USER_DELETED = "admin.user_deleted"
    TENANT_CREATED = "admin.tenant_created"
    TENANT_UPDATED = "admin.tenant_updated"
    TENANT_DELETED = "admin.tenant_deleted"
    
    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    CONFIG_CHANGED = "system.config_changed"
    BACKUP_COMPLETED = "system.backup_completed"
    
    # Compliance events
    GDPR_DATA_REQUEST = "compliance.gdpr_request"
    GDPR_DATA_DELETION = "compliance.gdpr_deletion"
    AUDIT_LOG_ACCESSED = "compliance.audit_accessed"
    COMPLIANCE_REPORT_GENERATED = "compliance.report_generated"


class AuditSeverity(str, Enum):
    """Severity levels for audit events."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditContext:
    """Context information for audit events."""
    user_id: Optional[UUID] = None
    organization_id: Optional[UUID] = None
    session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_id: Optional[str] = None
    correlation_id: Optional[str] = None


class AuditLog(Base):
    """Audit log database model."""
    
    __tablename__ = "audit_logs"
    
    # Primary key
    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Event information
    event_type = Column(String(100), nullable=False, index=True)
    severity = Column(String(20), nullable=False, default="info")
    timestamp = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow, index=True)
    
    # Actor information
    user_id = Column(PostgresUUID(as_uuid=True), nullable=True, index=True)
    organization_id = Column(PostgresUUID(as_uuid=True), nullable=True, index=True)
    admin_user_id = Column(PostgresUUID(as_uuid=True), nullable=True)
    
    # Context information
    session_id = Column(String(255), nullable=True)
    ip_address = Column(String(45), nullable=True)  # Supports IPv6
    user_agent = Column(String(500), nullable=True)
    request_id = Column(String(100), nullable=True)
    correlation_id = Column(String(100), nullable=True)
    
    # Event details
    resource_type = Column(String(100), nullable=True)
    resource_id = Column(String(100), nullable=True)
    action = Column(String(100), nullable=True)
    result = Column(String(50), nullable=True)  # success, failure, error
    
    # Additional data
    details = Column(JSON, nullable=True)
    error_message = Column(String(500), nullable=True)
    
    # Audit trail integrity
    checksum = Column(String(64), nullable=False)  # SHA-256 hash
    previous_checksum = Column(String(64), nullable=True)  # Chain integrity
    
    # Compliance flags
    contains_pii = Column(Boolean, default=False)
    retention_until = Column(DateTime(timezone=True), nullable=True)
    
    # Indexes for performance
    __table_args__ = (
        Index("idx_audit_org_timestamp", "organization_id", "timestamp"),
        Index("idx_audit_user_timestamp", "user_id", "timestamp"),
        Index("idx_audit_event_type_timestamp", "event_type", "timestamp"),
        Index("idx_audit_resource", "resource_type", "resource_id"),
        Index("idx_audit_retention", "retention_until"),
    )


class AuditLogger:
    """Main audit logging service."""
    
    def __init__(
        self,
        db: Session,
        redis_client: Optional[Redis] = None,
        encryptor: Optional[DataEncryptor] = None
    ):
        self.db = db
        self.redis = redis_client
        self.encryptor = encryptor or DataEncryptor()
        self.buffer = []
        self.buffer_size = 100
        self.last_checksum = None
    
    def log(
        self,
        event_type: Union[AuditEventType, str],
        context: AuditContext,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action: Optional[str] = None,
        result: str = "success",
        details: Optional[Dict[str, Any]] = None,
        severity: AuditSeverity = AuditSeverity.INFO,
        error_message: Optional[str] = None
    ) -> AuditLog:
        """Log an audit event."""
        # Create audit log entry
        audit_log = AuditLog(
            event_type=event_type.value if isinstance(event_type, Enum) else event_type,
            severity=severity.value,
            timestamp=datetime.utcnow(),
            user_id=context.user_id,
            organization_id=context.organization_id,
            session_id=context.session_id,
            ip_address=self._anonymize_ip(context.ip_address),
            user_agent=context.user_agent,
            request_id=context.request_id,
            correlation_id=context.correlation_id or str(uuid4()),
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            result=result,
            details=self._sanitize_details(details),
            error_message=error_message,
            contains_pii=self._check_pii(details),
            retention_until=self._calculate_retention(event_type)
        )
        
        # Calculate checksum for integrity
        audit_log.checksum = self._calculate_checksum(audit_log)
        audit_log.previous_checksum = self.last_checksum
        self.last_checksum = audit_log.checksum
        
        # Add to buffer
        self.buffer.append(audit_log)
        
        # Flush if buffer is full
        if len(self.buffer) >= self.buffer_size:
            self.flush()
        
        # Real-time alerting for critical events
        if severity in [AuditSeverity.ERROR, AuditSeverity.CRITICAL]:
            self._send_alert(audit_log)
        
        return audit_log
    
    def flush(self):
        """Flush buffered audit logs to database."""
        if not self.buffer:
            return
        
        try:
            self.db.bulk_save_objects(self.buffer)
            self.db.commit()
            
            # Update Redis with latest events for real-time monitoring
            if self.redis:
                for log in self.buffer:
                    self._update_redis_stats(log)
            
            self.buffer.clear()
            
        except Exception as e:
            logger.error(f"Failed to flush audit logs: {e}")
            self.db.rollback()
    
    def query_logs(
        self,
        filters: Dict[str, Any],
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[AuditLog]:
        """Query audit logs with filters."""
        query = self.db.query(AuditLog)
        
        # Apply filters
        if filters.get("organization_id"):
            query = query.filter(AuditLog.organization_id == filters["organization_id"])
        
        if filters.get("user_id"):
            query = query.filter(AuditLog.user_id == filters["user_id"])
        
        if filters.get("event_type"):
            query = query.filter(AuditLog.event_type == filters["event_type"])
        
        if filters.get("severity"):
            query = query.filter(AuditLog.severity == filters["severity"])
        
        if filters.get("resource_type"):
            query = query.filter(AuditLog.resource_type == filters["resource_type"])
        
        if filters.get("resource_id"):
            query = query.filter(AuditLog.resource_id == filters["resource_id"])
        
        # Date range
        if start_date:
            query = query.filter(AuditLog.timestamp >= start_date)
        
        if end_date:
            query = query.filter(AuditLog.timestamp <= end_date)
        
        # Order and pagination
        query = query.order_by(AuditLog.timestamp.desc())
        query = query.limit(limit).offset(offset)
        
        return query.all()
    
    def generate_compliance_report(
        self,
        organization_id: UUID,
        report_type: str,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Generate compliance report from audit logs."""
        report = {
            "organization_id": str(organization_id),
            "report_type": report_type,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "generated_at": datetime.utcnow().isoformat(),
            "summary": {},
            "details": []
        }
        
        if report_type == "gdpr":
            report["summary"] = self._generate_gdpr_summary(
                organization_id, start_date, end_date
            )
        elif report_type == "soc2":
            report["summary"] = self._generate_soc2_summary(
                organization_id, start_date, end_date
            )
        elif report_type == "security":
            report["summary"] = self._generate_security_summary(
                organization_id, start_date, end_date
            )
        
        # Log report generation
        self.log(
            AuditEventType.COMPLIANCE_REPORT_GENERATED,
            AuditContext(organization_id=organization_id),
            details={
                "report_type": report_type,
                "date_range": f"{start_date} to {end_date}"
            }
        )
        
        return report
    
    def verify_integrity(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Verify audit log integrity using checksums."""
        query = self.db.query(AuditLog).order_by(AuditLog.timestamp)
        
        if start_date:
            query = query.filter(AuditLog.timestamp >= start_date)
        if end_date:
            query = query.filter(AuditLog.timestamp <= end_date)
        
        logs = query.all()
        
        integrity_results = {
            "total_logs": len(logs),
            "valid_logs": 0,
            "invalid_logs": 0,
            "broken_chains": [],
            "invalid_checksums": []
        }
        
        previous_checksum = None
        
        for log in logs:
            # Verify checksum
            calculated_checksum = self._calculate_checksum(log)
            if calculated_checksum != log.checksum:
                integrity_results["invalid_checksums"].append({
                    "log_id": str(log.id),
                    "timestamp": log.timestamp.isoformat(),
                    "expected": log.checksum,
                    "calculated": calculated_checksum
                })
                integrity_results["invalid_logs"] += 1
            else:
                integrity_results["valid_logs"] += 1
            
            # Verify chain
            if previous_checksum and log.previous_checksum != previous_checksum:
                integrity_results["broken_chains"].append({
                    "log_id": str(log.id),
                    "timestamp": log.timestamp.isoformat(),
                    "expected_previous": previous_checksum,
                    "actual_previous": log.previous_checksum
                })
            
            previous_checksum = log.checksum
        
        integrity_results["integrity_valid"] = (
            integrity_results["invalid_logs"] == 0 and
            len(integrity_results["broken_chains"]) == 0
        )
        
        return integrity_results
    
    def _calculate_checksum(self, log: AuditLog) -> str:
        """Calculate checksum for audit log entry."""
        # Create a consistent string representation
        data = {
            "event_type": log.event_type,
            "timestamp": log.timestamp.isoformat(),
            "user_id": str(log.user_id) if log.user_id else None,
            "organization_id": str(log.organization_id) if log.organization_id else None,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "action": log.action,
            "result": log.result,
            "details": json.dumps(log.details, sort_keys=True) if log.details else None
        }
        
        # Create hash
        data_str = json.dumps(data, sort_keys=True)
        return hashlib.sha256(data_str.encode()).hexdigest()
    
    def _anonymize_ip(self, ip: Optional[str]) -> Optional[str]:
        """Anonymize IP address for privacy."""
        if not ip:
            return None
        
        return CryptoUtils.anonymize_ip(ip)
    
    def _sanitize_details(self, details: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Sanitize sensitive information from details."""
        if not details:
            return None
        
        sanitized = details.copy()
        
        # Remove sensitive fields
        sensitive_fields = ["password", "secret", "token", "key", "credit_card"]
        for field in sensitive_fields:
            if field in sanitized:
                sanitized[field] = "[REDACTED]"
        
        # Mask email addresses
        for key, value in sanitized.items():
            if isinstance(value, str) and "@" in value:
                sanitized[key] = CryptoUtils.anonymize_email(value)
        
        return sanitized
    
    def _check_pii(self, details: Optional[Dict[str, Any]]) -> bool:
        """Check if details contain PII."""
        if not details:
            return False
        
        pii_indicators = [
            "email", "phone", "ssn", "address", "date_of_birth",
            "credit_card", "bank_account", "passport", "driver_license"
        ]
        
        return any(indicator in str(details).lower() for indicator in pii_indicators)
    
    def _calculate_retention(self, event_type: Union[AuditEventType, str]) -> datetime:
        """Calculate retention date based on event type."""
        # Default retention periods
        retention_periods = {
            "auth": timedelta(days=90),
            "data": timedelta(days=365),
            "security": timedelta(days=730),  # 2 years
            "compliance": timedelta(days=2555),  # 7 years
            "admin": timedelta(days=365),
            "system": timedelta(days=180)
        }
        
        # Get category from event type
        event_str = event_type.value if isinstance(event_type, Enum) else event_type
        category = event_str.split(".")[0]
        
        retention_period = retention_periods.get(category, timedelta(days=365))
        return datetime.utcnow() + retention_period
    
    def _update_redis_stats(self, log: AuditLog):
        """Update Redis with real-time statistics."""
        if not self.redis:
            return
        
        # Update counters
        pipe = self.redis.pipeline()
        
        # Event type counter
        pipe.hincrby(
            f"audit:stats:{log.event_type}",
            datetime.utcnow().strftime("%Y-%m-%d"),
            1
        )
        
        # Organization counter
        if log.organization_id:
            pipe.hincrby(
                f"audit:org:{log.organization_id}",
                log.event_type,
                1
            )
        
        # Recent events list
        pipe.lpush(
            "audit:recent",
            json.dumps({
                "id": str(log.id),
                "event_type": log.event_type,
                "timestamp": log.timestamp.isoformat(),
                "organization_id": str(log.organization_id) if log.organization_id else None
            })
        )
        pipe.ltrim("audit:recent", 0, 99)  # Keep last 100
        
        pipe.execute()
    
    def _send_alert(self, log: AuditLog):
        """Send alert for critical events."""
        # TODO: Implement alerting (email, webhook, etc.)
        logger.warning(f"Critical audit event: {log.event_type} - {log.error_message}")
    
    def _generate_gdpr_summary(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Generate GDPR compliance summary."""
        # Query relevant events
        gdpr_events = self.query_logs(
            {"organization_id": organization_id},
            start_date,
            end_date
        )
        
        summary = {
            "data_access_requests": 0,
            "data_deletion_requests": 0,
            "data_exports": 0,
            "consent_updates": 0,
            "data_breaches": 0
        }
        
        for event in gdpr_events:
            if event.event_type == AuditEventType.GDPR_DATA_REQUEST:
                summary["data_access_requests"] += 1
            elif event.event_type == AuditEventType.GDPR_DATA_DELETION:
                summary["data_deletion_requests"] += 1
            elif event.event_type == AuditEventType.DATA_EXPORTED:
                summary["data_exports"] += 1
        
        return summary
    
    def _generate_soc2_summary(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Generate SOC2 compliance summary."""
        # Implementation for SOC2 reporting
        return {
            "access_controls": {},
            "change_management": {},
            "incident_response": {},
            "monitoring": {}
        }
    
    def _generate_security_summary(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Generate security summary."""
        security_events = self.query_logs(
            {
                "organization_id": organization_id,
                "severity": AuditSeverity.WARNING.value
            },
            start_date,
            end_date
        )
        
        return {
            "total_security_events": len(security_events),
            "failed_logins": sum(1 for e in security_events if e.event_type == AuditEventType.LOGIN_FAILED),
            "access_denied": sum(1 for e in security_events if e.event_type == AuditEventType.ACCESS_DENIED),
            "policy_violations": sum(1 for e in security_events if e.event_type == AuditEventType.POLICY_VIOLATION)
        }


# Utility functions

def log_audit_event(
    event_type: AuditEventType,
    user: Optional[User] = None,
    organization: Optional[Organization] = None,
    details: Optional[Dict[str, Any]] = None,
    **kwargs
):
    """Convenience function to log audit event."""
    db = next(get_db())
    audit_logger = AuditLogger(db)
    
    context = AuditContext(
        user_id=user.id if user else None,
        organization_id=organization.id if organization else None,
        **kwargs
    )
    
    audit_logger.log(event_type, context, details=details)
    audit_logger.flush()