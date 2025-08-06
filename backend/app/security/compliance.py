"""
Compliance tools and reporting for GDPR, SOC2, HIPAA, and other standards.

This module provides:
- Compliance policy enforcement
- Data retention management
- Privacy controls
- Compliance reporting
- Regulatory audit support
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from uuid import UUID
from enum import Enum
import json
import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import text, and_, or_
from pydantic import BaseModel, Field

from ..models import User, Organization
from ..core import get_db
from .audit import AuditLogger, AuditEventType, AuditContext
from .encryption import DataEncryptor
from .tenant_isolation import TenantSecurityManager

logger = logging.getLogger(__name__)


class ComplianceStandard(str, Enum):
    """Supported compliance standards."""
    GDPR = "gdpr"
    SOC2 = "soc2"
    HIPAA = "hipaa"
    ISO27001 = "iso27001"
    PCI_DSS = "pci_dss"
    CCPA = "ccpa"


class DataClassification(str, Enum):
    """Data classification levels."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"
    PII = "pii"
    PHI = "phi"  # Protected Health Information
    PCI = "pci"  # Payment Card Information


@dataclass
class DataRetentionPolicy:
    """Data retention policy configuration."""
    data_type: str
    classification: DataClassification
    retention_days: int
    deletion_method: str  # soft_delete, hard_delete, anonymize
    legal_hold: bool = False
    auto_delete: bool = True


@dataclass
class PrivacyRequest:
    """Privacy request from data subject."""
    request_id: UUID
    request_type: str  # access, deletion, portability, correction
    subject_id: UUID
    subject_email: str
    organization_id: UUID
    requested_at: datetime
    status: str  # pending, processing, completed, rejected
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None


class ComplianceManager:
    """Main compliance management service."""
    
    def __init__(
        self,
        db: Session,
        audit_logger: Optional[AuditLogger] = None,
        encryptor: Optional[DataEncryptor] = None
    ):
        self.db = db
        self.audit_logger = audit_logger or AuditLogger(db)
        self.encryptor = encryptor or DataEncryptor()
        self.tenant_manager = TenantSecurityManager(db)
    
    def check_compliance_status(
        self,
        organization_id: UUID,
        standard: ComplianceStandard
    ) -> Dict[str, Any]:
        """Check organization's compliance status for a standard."""
        status = {
            "organization_id": str(organization_id),
            "standard": standard.value,
            "checked_at": datetime.utcnow().isoformat(),
            "compliant": True,
            "issues": [],
            "recommendations": []
        }
        
        if standard == ComplianceStandard.GDPR:
            status.update(self._check_gdpr_compliance(organization_id))
        elif standard == ComplianceStandard.SOC2:
            status.update(self._check_soc2_compliance(organization_id))
        elif standard == ComplianceStandard.HIPAA:
            status.update(self._check_hipaa_compliance(organization_id))
        elif standard == ComplianceStandard.PCI_DSS:
            status.update(self._check_pci_compliance(organization_id))
        
        # Log compliance check
        self.audit_logger.log(
            AuditEventType.SECURITY_ALERT,
            AuditContext(organization_id=organization_id),
            action="compliance_check",
            details={
                "standard": standard.value,
                "compliant": status["compliant"],
                "issues_count": len(status["issues"])
            }
        )
        
        return status
    
    def _check_gdpr_compliance(self, organization_id: UUID) -> Dict[str, Any]:
        """Check GDPR compliance requirements."""
        issues = []
        recommendations = []
        
        # Check 1: Data Processing Agreement
        dpa_exists = self._check_dpa_exists(organization_id)
        if not dpa_exists:
            issues.append({
                "requirement": "Data Processing Agreement",
                "status": "missing",
                "severity": "high",
                "description": "No Data Processing Agreement on file"
            })
            recommendations.append("Upload signed DPA document")
        
        # Check 2: Privacy Policy
        privacy_policy = self._check_privacy_policy(organization_id)
        if not privacy_policy["exists"]:
            issues.append({
                "requirement": "Privacy Policy",
                "status": "missing",
                "severity": "high",
                "description": "Privacy policy not found"
            })
        elif privacy_policy["days_since_update"] > 365:
            issues.append({
                "requirement": "Privacy Policy Update",
                "status": "outdated",
                "severity": "medium",
                "description": f"Privacy policy not updated in {privacy_policy['days_since_update']} days"
            })
            recommendations.append("Review and update privacy policy")
        
        # Check 3: Consent Management
        consent_status = self._check_consent_management(organization_id)
        if not consent_status["proper_consent_tracking"]:
            issues.append({
                "requirement": "Consent Management",
                "status": "inadequate",
                "severity": "high",
                "description": "Consent tracking not properly implemented"
            })
        
        # Check 4: Data Retention
        retention_status = self._check_data_retention_compliance(organization_id)
        for issue in retention_status["issues"]:
            issues.append(issue)
        
        # Check 5: Encryption
        encryption_status = self._check_encryption_status(organization_id)
        if not encryption_status["pii_encrypted"]:
            issues.append({
                "requirement": "PII Encryption",
                "status": "non_compliant",
                "severity": "critical",
                "description": "PII data not properly encrypted"
            })
        
        # Check 6: Right to Access
        access_mechanism = self._check_data_access_mechanism(organization_id)
        if not access_mechanism["automated"]:
            recommendations.append("Implement automated data access requests")
        
        # Check 7: Right to Deletion
        deletion_mechanism = self._check_data_deletion_mechanism(organization_id)
        if not deletion_mechanism["automated"]:
            recommendations.append("Implement automated data deletion requests")
        
        return {
            "compliant": len([i for i in issues if i["severity"] in ["high", "critical"]]) == 0,
            "issues": issues,
            "recommendations": recommendations,
            "scores": {
                "privacy_rights": self._calculate_privacy_score(organization_id),
                "data_protection": self._calculate_data_protection_score(organization_id),
                "transparency": self._calculate_transparency_score(organization_id)
            }
        }
    
    def _check_soc2_compliance(self, organization_id: UUID) -> Dict[str, Any]:
        """Check SOC2 compliance requirements."""
        issues = []
        recommendations = []
        
        # Trust Service Criteria checks
        
        # Security
        security_controls = self._check_security_controls(organization_id)
        for control, status in security_controls.items():
            if not status["implemented"]:
                issues.append({
                    "requirement": f"Security Control: {control}",
                    "status": "missing",
                    "severity": "high",
                    "description": status["description"]
                })
        
        # Availability
        availability_metrics = self._check_availability_metrics(organization_id)
        if availability_metrics["uptime_percentage"] < 99.9:
            issues.append({
                "requirement": "Availability SLA",
                "status": "below_threshold",
                "severity": "medium",
                "description": f"Uptime {availability_metrics['uptime_percentage']}% below 99.9% SLA"
            })
        
        # Processing Integrity
        integrity_checks = self._check_processing_integrity(organization_id)
        for check in integrity_checks["failed_checks"]:
            issues.append(check)
        
        # Confidentiality
        confidentiality_status = self._check_confidentiality_controls(organization_id)
        if not confidentiality_status["all_controls_met"]:
            for control in confidentiality_status["missing_controls"]:
                issues.append({
                    "requirement": f"Confidentiality: {control}",
                    "status": "missing",
                    "severity": "high",
                    "description": "Control not implemented"
                })
        
        # Privacy (if applicable)
        if self._requires_privacy_criteria(organization_id):
            privacy_status = self._check_privacy_controls(organization_id)
            for issue in privacy_status["issues"]:
                issues.append(issue)
        
        return {
            "compliant": len([i for i in issues if i["severity"] in ["high", "critical"]]) == 0,
            "issues": issues,
            "recommendations": recommendations,
            "trust_services": {
                "security": security_controls,
                "availability": availability_metrics,
                "processing_integrity": integrity_checks,
                "confidentiality": confidentiality_status
            }
        }
    
    def _check_hipaa_compliance(self, organization_id: UUID) -> Dict[str, Any]:
        """Check HIPAA compliance requirements."""
        issues = []
        recommendations = []
        
        # Administrative Safeguards
        admin_safeguards = self._check_hipaa_administrative_safeguards(organization_id)
        for safeguard in admin_safeguards["missing"]:
            issues.append({
                "requirement": f"Administrative Safeguard: {safeguard}",
                "status": "missing",
                "severity": "critical",
                "description": "Required HIPAA administrative safeguard not implemented"
            })
        
        # Physical Safeguards
        physical_safeguards = self._check_hipaa_physical_safeguards(organization_id)
        for safeguard in physical_safeguards["missing"]:
            issues.append({
                "requirement": f"Physical Safeguard: {safeguard}",
                "status": "missing",
                "severity": "high",
                "description": "Required HIPAA physical safeguard not implemented"
            })
        
        # Technical Safeguards
        technical_safeguards = self._check_hipaa_technical_safeguards(organization_id)
        for safeguard in technical_safeguards["missing"]:
            issues.append({
                "requirement": f"Technical Safeguard: {safeguard}",
                "status": "missing",
                "severity": "critical",
                "description": "Required HIPAA technical safeguard not implemented"
            })
        
        # Breach Notification
        breach_procedures = self._check_breach_notification_procedures(organization_id)
        if not breach_procedures["documented"]:
            issues.append({
                "requirement": "Breach Notification Procedures",
                "status": "missing",
                "severity": "high",
                "description": "Breach notification procedures not documented"
            })
        
        return {
            "compliant": len([i for i in issues if i["severity"] == "critical"]) == 0,
            "issues": issues,
            "recommendations": recommendations,
            "safeguards": {
                "administrative": admin_safeguards,
                "physical": physical_safeguards,
                "technical": technical_safeguards
            }
        }
    
    def _check_pci_compliance(self, organization_id: UUID) -> Dict[str, Any]:
        """Check PCI DSS compliance requirements."""
        # Implementation for PCI DSS compliance checks
        return {
            "compliant": True,
            "issues": [],
            "recommendations": []
        }
    
    def handle_privacy_request(
        self,
        request: PrivacyRequest
    ) -> Dict[str, Any]:
        """Handle data subject privacy request."""
        result = {
            "request_id": str(request.request_id),
            "status": "processing",
            "started_at": datetime.utcnow().isoformat()
        }
        
        try:
            if request.request_type == "access":
                result.update(self._handle_data_access_request(request))
            elif request.request_type == "deletion":
                result.update(self._handle_data_deletion_request(request))
            elif request.request_type == "portability":
                result.update(self._handle_data_portability_request(request))
            elif request.request_type == "correction":
                result.update(self._handle_data_correction_request(request))
            else:
                result["status"] = "rejected"
                result["reason"] = "Invalid request type"
            
            # Log privacy request
            self.audit_logger.log(
                AuditEventType.GDPR_DATA_REQUEST,
                AuditContext(
                    user_id=request.subject_id,
                    organization_id=request.organization_id
                ),
                action=request.request_type,
                result=result["status"],
                details={
                    "request_id": str(request.request_id),
                    "subject_email": request.subject_email
                }
            )
            
        except Exception as e:
            logger.error(f"Privacy request handling failed: {e}")
            result["status"] = "failed"
            result["error"] = str(e)
        
        return result
    
    def _handle_data_access_request(self, request: PrivacyRequest) -> Dict[str, Any]:
        """Handle data access request (GDPR Article 15)."""
        # Collect all data related to the subject
        user_data = self._collect_user_data(request.subject_id, request.organization_id)
        
        # Encrypt the data for secure delivery
        encrypted_data = self.encryptor.encrypt_file(
            json.dumps(user_data, indent=2).encode(),
            f"data_export_{request.subject_id}.json"
        )
        
        return {
            "status": "completed",
            "data_categories": list(user_data.keys()),
            "record_count": sum(
                len(v) if isinstance(v, list) else 1 
                for v in user_data.values()
            ),
            "export_ready": True,
            "export_expires": (datetime.utcnow() + timedelta(days=7)).isoformat()
        }
    
    def _handle_data_deletion_request(self, request: PrivacyRequest) -> Dict[str, Any]:
        """Handle data deletion request (GDPR Article 17)."""
        # Check for legal holds or retention requirements
        can_delete, reason = self._check_deletion_eligibility(
            request.subject_id,
            request.organization_id
        )
        
        if not can_delete:
            return {
                "status": "rejected",
                "reason": reason
            }
        
        # Perform deletion or anonymization
        deletion_results = self._delete_user_data(
            request.subject_id,
            request.organization_id
        )
        
        # Log deletion
        self.audit_logger.log(
            AuditEventType.GDPR_DATA_DELETION,
            AuditContext(
                user_id=request.subject_id,
                organization_id=request.organization_id
            ),
            details=deletion_results
        )
        
        return {
            "status": "completed",
            "deletion_summary": deletion_results
        }
    
    def _handle_data_portability_request(self, request: PrivacyRequest) -> Dict[str, Any]:
        """Handle data portability request (GDPR Article 20)."""
        # Export data in machine-readable format
        portable_data = self._export_portable_data(
            request.subject_id,
            request.organization_id
        )
        
        return {
            "status": "completed",
            "format": "json",
            "schema_version": "1.0",
            "data_exported": True
        }
    
    def _handle_data_correction_request(self, request: PrivacyRequest) -> Dict[str, Any]:
        """Handle data correction request (GDPR Article 16)."""
        # Implementation for data correction
        return {
            "status": "requires_manual_review",
            "next_steps": "Admin will review and process correction request"
        }
    
    def apply_retention_policies(
        self,
        organization_id: UUID,
        policies: List[DataRetentionPolicy]
    ) -> Dict[str, Any]:
        """Apply data retention policies."""
        results = {
            "organization_id": str(organization_id),
            "policies_applied": len(policies),
            "data_deleted": {},
            "data_anonymized": {},
            "errors": []
        }
        
        for policy in policies:
            try:
                if policy.auto_delete and not policy.legal_hold:
                    # Find data past retention period
                    expired_data = self._find_expired_data(
                        organization_id,
                        policy.data_type,
                        policy.retention_days
                    )
                    
                    if policy.deletion_method == "hard_delete":
                        count = self._hard_delete_data(expired_data)
                        results["data_deleted"][policy.data_type] = count
                    elif policy.deletion_method == "anonymize":
                        count = self._anonymize_data(expired_data)
                        results["data_anonymized"][policy.data_type] = count
                    
            except Exception as e:
                results["errors"].append({
                    "policy": policy.data_type,
                    "error": str(e)
                })
        
        return results
    
    def generate_compliance_report(
        self,
        organization_id: UUID,
        standards: List[ComplianceStandard],
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Generate comprehensive compliance report."""
        report = {
            "organization_id": str(organization_id),
            "report_date": datetime.utcnow().isoformat(),
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "standards": {}
        }
        
        # Check compliance for each standard
        for standard in standards:
            report["standards"][standard.value] = self.check_compliance_status(
                organization_id,
                standard
            )
        
        # Add audit summary
        report["audit_summary"] = self.audit_logger.generate_compliance_report(
            organization_id,
            "compliance",
            start_date,
            end_date
        )
        
        # Calculate overall compliance score
        total_issues = sum(
            len(s.get("issues", []))
            for s in report["standards"].values()
        )
        
        critical_issues = sum(
            len([i for i in s.get("issues", []) if i.get("severity") == "critical"])
            for s in report["standards"].values()
        )
        
        report["overall_score"] = {
            "total_issues": total_issues,
            "critical_issues": critical_issues,
            "compliance_percentage": (
                100 - (critical_issues * 10)
                if critical_issues < 10
                else 0
            )
        }
        
        return report
    
    # Helper methods (stubs for actual implementation)
    
    def _check_dpa_exists(self, organization_id: UUID) -> bool:
        """Check if Data Processing Agreement exists."""
        # TODO: Implement DPA checking logic
        return True
    
    def _check_privacy_policy(self, organization_id: UUID) -> Dict[str, Any]:
        """Check privacy policy status."""
        # TODO: Implement privacy policy checking
        return {
            "exists": True,
            "days_since_update": 30
        }
    
    def _check_consent_management(self, organization_id: UUID) -> Dict[str, Any]:
        """Check consent management implementation."""
        # TODO: Implement consent checking
        return {
            "proper_consent_tracking": True
        }
    
    def _check_data_retention_compliance(self, organization_id: UUID) -> Dict[str, Any]:
        """Check data retention compliance."""
        # TODO: Implement retention checking
        return {
            "issues": []
        }
    
    def _check_encryption_status(self, organization_id: UUID) -> Dict[str, Any]:
        """Check encryption implementation."""
        # TODO: Implement encryption checking
        return {
            "pii_encrypted": True
        }
    
    def _check_data_access_mechanism(self, organization_id: UUID) -> Dict[str, Any]:
        """Check data access request mechanism."""
        return {
            "automated": True
        }
    
    def _check_data_deletion_mechanism(self, organization_id: UUID) -> Dict[str, Any]:
        """Check data deletion request mechanism."""
        return {
            "automated": True
        }
    
    def _calculate_privacy_score(self, organization_id: UUID) -> float:
        """Calculate privacy implementation score."""
        return 85.0
    
    def _calculate_data_protection_score(self, organization_id: UUID) -> float:
        """Calculate data protection score."""
        return 90.0
    
    def _calculate_transparency_score(self, organization_id: UUID) -> float:
        """Calculate transparency score."""
        return 80.0
    
    def _check_security_controls(self, organization_id: UUID) -> Dict[str, Any]:
        """Check SOC2 security controls."""
        return {
            "access_control": {"implemented": True, "description": "RBAC implemented"},
            "encryption": {"implemented": True, "description": "AES-256 encryption"},
            "monitoring": {"implemented": True, "description": "24/7 monitoring"}
        }
    
    def _check_availability_metrics(self, organization_id: UUID) -> Dict[str, Any]:
        """Check availability metrics."""
        return {
            "uptime_percentage": 99.95,
            "mttr": 15,  # Mean time to recovery in minutes
            "rpo": 60,   # Recovery point objective in minutes
            "rto": 120   # Recovery time objective in minutes
        }
    
    def _check_processing_integrity(self, organization_id: UUID) -> Dict[str, Any]:
        """Check processing integrity controls."""
        return {
            "failed_checks": []
        }
    
    def _check_confidentiality_controls(self, organization_id: UUID) -> Dict[str, Any]:
        """Check confidentiality controls."""
        return {
            "all_controls_met": True,
            "missing_controls": []
        }
    
    def _requires_privacy_criteria(self, organization_id: UUID) -> bool:
        """Check if privacy criteria required for SOC2."""
        return True
    
    def _check_privacy_controls(self, organization_id: UUID) -> Dict[str, Any]:
        """Check SOC2 privacy controls."""
        return {
            "issues": []
        }
    
    def _check_hipaa_administrative_safeguards(self, organization_id: UUID) -> Dict[str, Any]:
        """Check HIPAA administrative safeguards."""
        return {
            "missing": []
        }
    
    def _check_hipaa_physical_safeguards(self, organization_id: UUID) -> Dict[str, Any]:
        """Check HIPAA physical safeguards."""
        return {
            "missing": []
        }
    
    def _check_hipaa_technical_safeguards(self, organization_id: UUID) -> Dict[str, Any]:
        """Check HIPAA technical safeguards."""
        return {
            "missing": []
        }
    
    def _check_breach_notification_procedures(self, organization_id: UUID) -> Dict[str, Any]:
        """Check breach notification procedures."""
        return {
            "documented": True
        }
    
    def _collect_user_data(self, user_id: UUID, organization_id: UUID) -> Dict[str, Any]:
        """Collect all user data for export."""
        # TODO: Implement comprehensive data collection
        return {
            "profile": {},
            "activity": [],
            "preferences": {}
        }
    
    def _check_deletion_eligibility(
        self,
        user_id: UUID,
        organization_id: UUID
    ) -> Tuple[bool, Optional[str]]:
        """Check if user data can be deleted."""
        # TODO: Check for legal holds, active contracts, etc.
        return True, None
    
    def _delete_user_data(self, user_id: UUID, organization_id: UUID) -> Dict[str, Any]:
        """Delete or anonymize user data."""
        # TODO: Implement data deletion
        return {
            "records_deleted": 0,
            "records_anonymized": 0
        }
    
    def _export_portable_data(self, user_id: UUID, organization_id: UUID) -> Dict[str, Any]:
        """Export data in portable format."""
        # TODO: Implement portable data export
        return {}
    
    def _find_expired_data(
        self,
        organization_id: UUID,
        data_type: str,
        retention_days: int
    ) -> List[Any]:
        """Find data past retention period."""
        # TODO: Implement expired data search
        return []
    
    def _hard_delete_data(self, data: List[Any]) -> int:
        """Permanently delete data."""
        # TODO: Implement hard deletion
        return 0
    
    def _anonymize_data(self, data: List[Any]) -> int:
        """Anonymize data instead of deletion."""
        # TODO: Implement anonymization
        return 0


# Pydantic models for API

class PrivacyRequestCreate(BaseModel):
    """Create privacy request model."""
    request_type: str = Field(..., regex="^(access|deletion|portability|correction)$")
    subject_email: str = Field(..., max_length=255)
    notes: Optional[str] = Field(None, max_length=1000)


class ComplianceReportRequest(BaseModel):
    """Compliance report request model."""
    standards: List[ComplianceStandard]
    start_date: datetime
    end_date: datetime
    include_details: bool = True


class RetentionPolicyUpdate(BaseModel):
    """Update retention policy model."""
    data_type: str
    classification: DataClassification
    retention_days: int = Field(..., ge=0, le=3650)
    deletion_method: str = Field(..., regex="^(soft_delete|hard_delete|anonymize)$")
    auto_delete: bool = True