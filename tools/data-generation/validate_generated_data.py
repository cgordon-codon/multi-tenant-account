#!/usr/bin/env python3
"""
Generated Data Validation Script

This script validates the integrity, consistency, and quality of generated test data.
It performs comprehensive checks on:
- Data integrity and foreign key constraints
- Business rule compliance
- Data distribution and patterns
- Temporal consistency
"""

import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple
from collections import defaultdict
import json

from sqlalchemy import func, text
from sqlalchemy.orm import Session

try:
    from app.models import Organization, User, AdminUser
    from app.core import get_db
except ImportError as e:
    print(f"Error importing application modules: {e}")
    sys.exit(1)

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DataValidator:
    """Comprehensive data validation for generated test data."""
    
    def __init__(self):
        self.session: Session = None
        self.validation_results = {
            "integrity_checks": {},
            "business_rule_checks": {},
            "distribution_checks": {},
            "temporal_checks": {},
            "summary": {
                "total_checks": 0,
                "passed_checks": 0,
                "failed_checks": 0,
                "warnings": 0
            }
        }
    
    def __enter__(self):
        self.session = next(get_db())
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            self.session.close()
    
    def run_all_validations(self) -> Dict[str, Any]:
        """Run all validation checks."""
        logger.info("🔍 Starting comprehensive data validation...")
        
        # Data integrity checks
        self._validate_data_integrity()
        
        # Business rule compliance
        self._validate_business_rules()
        
        # Distribution analysis
        self._validate_data_distribution()
        
        # Temporal consistency
        self._validate_temporal_patterns()
        
        # Generate summary
        self._generate_summary()
        
        return self.validation_results
    
    def _add_check_result(self, category: str, check_name: str, 
                         passed: bool, details: Any = None, warning: bool = False):
        """Add validation check result."""
        if category not in self.validation_results:
            self.validation_results[category] = {}
        
        self.validation_results[category][check_name] = {
            "passed": passed,
            "warning": warning,
            "details": details,
            "timestamp": datetime.now().isoformat()
        }
        
        self.validation_results["summary"]["total_checks"] += 1
        if passed:
            self.validation_results["summary"]["passed_checks"] += 1
        else:
            self.validation_results["summary"]["failed_checks"] += 1
        
        if warning:
            self.validation_results["summary"]["warnings"] += 1
    
    def _validate_data_integrity(self):
        """Validate data integrity and constraints."""
        logger.info("🔗 Validating data integrity...")
        
        # Check for orphaned users
        orphaned_users = self.session.query(User).join(
            Organization, User.organization_id == Organization.id, isouter=True
        ).filter(Organization.id.is_(None)).count()
        
        self._add_check_result(
            "integrity_checks", 
            "no_orphaned_users",
            orphaned_users == 0,
            f"Found {orphaned_users} orphaned users"
        )
        
        # Check unique constraints
        # Organizations - unique names
        duplicate_org_names = self.session.query(
            Organization.name, func.count(Organization.name)
        ).group_by(Organization.name).having(func.count(Organization.name) > 1).count()
        
        self._add_check_result(
            "integrity_checks",
            "unique_organization_names",
            duplicate_org_names == 0,
            f"Found {duplicate_org_names} duplicate organization names"
        )
        
        # Organizations - unique API keys
        duplicate_api_keys = self.session.query(
            Organization.api_key, func.count(Organization.api_key)
        ).group_by(Organization.api_key).having(func.count(Organization.api_key) > 1).count()
        
        self._add_check_result(
            "integrity_checks",
            "unique_api_keys",
            duplicate_api_keys == 0,
            f"Found {duplicate_api_keys} duplicate API keys"
        )
        
        # Users - unique email per organization
        duplicate_user_emails = self.session.query(
            User.email, User.organization_id, func.count(User.email)
        ).group_by(User.email, User.organization_id).having(func.count(User.email) > 1).count()
        
        self._add_check_result(
            "integrity_checks",
            "unique_user_emails_per_org",
            duplicate_user_emails == 0,
            f"Found {duplicate_user_emails} duplicate user emails within organizations"
        )
        
        # Admin users - unique usernames and emails
        duplicate_admin_usernames = self.session.query(
            AdminUser.username, func.count(AdminUser.username)
        ).group_by(AdminUser.username).having(func.count(AdminUser.username) > 1).count()
        
        duplicate_admin_emails = self.session.query(
            AdminUser.email, func.count(AdminUser.email)
        ).group_by(AdminUser.email).having(func.count(AdminUser.email) > 1).count()
        
        self._add_check_result(
            "integrity_checks",
            "unique_admin_usernames",
            duplicate_admin_usernames == 0,
            f"Found {duplicate_admin_usernames} duplicate admin usernames"
        )
        
        self._add_check_result(
            "integrity_checks",
            "unique_admin_emails",
            duplicate_admin_emails == 0,
            f"Found {duplicate_admin_emails} duplicate admin emails"
        )
    
    def _validate_business_rules(self):
        """Validate business rule compliance."""
        logger.info("📋 Validating business rules...")
        
        # Get counts
        total_orgs = self.session.query(Organization).count()
        active_orgs = self.session.query(Organization).filter(Organization.is_active == True).count()
        total_users = self.session.query(User).count()
        active_users = self.session.query(User).filter(User.is_active == True).count()
        admin_users = self.session.query(User).filter(User.is_admin == True).count()
        total_admin_users = self.session.query(AdminUser).count()
        super_admin_users = self.session.query(AdminUser).filter(AdminUser.is_super_admin == True).count()
        
        # Validate organization count (75-100)
        org_count_valid = 75 <= total_orgs <= 100
        self._add_check_result(
            "business_rule_checks",
            "organization_count_range",
            org_count_valid,
            f"Organizations: {total_orgs} (expected: 75-100)"
        )
        
        # Validate user count (1000-1500)
        user_count_valid = 1000 <= total_users <= 1500
        self._add_check_result(
            "business_rule_checks",
            "user_count_range",
            user_count_valid,
            f"Users: {total_users} (expected: 1000-1500)"
        )
        
        # Validate admin user count (8-12)
        admin_count_valid = 8 <= total_admin_users <= 12
        self._add_check_result(
            "business_rule_checks",
            "admin_user_count_range",
            admin_count_valid,
            f"Admin users: {total_admin_users} (expected: 8-12)"
        )
        
        # Validate super admin count (should be 2)
        super_admin_valid = super_admin_users == 2
        self._add_check_result(
            "business_rule_checks",
            "super_admin_count",
            super_admin_valid,
            f"Super admins: {super_admin_users} (expected: 2)",
            warning=not super_admin_valid
        )
        
        # Validate active organization percentage (~85%)
        active_org_pct = (active_orgs / total_orgs) * 100 if total_orgs > 0 else 0
        active_org_valid = 80 <= active_org_pct <= 90
        self._add_check_result(
            "business_rule_checks",
            "active_organization_percentage",
            active_org_valid,
            f"Active organizations: {active_org_pct:.1f}% (expected: ~85%)",
            warning=not active_org_valid
        )
        
        # Validate active user percentage (~80%)
        active_user_pct = (active_users / total_users) * 100 if total_users > 0 else 0
        active_user_valid = 75 <= active_user_pct <= 85
        self._add_check_result(
            "business_rule_checks",
            "active_user_percentage",
            active_user_valid,
            f"Active users: {active_user_pct:.1f}% (expected: ~80%)",
            warning=not active_user_valid
        )
        
        # Validate admin user percentage (~15%)
        admin_user_pct = (admin_users / total_users) * 100 if total_users > 0 else 0
        admin_user_valid = 10 <= admin_user_pct <= 20
        self._add_check_result(
            "business_rule_checks",
            "admin_user_percentage",
            admin_user_valid,
            f"Admin users: {admin_user_pct:.1f}% (expected: ~15%)",
            warning=not admin_user_valid
        )
        
        # Validate users per organization (5-50)
        users_per_org = self.session.query(
            User.organization_id,
            func.count(User.id).label('user_count')
        ).group_by(User.organization_id).subquery()
        
        min_users_per_org = self.session.query(func.min(users_per_org.c.user_count)).scalar() or 0
        max_users_per_org = self.session.query(func.max(users_per_org.c.user_count)).scalar() or 0
        
        users_per_org_valid = min_users_per_org >= 5 and max_users_per_org <= 50
        self._add_check_result(
            "business_rule_checks",
            "users_per_organization_range",
            users_per_org_valid,
            f"Users per org range: {min_users_per_org}-{max_users_per_org} (expected: 5-50)"
        )
    
    def _validate_data_distribution(self):
        """Validate data distribution patterns."""
        logger.info("📊 Validating data distribution...")
        
        # Email domain distribution
        email_domains = self.session.query(
            func.split_part(User.email, '@', 2).label('domain'),
            func.count(User.id).label('count')
        ).group_by('domain').all()
        
        total_users = sum(count for _, count in email_domains)
        domain_distribution = {domain: (count / total_users) * 100 for domain, count in email_domains}
        
        # Check for reasonable distribution
        major_providers = ['gmail.com', 'outlook.com', 'yahoo.com', 'hotmail.com']
        major_provider_percentage = sum(
            domain_distribution.get(provider, 0) for provider in major_providers
        )
        
        # Should be between 30-60% for major providers
        distribution_valid = 30 <= major_provider_percentage <= 60
        self._add_check_result(
            "distribution_checks",
            "email_domain_distribution",
            distribution_valid,
            {
                "major_providers_percentage": round(major_provider_percentage, 1),
                "top_domains": dict(sorted(domain_distribution.items(), key=lambda x: x[1], reverse=True)[:10])
            },
            warning=not distribution_valid
        )
        
        # Name diversity check
        first_names = self.session.query(func.count(func.distinct(User.first_name))).scalar()
        last_names = self.session.query(func.count(func.distinct(User.last_name))).scalar()
        total_users = self.session.query(func.count(User.id)).scalar()
        
        name_diversity = (first_names + last_names) / (total_users * 2) if total_users > 0 else 0
        name_diversity_valid = name_diversity > 0.3  # At least 30% unique names
        
        self._add_check_result(
            "distribution_checks",
            "name_diversity",
            name_diversity_valid,
            f"Name diversity score: {name_diversity:.2f} (unique names / total names)",
            warning=not name_diversity_valid
        )
    
    def _validate_temporal_patterns(self):
        """Validate temporal consistency and patterns."""
        logger.info("📅 Validating temporal patterns...")
        
        now = datetime.now()
        two_years_ago = now - timedelta(days=730)
        
        # Organization creation dates
        org_dates = self.session.query(Organization.created_at).all()
        org_dates = [date[0] for date in org_dates if date[0]]
        
        if org_dates:
            earliest_org = min(org_dates)
            latest_org = max(org_dates)
            
            # Check date range
            org_date_range_valid = earliest_org >= two_years_ago and latest_org <= now
            self._add_check_result(
                "temporal_checks",
                "organization_date_range",
                org_date_range_valid,
                f"Org creation range: {earliest_org.date()} to {latest_org.date()}"
            )
        
        # User creation dates
        user_dates = self.session.query(User.created_at).all()
        user_dates = [date[0] for date in user_dates if date[0]]
        
        if user_dates:
            earliest_user = min(user_dates)
            latest_user = max(user_dates)
            
            user_date_range_valid = earliest_user >= two_years_ago and latest_user <= now
            self._add_check_result(
                "temporal_checks",
                "user_date_range",
                user_date_range_valid,
                f"User creation range: {earliest_user.date()} to {latest_user.date()}"
            )
        
        # Validate that updated_at >= created_at
        invalid_updates = self.session.query(Organization).filter(
            Organization.updated_at < Organization.created_at
        ).count()
        
        invalid_updates += self.session.query(User).filter(
            User.updated_at < User.created_at
        ).count()
        
        invalid_updates += self.session.query(AdminUser).filter(
            AdminUser.updated_at < AdminUser.created_at
        ).count()
        
        self._add_check_result(
            "temporal_checks",
            "updated_at_after_created_at",
            invalid_updates == 0,
            f"Records with updated_at < created_at: {invalid_updates}"
        )
        
        # Validate email verification dates
        invalid_verification_dates = self.session.query(User).filter(
            User.email_verified == True,
            User.email_verified_at < User.created_at
        ).count()
        
        self._add_check_result(
            "temporal_checks",
            "email_verification_dates",
            invalid_verification_dates == 0,
            f"Invalid email verification dates: {invalid_verification_dates}"
        )
        
        # Validate last login dates
        invalid_login_dates = self.session.query(User).filter(
            User.last_login_at < User.created_at
        ).count()
        
        invalid_login_dates += self.session.query(AdminUser).filter(
            AdminUser.last_login_at < AdminUser.created_at
        ).count()
        
        self._add_check_result(
            "temporal_checks",
            "last_login_dates",
            invalid_login_dates == 0,
            f"Invalid last login dates: {invalid_login_dates}"
        )
    
    def _generate_summary(self):
        """Generate validation summary statistics."""
        logger.info("📈 Generating validation summary...")
        
        # Get current data counts
        total_orgs = self.session.query(Organization).count()
        active_orgs = self.session.query(Organization).filter(Organization.is_active == True).count()
        total_users = self.session.query(User).count()
        active_users = self.session.query(User).filter(User.is_active == True).count()
        admin_users = self.session.query(User).filter(User.is_admin == True).count()
        verified_users = self.session.query(User).filter(User.email_verified == True).count()
        total_admin_users = self.session.query(AdminUser).count()
        super_admin_users = self.session.query(AdminUser).filter(AdminUser.is_super_admin == True).count()
        
        self.validation_results["data_summary"] = {
            "organizations": {
                "total": total_orgs,
                "active": active_orgs,
                "inactive": total_orgs - active_orgs,
                "active_percentage": (active_orgs / total_orgs * 100) if total_orgs > 0 else 0
            },
            "users": {
                "total": total_users,
                "active": active_users,
                "inactive": total_users - active_users,
                "admin": admin_users,
                "verified": verified_users,
                "active_percentage": (active_users / total_users * 100) if total_users > 0 else 0,
                "admin_percentage": (admin_users / total_users * 100) if total_users > 0 else 0,
                "verified_percentage": (verified_users / total_users * 100) if total_users > 0 else 0
            },
            "admin_users": {
                "total": total_admin_users,
                "super_admin": super_admin_users,
                "regular_admin": total_admin_users - super_admin_users
            }
        }
    
    def print_validation_report(self):
        """Print a formatted validation report."""
        results = self.validation_results
        
        print("\n" + "="*70)
        print("🔍 DATA VALIDATION REPORT")
        print("="*70)
        
        # Summary
        summary = results["summary"]
        print(f"\n📊 VALIDATION SUMMARY:")
        print(f"   Total Checks: {summary['total_checks']}")
        print(f"   ✅ Passed: {summary['passed_checks']}")
        print(f"   ❌ Failed: {summary['failed_checks']}")
        print(f"   ⚠️  Warnings: {summary['warnings']}")
        
        success_rate = (summary['passed_checks'] / summary['total_checks'] * 100) if summary['total_checks'] > 0 else 0
        print(f"   Success Rate: {success_rate:.1f}%")
        
        # Data summary
        if "data_summary" in results:
            data_summary = results["data_summary"]
            print(f"\n📈 DATA SUMMARY:")
            
            org_data = data_summary["organizations"]
            print(f"   Organizations: {org_data['total']} ({org_data['active']} active, {org_data['active_percentage']:.1f}%)")
            
            user_data = data_summary["users"]
            print(f"   Users: {user_data['total']} ({user_data['active']} active, {user_data['active_percentage']:.1f}%)")
            print(f"   Admin Users (tenant): {user_data['admin']} ({user_data['admin_percentage']:.1f}%)")
            print(f"   Verified Users: {user_data['verified']} ({user_data['verified_percentage']:.1f}%)")
            
            admin_data = data_summary["admin_users"]
            print(f"   System Admins: {admin_data['total']} ({admin_data['super_admin']} super admin)")
        
        # Check categories
        categories = [
            ("integrity_checks", "🔗 DATA INTEGRITY"),
            ("business_rule_checks", "📋 BUSINESS RULES"),
            ("distribution_checks", "📊 DATA DISTRIBUTION"),
            ("temporal_checks", "📅 TEMPORAL CONSISTENCY")
        ]
        
        for category_key, category_title in categories:
            if category_key in results:
                category_results = results[category_key]
                print(f"\n{category_title}:")
                
                for check_name, check_result in category_results.items():
                    status = "✅" if check_result["passed"] else "❌"
                    if check_result.get("warning", False):
                        status = "⚠️ "
                    
                    print(f"   {status} {check_name.replace('_', ' ').title()}")
                    if check_result["details"]:
                        if isinstance(check_result["details"], dict):
                            for key, value in check_result["details"].items():
                                print(f"      {key}: {value}")
                        else:
                            print(f"      {check_result['details']}")
        
        print("\n" + "="*70)
    
    def save_validation_report(self, filename: str = None) -> str:
        """Save validation report to JSON file."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"validation_report_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.validation_results, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📄 Validation report saved to: {filename}")
        return filename


def main():
    """Main function to run data validation."""
    print("🔍 Multi-Tenant SaaS Platform - Data Validation")
    print("="*50)
    
    try:
        with DataValidator() as validator:
            results = validator.run_all_validations()
            
            # Print report
            validator.print_validation_report()
            
            # Save report
            report_file = validator.save_validation_report()
            
            # Determine exit code
            failed_checks = results["summary"]["failed_checks"]
            if failed_checks > 0:
                print(f"\n❌ Validation completed with {failed_checks} failures")
                return 1
            else:
                print(f"\n✅ All validations passed!")
                return 0
            
    except Exception as e:
        logger.error(f"Validation failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())