"""
Compliance Management for GDPR, SOC2, and HIPAA

Features:
- GDPR data handling and privacy controls
- SOC2 security controls implementation
- HIPAA compliance for healthcare data
- Data classification and encryption
- Compliance reporting and auditing
"""

import json
import hashlib
from typing import Dict, Optional, List, Any, Set
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID, uuid4
import logging
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64

from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Integer, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.orm import Session, relationship
from pydantic import BaseModel, EmailStr

from ..core import Base, get_db, settings
from ..models import User, Organization

logger = logging.getLogger(__name__)


class DataClassification(str, Enum):
    """Data classification levels"""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"
    PII = "pii"
    PHI = "phi"  # Protected Health Information
    PCI = "pci"  # Payment Card Information


class ComplianceFramework(str, Enum):
    """Supported compliance frameworks"""
    GDPR = "gdpr"
    SOC2 = "soc2"
    HIPAA = "hipaa"
    PCI_DSS = "pci_dss"
    ISO_27001 = "iso_27001"


class ConsentType(str, Enum):
    """Types of consent for GDPR"""
    MARKETING = "marketing"
    ANALYTICS = "analytics"
    COOKIES = "cookies"
    DATA_PROCESSING = "data_processing"
    THIRD_PARTY_SHARING = "third_party_sharing"


class DataSubjectRequest(Base):
    """GDPR data subject requests"""
    __tablename__ = "data_subject_requests"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    request_type = Column(String(50), nullable=False)  # access, rectification, erasure, portability
    subject_id = Column(PGUUID(as_uuid=True), ForeignKey('users.id'))
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'))
    status = Column(String(20), default="pending")  # pending, processing, completed, rejected
    requested_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    data_provided = Column(Text, nullable=True)  # Encrypted data for access requests
    rejection_reason = Column(Text, nullable=True)
    processed_by = Column(PGUUID(as_uuid=True), ForeignKey('admin_users.id'), nullable=True)


class UserConsent(Base):
    """User consent records for GDPR"""
    __tablename__ = "user_consents"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(PGUUID(as_uuid=True), ForeignKey('users.id'))
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'))
    consent_type = Column(SQLEnum(ConsentType), nullable=False)
    granted = Column(Boolean, default=False)
    granted_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    consent_text = Column(Text)  # The exact text shown to user
    version = Column(String(20))  # Version of consent text


class DataRetentionPolicy(Base):
    """Data retention policies"""
    __tablename__ = "data_retention_policies"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'))
    data_type = Column(String(100), nullable=False)
    classification = Column(SQLEnum(DataClassification), nullable=False)
    retention_days = Column(Integer, nullable=False)
    deletion_method = Column(String(50))  # soft_delete, hard_delete, anonymize
    legal_basis = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ComplianceAudit(Base):
    """Compliance audit records"""
    __tablename__ = "compliance_audits"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id = Column(PGUUID(as_uuid=True), ForeignKey('organizations.id'))
    framework = Column(SQLEnum(ComplianceFramework), nullable=False)
    audit_type = Column(String(50))  # internal, external, automated
    auditor = Column(String(200))
    audit_date = Column(DateTime, default=datetime.utcnow)
    findings = Column(JSONB)
    compliance_score = Column(Integer)  # 0-100
    non_conformities = Column(JSONB)
    recommendations = Column(JSONB)
    next_audit_date = Column(DateTime)


class EncryptedField(Base):
    """Track encrypted fields for compliance"""
    __tablename__ = "encrypted_fields"
    
    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    table_name = Column(String(100), nullable=False)
    field_name = Column(String(100), nullable=False)
    classification = Column(SQLEnum(DataClassification), nullable=False)
    encryption_method = Column(String(50))  # AES-256, RSA, etc.
    key_id = Column(String(100))  # Reference to key in KMS
    created_at = Column(DateTime, default=datetime.utcnow)


class GDPRHandler:
    """GDPR compliance handler"""
    
    def __init__(self):
        self.encryption_key = self._get_encryption_key()
    
    def _get_encryption_key(self) -> bytes:
        """Get or generate encryption key"""
        # In production, use a proper KMS
        password = settings.secret_key.encode()
        salt = b'gdpr_salt_v1'  # Should be stored securely
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password))
        return key
    
    async def handle_data_request(
        self,
        db: Session,
        request_type: str,
        user_id: UUID,
        organization_id: UUID
    ) -> DataSubjectRequest:
        """Handle GDPR data subject request"""
        request = DataSubjectRequest(
            request_type=request_type,
            subject_id=user_id,
            organization_id=organization_id
        )
        
        db.add(request)
        db.commit()
        db.refresh(request)
        
        # Process request based on type
        if request_type == "access":
            await self._handle_access_request(db, request)
        elif request_type == "erasure":
            await self._handle_erasure_request(db, request)
        elif request_type == "rectification":
            await self._handle_rectification_request(db, request)
        elif request_type == "portability":
            await self._handle_portability_request(db, request)
        
        return request
    
    async def _handle_access_request(
        self,
        db: Session,
        request: DataSubjectRequest
    ):
        """Handle data access request"""
        # Collect all user data
        user_data = {}
        
        # Get user profile
        user = db.query(User).filter(User.id == request.subject_id).first()
        if user:
            user_data["profile"] = {
                "id": str(user.id),
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "created_at": user.created_at.isoformat(),
                "is_active": user.is_active
            }
        
        # Get consent records
        consents = db.query(UserConsent).filter(
            UserConsent.user_id == request.subject_id
        ).all()
        
        user_data["consents"] = [
            {
                "type": consent.consent_type.value,
                "granted": consent.granted,
                "granted_at": consent.granted_at.isoformat() if consent.granted_at else None,
                "revoked_at": consent.revoked_at.isoformat() if consent.revoked_at else None
            }
            for consent in consents
        ]
        
        # Get audit logs
        from .monitoring import AuditLog
        audit_logs = db.query(AuditLog).filter(
            AuditLog.user_id == request.subject_id
        ).limit(1000).all()
        
        user_data["activity_logs"] = [
            {
                "action": log.action,
                "timestamp": log.created_at.isoformat(),
                "ip_address": log.ip_address
            }
            for log in audit_logs
        ]
        
        # Encrypt the data
        f = Fernet(self.encryption_key)
        encrypted_data = f.encrypt(json.dumps(user_data).encode())
        
        # Update request
        request.data_provided = base64.b64encode(encrypted_data).decode()
        request.status = "completed"
        request.completed_at = datetime.utcnow()
        db.commit()
    
    async def _handle_erasure_request(
        self,
        db: Session,
        request: DataSubjectRequest
    ):
        """Handle right to erasure (right to be forgotten)"""
        # Check if we can legally delete the data
        can_delete, reason = await self._check_erasure_eligibility(db, request.subject_id)
        
        if not can_delete:
            request.status = "rejected"
            request.rejection_reason = reason
            request.completed_at = datetime.utcnow()
            db.commit()
            return
        
        # Anonymize user data instead of hard delete
        user = db.query(User).filter(User.id == request.subject_id).first()
        if user:
            # Anonymize personal data
            user.email = f"deleted_{user.id}@anonymized.local"
            user.first_name = "DELETED"
            user.last_name = "USER"
            user.is_active = False
            
            # Remove from other tables
            db.query(UserConsent).filter(
                UserConsent.user_id == request.subject_id
            ).delete()
            
            db.commit()
        
        request.status = "completed"
        request.completed_at = datetime.utcnow()
        db.commit()
    
    async def _check_erasure_eligibility(
        self,
        db: Session,
        user_id: UUID
    ) -> tuple[bool, Optional[str]]:
        """Check if user data can be erased"""
        # Check for legal obligations to retain data
        # In production, implement actual business logic
        
        # Example: Check if user has active contracts
        # active_contracts = db.query(Contract).filter(
        #     Contract.user_id == user_id,
        #     Contract.status == "active"
        # ).count()
        
        # if active_contracts > 0:
        #     return False, "Cannot delete data due to active contracts"
        
        return True, None
    
    async def _handle_rectification_request(
        self,
        db: Session,
        request: DataSubjectRequest
    ):
        """Handle data rectification request"""
        # In production, this would involve a workflow for data correction
        request.status = "processing"
        db.commit()
    
    async def _handle_portability_request(
        self,
        db: Session,
        request: DataSubjectRequest
    ):
        """Handle data portability request"""
        # Similar to access request but in machine-readable format
        await self._handle_access_request(db, request)
    
    async def record_consent(
        self,
        db: Session,
        user_id: UUID,
        organization_id: UUID,
        consent_type: ConsentType,
        granted: bool,
        consent_text: str,
        version: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> UserConsent:
        """Record user consent"""
        # Check for existing consent
        existing = db.query(UserConsent).filter(
            UserConsent.user_id == user_id,
            UserConsent.organization_id == organization_id,
            UserConsent.consent_type == consent_type
        ).first()
        
        if existing:
            # Update existing consent
            existing.granted = granted
            if granted:
                existing.granted_at = datetime.utcnow()
                existing.revoked_at = None
            else:
                existing.revoked_at = datetime.utcnow()
            
            existing.ip_address = ip_address
            existing.user_agent = user_agent
            existing.consent_text = consent_text
            existing.version = version
            
            db.commit()
            return existing
        else:
            # Create new consent record
            consent = UserConsent(
                user_id=user_id,
                organization_id=organization_id,
                consent_type=consent_type,
                granted=granted,
                granted_at=datetime.utcnow() if granted else None,
                ip_address=ip_address,
                user_agent=user_agent,
                consent_text=consent_text,
                version=version
            )
            
            db.add(consent)
            db.commit()
            db.refresh(consent)
            
            return consent
    
    def check_consent(
        self,
        db: Session,
        user_id: UUID,
        organization_id: UUID,
        consent_type: ConsentType
    ) -> bool:
        """Check if user has given consent"""
        consent = db.query(UserConsent).filter(
            UserConsent.user_id == user_id,
            UserConsent.organization_id == organization_id,
            UserConsent.consent_type == consent_type,
            UserConsent.granted == True,
            UserConsent.revoked_at == None
        ).first()
        
        return consent is not None


class SOC2Controls:
    """SOC2 compliance controls"""
    
    # Trust Service Criteria
    CRITERIA = {
        "CC1": "Control Environment",
        "CC2": "Communication and Information",
        "CC3": "Risk Assessment",
        "CC4": "Monitoring Activities",
        "CC5": "Control Activities",
        "CC6": "Logical and Physical Access Controls",
        "CC7": "System Operations",
        "CC8": "Change Management",
        "CC9": "Risk Mitigation"
    }
    
    async def assess_controls(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """Assess SOC2 control implementation"""
        assessment = {
            "organization_id": str(organization_id),
            "assessment_date": datetime.utcnow().isoformat(),
            "controls": {}
        }
        
        # CC6: Logical and Physical Access Controls
        cc6_score = await self._assess_access_controls(db, organization_id)
        assessment["controls"]["CC6"] = {
            "name": self.CRITERIA["CC6"],
            "score": cc6_score,
            "findings": self._get_cc6_findings(cc6_score)
        }
        
        # CC7: System Operations
        cc7_score = await self._assess_system_operations(db, organization_id)
        assessment["controls"]["CC7"] = {
            "name": self.CRITERIA["CC7"],
            "score": cc7_score,
            "findings": self._get_cc7_findings(cc7_score)
        }
        
        # Calculate overall score
        scores = [v["score"] for v in assessment["controls"].values()]
        assessment["overall_score"] = sum(scores) // len(scores) if scores else 0
        
        return assessment
    
    async def _assess_access_controls(
        self,
        db: Session,
        organization_id: UUID
    ) -> int:
        """Assess access control implementation"""
        score = 100
        findings = []
        
        # Check password policies
        from ..models import User
        users = db.query(User).filter(
            User.organization_id == organization_id
        ).all()
        
        weak_passwords = 0
        for user in users:
            # In production, check actual password strength
            if len(user.password_hash) < 60:  # Bcrypt hash length
                weak_passwords += 1
        
        if weak_passwords > 0:
            score -= 20
            findings.append("Weak password policy detected")
        
        # Check MFA adoption
        # In production, check actual MFA status
        mfa_enabled_count = 0  # Placeholder
        if users and mfa_enabled_count / len(users) < 0.8:
            score -= 15
            findings.append("Low MFA adoption rate")
        
        # Check access reviews
        # In production, check last access review date
        
        return max(0, score)
    
    def _get_cc6_findings(self, score: int) -> List[str]:
        """Get findings for CC6 controls"""
        findings = []
        
        if score < 100:
            findings.append("Implement stronger password policies")
            findings.append("Increase MFA adoption to >80%")
            findings.append("Conduct regular access reviews")
        
        return findings
    
    async def _assess_system_operations(
        self,
        db: Session,
        organization_id: UUID
    ) -> int:
        """Assess system operations controls"""
        score = 100
        
        # Check monitoring implementation
        from .monitoring import SecurityEvent
        recent_events = db.query(SecurityEvent).filter(
            SecurityEvent.organization_id == organization_id,
            SecurityEvent.created_at > datetime.utcnow() - timedelta(days=30)
        ).count()
        
        if recent_events == 0:
            score -= 30
        
        # Check backup procedures
        # In production, check actual backup status
        
        # Check incident response
        # In production, check incident response metrics
        
        return max(0, score)
    
    def _get_cc7_findings(self, score: int) -> List[str]:
        """Get findings for CC7 controls"""
        findings = []
        
        if score < 100:
            findings.append("Implement comprehensive monitoring")
            findings.append("Establish backup procedures")
            findings.append("Document incident response procedures")
        
        return findings


class HIPAACompliance:
    """HIPAA compliance for healthcare data"""
    
    def __init__(self):
        self.encryption_key = self._get_phi_encryption_key()
    
    def _get_phi_encryption_key(self) -> bytes:
        """Get PHI-specific encryption key"""
        # In production, use a proper KMS with key rotation
        password = (settings.secret_key + "_phi").encode()
        salt = b'hipaa_salt_v1'
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password))
        return key
    
    def encrypt_phi(self, data: str) -> str:
        """Encrypt Protected Health Information"""
        f = Fernet(self.encryption_key)
        encrypted = f.encrypt(data.encode())
        return base64.b64encode(encrypted).decode()
    
    def decrypt_phi(self, encrypted_data: str) -> str:
        """Decrypt Protected Health Information"""
        f = Fernet(self.encryption_key)
        encrypted_bytes = base64.b64decode(encrypted_data)
        decrypted = f.decrypt(encrypted_bytes)
        return decrypted.decode()
    
    async def audit_phi_access(
        self,
        db: Session,
        user_id: UUID,
        patient_id: str,
        action: str,
        reason: str
    ):
        """Audit PHI access for HIPAA compliance"""
        from .monitoring import AuditLogger
        
        await AuditLogger.log_action(
            db,
            action=f"phi_access:{action}",
            resource_type="patient_record",
            resource_id=patient_id,
            user_id=user_id,
            metadata={
                "access_reason": reason,
                "hipaa_audit": True,
                "timestamp": datetime.utcnow().isoformat()
            }
        )
    
    def validate_minimum_necessary(
        self,
        user_role: str,
        requested_fields: List[str]
    ) -> tuple[bool, List[str]]:
        """Validate minimum necessary PHI access"""
        # Define allowed fields per role
        role_permissions = {
            "physician": ["*"],  # Full access
            "nurse": ["vitals", "medications", "allergies", "notes"],
            "billing": ["insurance", "billing_codes", "charges"],
            "reception": ["name", "contact", "appointments"]
        }
        
        allowed_fields = role_permissions.get(user_role, [])
        
        if "*" in allowed_fields:
            return True, requested_fields
        
        # Filter to allowed fields only
        permitted = [f for f in requested_fields if f in allowed_fields]
        denied = [f for f in requested_fields if f not in allowed_fields]
        
        if denied:
            logger.warning(
                f"HIPAA: Access denied to fields {denied} for role {user_role}"
            )
        
        return len(denied) == 0, permitted


class ComplianceManager:
    """Main compliance management system"""
    
    def __init__(self):
        self.gdpr_handler = GDPRHandler()
        self.soc2_controls = SOC2Controls()
        self.hipaa_compliance = HIPAACompliance()
    
    async def create_retention_policy(
        self,
        db: Session,
        organization_id: UUID,
        data_type: str,
        classification: DataClassification,
        retention_days: int,
        deletion_method: str = "anonymize",
        legal_basis: Optional[str] = None
    ) -> DataRetentionPolicy:
        """Create data retention policy"""
        policy = DataRetentionPolicy(
            organization_id=organization_id,
            data_type=data_type,
            classification=classification,
            retention_days=retention_days,
            deletion_method=deletion_method,
            legal_basis=legal_basis
        )
        
        db.add(policy)
        db.commit()
        db.refresh(policy)
        
        return policy
    
    async def apply_retention_policies(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, int]:
        """Apply data retention policies"""
        policies = db.query(DataRetentionPolicy).filter(
            DataRetentionPolicy.organization_id == organization_id
        ).all()
        
        results = {}
        
        for policy in policies:
            cutoff_date = datetime.utcnow() - timedelta(days=policy.retention_days)
            
            # Apply policy based on data type
            if policy.data_type == "audit_logs":
                from .monitoring import AuditLog
                
                if policy.deletion_method == "hard_delete":
                    count = db.query(AuditLog).filter(
                        AuditLog.organization_id == organization_id,
                        AuditLog.created_at < cutoff_date
                    ).delete()
                else:
                    # Anonymize instead
                    logs = db.query(AuditLog).filter(
                        AuditLog.organization_id == organization_id,
                        AuditLog.created_at < cutoff_date
                    ).all()
                    
                    for log in logs:
                        log.ip_address = "0.0.0.0"
                        log.user_agent = "anonymized"
                        if log.metadata:
                            log.metadata = {"anonymized": True}
                    
                    count = len(logs)
                
                results[policy.data_type] = count
        
        db.commit()
        return results
    
    async def generate_compliance_report(
        self,
        db: Session,
        organization_id: UUID,
        framework: ComplianceFramework
    ) -> Dict[str, Any]:
        """Generate compliance report"""
        report = {
            "organization_id": str(organization_id),
            "framework": framework.value,
            "generated_at": datetime.utcnow().isoformat(),
            "sections": {}
        }
        
        if framework == ComplianceFramework.GDPR:
            report["sections"]["data_requests"] = await self._gdpr_data_requests_report(
                db, organization_id
            )
            report["sections"]["consent"] = await self._gdpr_consent_report(
                db, organization_id
            )
            report["sections"]["retention"] = await self._gdpr_retention_report(
                db, organization_id
            )
        
        elif framework == ComplianceFramework.SOC2:
            assessment = await self.soc2_controls.assess_controls(db, organization_id)
            report["sections"]["controls"] = assessment["controls"]
            report["overall_score"] = assessment["overall_score"]
        
        elif framework == ComplianceFramework.HIPAA:
            report["sections"]["phi_access"] = await self._hipaa_access_report(
                db, organization_id
            )
            report["sections"]["encryption"] = await self._hipaa_encryption_report(
                db, organization_id
            )
        
        # Save audit record
        audit = ComplianceAudit(
            organization_id=organization_id,
            framework=framework,
            audit_type="automated",
            auditor="system",
            findings=report["sections"],
            compliance_score=report.get("overall_score", 0)
        )
        
        db.add(audit)
        db.commit()
        
        return report
    
    async def _gdpr_data_requests_report(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """Generate GDPR data requests report"""
        requests = db.query(DataSubjectRequest).filter(
            DataSubjectRequest.organization_id == organization_id,
            DataSubjectRequest.requested_at > datetime.utcnow() - timedelta(days=30)
        ).all()
        
        return {
            "total_requests": len(requests),
            "by_type": {
                "access": len([r for r in requests if r.request_type == "access"]),
                "erasure": len([r for r in requests if r.request_type == "erasure"]),
                "rectification": len([r for r in requests if r.request_type == "rectification"]),
                "portability": len([r for r in requests if r.request_type == "portability"])
            },
            "average_completion_time": self._calculate_avg_completion_time(requests),
            "pending_requests": len([r for r in requests if r.status == "pending"])
        }
    
    def _calculate_avg_completion_time(
        self,
        requests: List[DataSubjectRequest]
    ) -> float:
        """Calculate average request completion time"""
        completed = [
            r for r in requests
            if r.status == "completed" and r.completed_at
        ]
        
        if not completed:
            return 0.0
        
        total_hours = sum(
            (r.completed_at - r.requested_at).total_seconds() / 3600
            for r in completed
        )
        
        return round(total_hours / len(completed), 2)
    
    async def _gdpr_consent_report(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """Generate GDPR consent report"""
        consents = db.query(UserConsent).filter(
            UserConsent.organization_id == organization_id
        ).all()
        
        active_consents = [c for c in consents if c.granted and not c.revoked_at]
        
        return {
            "total_users_with_consent": len(set(c.user_id for c in active_consents)),
            "by_type": {
                consent_type.value: len([
                    c for c in active_consents
                    if c.consent_type == consent_type
                ])
                for consent_type in ConsentType
            },
            "consent_rate": len(active_consents) / len(consents) if consents else 0
        }
    
    async def _gdpr_retention_report(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """Generate GDPR retention report"""
        policies = db.query(DataRetentionPolicy).filter(
            DataRetentionPolicy.organization_id == organization_id
        ).all()
        
        return {
            "total_policies": len(policies),
            "by_classification": {
                classification.value: len([
                    p for p in policies
                    if p.classification == classification
                ])
                for classification in DataClassification
            },
            "average_retention_days": sum(p.retention_days for p in policies) / len(policies) if policies else 0
        }
    
    async def _hipaa_access_report(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """Generate HIPAA PHI access report"""
        from .monitoring import AuditLog
        
        phi_accesses = db.query(AuditLog).filter(
            AuditLog.organization_id == organization_id,
            AuditLog.action.like("phi_access:%"),
            AuditLog.created_at > datetime.utcnow() - timedelta(days=30)
        ).all()
        
        return {
            "total_accesses": len(phi_accesses),
            "unique_users": len(set(a.user_id for a in phi_accesses if a.user_id)),
            "by_action": {
                "view": len([a for a in phi_accesses if "view" in a.action]),
                "update": len([a for a in phi_accesses if "update" in a.action]),
                "create": len([a for a in phi_accesses if "create" in a.action])
            }
        }
    
    async def _hipaa_encryption_report(
        self,
        db: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """Generate HIPAA encryption report"""
        encrypted_fields = db.query(EncryptedField).filter(
            EncryptedField.classification == DataClassification.PHI
        ).all()
        
        return {
            "total_encrypted_fields": len(encrypted_fields),
            "by_table": {
                table: len([f for f in encrypted_fields if f.table_name == table])
                for table in set(f.table_name for f in encrypted_fields)
            },
            "encryption_methods": list(set(f.encryption_method for f in encrypted_fields))
        }


# Helper functions

def encrypt_pii(data: str, classification: DataClassification = DataClassification.PII) -> str:
    """Encrypt PII data"""
    if classification in [DataClassification.PII, DataClassification.RESTRICTED]:
        gdpr = GDPRHandler()
        f = Fernet(gdpr.encryption_key)
        return base64.b64encode(f.encrypt(data.encode())).decode()
    elif classification == DataClassification.PHI:
        hipaa = HIPAACompliance()
        return hipaa.encrypt_phi(data)
    
    return data  # No encryption for public/internal data


async def audit_data_access(
    user_id: UUID,
    resource_type: str,
    resource_id: str,
    action: str,
    classification: DataClassification
):
    """Audit data access for compliance"""
    from .monitoring import AuditLogger
    
    db = next(get_db())
    try:
        await AuditLogger.log_action(
            db,
            action=f"data_access:{action}",
            resource_type=resource_type,
            resource_id=resource_id,
            user_id=user_id,
            metadata={
                "classification": classification.value,
                "compliance_audit": True
            }
        )
    finally:
        db.close()


async def generate_compliance_report(
    organization_id: UUID,
    framework: ComplianceFramework
) -> Dict[str, Any]:
    """Generate compliance report"""
    manager = ComplianceManager()
    db = next(get_db())
    try:
        return await manager.generate_compliance_report(db, organization_id, framework)
    finally:
        db.close()