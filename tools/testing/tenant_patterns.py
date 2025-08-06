#!/usr/bin/env python3
"""
Multi-Tenant Specific Data Patterns Module

This module provides specialized data patterns and generators for multi-tenant SaaS platforms,
including subscriptions, billing, audit logs, API usage, and other tenant-specific data structures.

Features:
- Subscription lifecycle patterns (trial, active, expired, cancelled)
- Billing and payment patterns with realistic financial data
- Audit log patterns with proper event tracking
- API usage patterns with rate limiting and quotas
- User activity patterns with temporal dependencies
- Feature usage patterns based on subscription tiers
- Realistic multi-tenant data relationships
- Compliance-ready data patterns (GDPR, SOC2)
"""

import os
import uuid
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import random
from pathlib import Path

import pandas as pd
import numpy as np
from faker import Faker

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SubscriptionStatus(Enum):
    """Subscription status types"""
    TRIAL = "trial"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    SUSPENDED = "suspended"

class SubscriptionTier(Enum):
    """Subscription tier types"""
    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"

class PaymentMethod(Enum):
    """Payment method types"""
    CREDIT_CARD = "credit_card"
    BANK_TRANSFER = "bank_transfer"
    PAYPAL = "paypal"
    STRIPE = "stripe"
    INVOICE = "invoice"

class AuditEventType(Enum):
    """Audit event types"""
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    DATA_ACCESS = "data_access"
    DATA_MODIFICATION = "data_modification"
    API_CALL = "api_call"
    SUBSCRIPTION_CHANGE = "subscription_change"
    PAYMENT_PROCESSED = "payment_processed"
    SECURITY_EVENT = "security_event"
    ADMIN_ACTION = "admin_action"
    FEATURE_ACCESS = "feature_access"

class APIEndpointCategory(Enum):
    """API endpoint categories"""
    AUTHENTICATION = "auth"
    USER_MANAGEMENT = "users"
    DATA_OPERATIONS = "data"
    REPORTING = "reports"
    ADMINISTRATION = "admin"
    INTEGRATIONS = "integrations"
    WEBHOOKS = "webhooks"

@dataclass
class TenantPatternConfig:
    """Configuration for tenant-specific pattern generation"""
    # Temporal settings
    start_date: datetime = field(default_factory=lambda: datetime.now() - timedelta(days=365))
    end_date: datetime = field(default_factory=datetime.now)
    
    # Subscription patterns
    trial_duration_days: int = 14
    subscription_churn_rate: float = 0.05  # Monthly churn rate
    upgrade_probability: float = 0.15      # Monthly upgrade probability
    downgrade_probability: float = 0.08    # Monthly downgrade probability
    
    # Billing patterns
    billing_cycles: List[str] = field(default_factory=lambda: ['monthly', 'annually'])
    payment_failure_rate: float = 0.03     # Payment failure rate
    late_payment_days_range: Tuple[int, int] = (1, 30)
    
    # API usage patterns
    api_rate_limits: Dict[str, int] = field(default_factory=lambda: {
        'free': 1000,
        'starter': 10000,
        'professional': 100000,
        'enterprise': 1000000,
        'custom': 10000000
    })
    peak_hours: List[int] = field(default_factory=lambda: [9, 10, 11, 14, 15, 16])
    weekend_usage_factor: float = 0.3      # Weekend usage as fraction of weekday
    
    # User activity patterns
    daily_active_user_rate: float = 0.4    # Fraction of users active daily
    session_duration_minutes: Tuple[int, int] = (5, 120)
    feature_adoption_rate: float = 0.25     # New feature adoption rate
    
    # Audit log patterns
    audit_retention_days: int = 2555        # 7 years for compliance
    security_event_rate: float = 0.001      # Security events per user per day
    admin_action_rate: float = 0.01         # Admin actions per user per day
    
    # Compliance settings
    gdpr_compliant: bool = True
    anonymize_pii: bool = True
    data_retention_days: int = 2555         # 7 years default

class MultiTenantPatternGenerator:
    """
    Generator for multi-tenant SaaS data patterns
    
    Creates realistic data patterns commonly found in multi-tenant applications
    including subscriptions, billing, usage tracking, and audit logs.
    """
    
    def __init__(self, config: Optional[TenantPatternConfig] = None):
        self.config = config or TenantPatternConfig()
        self.fake = Faker(['en_US', 'en_GB', 'fr_FR', 'de_DE'])
        
        # Pricing data for different tiers
        self.tier_pricing = {
            SubscriptionTier.FREE: 0,
            SubscriptionTier.STARTER: 29,
            SubscriptionTier.PROFESSIONAL: 99,
            SubscriptionTier.ENTERPRISE: 299,
            SubscriptionTier.CUSTOM: 999
        }
        
        # Feature sets by tier
        self.tier_features = {
            SubscriptionTier.FREE: ['basic_dashboard', 'limited_api'],
            SubscriptionTier.STARTER: ['basic_dashboard', 'standard_api', 'email_support'],
            SubscriptionTier.PROFESSIONAL: ['advanced_dashboard', 'full_api', 'priority_support', 'analytics'],
            SubscriptionTier.ENTERPRISE: ['enterprise_dashboard', 'unlimited_api', 'dedicated_support', 'advanced_analytics', 'custom_integrations'],
            SubscriptionTier.CUSTOM: ['all_features', 'custom_development', 'dedicated_account_manager']
        }
        
        logger.info("MultiTenantPatternGenerator initialized")
    
    def generate_subscriptions(self, organizations: pd.DataFrame) -> pd.DataFrame:
        """Generate subscription data for organizations"""
        logger.info(f"Generating subscriptions for {len(organizations)} organizations")
        
        subscriptions = []
        
        for _, org in organizations.iterrows():
            # Determine subscription history (organizations may have multiple subscriptions over time)
            num_subscriptions = np.random.choice([1, 2, 3], p=[0.7, 0.25, 0.05])
            
            org_created = pd.to_datetime(org['created_at'])
            current_date = org_created
            
            for i in range(num_subscriptions):
                subscription = self._generate_single_subscription(org, current_date, i == num_subscriptions - 1)
                subscriptions.append(subscription)
                
                # Update current date for next subscription
                if subscription['status'] in ['cancelled', 'expired']:
                    current_date = pd.to_datetime(subscription['ended_at']) + timedelta(days=random.randint(1, 90))
                else:
                    break  # Current active subscription
        
        df = pd.DataFrame(subscriptions)
        logger.info(f"Generated {len(df)} subscriptions")
        return df
    
    def _generate_single_subscription(self, org: pd.Series, start_date: datetime, is_current: bool) -> Dict[str, Any]:
        """Generate a single subscription record"""
        subscription_id = str(uuid.uuid4())
        
        # Select tier based on organization size and random factors
        tier_weights = [0.3, 0.4, 0.2, 0.08, 0.02]  # Free, Starter, Pro, Enterprise, Custom
        tier = np.random.choice(list(SubscriptionTier), p=tier_weights)
        
        # Billing cycle
        billing_cycle = np.random.choice(self.config.billing_cycles, p=[0.7, 0.3])  # Favor monthly
        
        # Subscription lifecycle
        started_at = start_date
        
        if is_current:
            # Current subscription
            if tier == SubscriptionTier.FREE:
                status = SubscriptionStatus.ACTIVE
                trial_end = None
            else:
                # Determine if in trial
                days_since_start = (datetime.now() - started_at).days
                if days_since_start <= self.config.trial_duration_days:
                    status = SubscriptionStatus.TRIAL
                    trial_end = started_at + timedelta(days=self.config.trial_duration_days)
                else:
                    # Determine status based on churn probability
                    status_weights = [0.85, 0.05, 0.05, 0.03, 0.02]  # Active, Past due, Cancelled, Expired, Suspended
                    status = np.random.choice(list(SubscriptionStatus), p=status_weights)
                    trial_end = started_at + timedelta(days=self.config.trial_duration_days)
            
            ended_at = None
            next_billing_date = self._calculate_next_billing_date(started_at, billing_cycle, trial_end)
        else:
            # Historical subscription
            status = np.random.choice([SubscriptionStatus.CANCELLED, SubscriptionStatus.EXPIRED], p=[0.7, 0.3])
            trial_end = started_at + timedelta(days=self.config.trial_duration_days) if tier != SubscriptionTier.FREE else None
            
            # Calculate ended date
            subscription_duration_days = np.random.randint(30, 365)
            ended_at = started_at + timedelta(days=subscription_duration_days)
            next_billing_date = None
        
        # Pricing
        monthly_price = self.tier_pricing[tier]
        if billing_cycle == 'annually':
            annual_discount = 0.15  # 15% annual discount
            price = monthly_price * 12 * (1 - annual_discount)
        else:
            price = monthly_price
        
        return {
            'id': subscription_id,
            'organization_id': org['id'],
            'tier': tier.value,
            'status': status.value,
            'billing_cycle': billing_cycle,
            'price': price,
            'currency': 'USD',
            'started_at': started_at,
            'trial_end': trial_end,
            'next_billing_date': next_billing_date,
            'ended_at': ended_at,
            'created_at': started_at,
            'updated_at': datetime.now()
        }
    
    def _calculate_next_billing_date(self, started_at: datetime, billing_cycle: str, trial_end: Optional[datetime]) -> datetime:
        """Calculate next billing date based on subscription details"""
        if trial_end and datetime.now() < trial_end:
            # Still in trial
            return trial_end
        
        # Calculate based on billing cycle
        if billing_cycle == 'monthly':
            if trial_end:
                next_date = trial_end
                while next_date < datetime.now():
                    next_date = next_date + timedelta(days=30)
            else:
                next_date = started_at + timedelta(days=30)
                while next_date < datetime.now():
                    next_date = next_date + timedelta(days=30)
        else:  # annually
            if trial_end:
                next_date = trial_end.replace(year=trial_end.year + 1)
            else:
                next_date = started_at.replace(year=started_at.year + 1)
            
            while next_date < datetime.now():
                next_date = next_date.replace(year=next_date.year + 1)
        
        return next_date
    
    def generate_billing_records(self, subscriptions: pd.DataFrame) -> pd.DataFrame:
        """Generate billing and payment records"""
        logger.info(f"Generating billing records for {len(subscriptions)} subscriptions")
        
        billing_records = []
        
        for _, subscription in subscriptions.iterrows():
            if subscription['tier'] == 'free':
                continue  # No billing for free tier
            
            sub_start = pd.to_datetime(subscription['started_at'])
            sub_end = pd.to_datetime(subscription['ended_at']) if subscription['ended_at'] else datetime.now()
            trial_end = pd.to_datetime(subscription['trial_end']) if subscription['trial_end'] else sub_start
            
            # Generate billing records from trial end to subscription end
            current_date = trial_end
            
            while current_date < sub_end:
                billing_record = self._generate_billing_record(subscription, current_date)
                billing_records.append(billing_record)
                
                # Next billing date
                if subscription['billing_cycle'] == 'monthly':
                    current_date = current_date + timedelta(days=30)
                else:
                    current_date = current_date.replace(year=current_date.year + 1)
        
        df = pd.DataFrame(billing_records)
        logger.info(f"Generated {len(df)} billing records")
        return df
    
    def _generate_billing_record(self, subscription: pd.Series, billing_date: datetime) -> Dict[str, Any]:
        """Generate a single billing record"""
        billing_id = str(uuid.uuid4())
        
        # Payment method
        payment_method = np.random.choice(list(PaymentMethod), p=[0.6, 0.1, 0.15, 0.1, 0.05])
        
        # Payment status
        failed_payment = np.random.random() < self.config.payment_failure_rate
        
        if failed_payment:
            status = 'failed'
            paid_at = None
            # Add late payment if eventually successful
            if np.random.random() < 0.7:  # 70% of failed payments eventually succeed
                late_days = np.random.randint(*self.config.late_payment_days_range)
                paid_at = billing_date + timedelta(days=late_days)
                status = 'paid_late'
        else:
            status = 'paid'
            paid_at = billing_date + timedelta(hours=np.random.randint(0, 48))
        
        # Calculate amount (with possible discounts or fees)
        base_amount = subscription['price']
        
        # Add processing fees for certain payment methods
        if payment_method == PaymentMethod.CREDIT_CARD:
            processing_fee = base_amount * 0.029  # 2.9% processing fee
        else:
            processing_fee = 0
        
        # Apply random discounts occasionally
        discount = 0
        if np.random.random() < 0.05:  # 5% chance of discount
            discount = base_amount * np.random.uniform(0.1, 0.5)
        
        total_amount = base_amount + processing_fee - discount
        
        return {
            'id': billing_id,
            'subscription_id': subscription['id'],
            'organization_id': subscription['organization_id'],
            'amount': round(total_amount, 2),
            'currency': subscription['currency'],
            'status': status,
            'payment_method': payment_method.value,
            'processing_fee': round(processing_fee, 2),
            'discount': round(discount, 2),
            'billing_date': billing_date,
            'paid_at': paid_at,
            'created_at': billing_date,
            'updated_at': paid_at if paid_at else billing_date
        }
    
    def generate_api_usage_logs(self, organizations: pd.DataFrame, users: pd.DataFrame, 
                              subscriptions: pd.DataFrame, num_days: int = 90) -> pd.DataFrame:
        """Generate API usage logs with realistic patterns"""
        logger.info(f"Generating API usage logs for {num_days} days")
        
        api_logs = []
        
        # Define API endpoints
        endpoints = {
            APIEndpointCategory.AUTHENTICATION: ['/auth/login', '/auth/logout', '/auth/refresh'],
            APIEndpointCategory.USER_MANAGEMENT: ['/users', '/users/{id}', '/users/{id}/profile'],
            APIEndpointCategory.DATA_OPERATIONS: ['/data/query', '/data/create', '/data/update', '/data/delete'],
            APIEndpointCategory.REPORTING: ['/reports/generate', '/reports/{id}', '/reports/export'],
            APIEndpointCategory.ADMINISTRATION: ['/admin/settings', '/admin/users', '/admin/audit'],
            APIEndpointCategory.INTEGRATIONS: ['/integrations/webhook', '/integrations/sync'],
            APIEndpointCategory.WEBHOOKS: ['/webhooks/create', '/webhooks/test']
        }
        
        # Get current subscriptions for rate limiting
        current_subscriptions = subscriptions[subscriptions['status'].isin(['active', 'trial'])].copy()
        org_limits = {}
        for _, sub in current_subscriptions.iterrows():
            org_limits[sub['organization_id']] = self.config.api_rate_limits.get(sub['tier'], 1000)
        
        # Generate logs for each day
        start_date = datetime.now() - timedelta(days=num_days)
        
        for day in range(num_days):
            current_date = start_date + timedelta(days=day)
            is_weekend = current_date.weekday() >= 5
            
            for _, org in organizations.iterrows():
                org_users = users[users['organization_id'] == org['id']]
                if len(org_users) == 0:
                    continue
                
                # Daily API usage based on subscription and patterns
                daily_limit = org_limits.get(org['id'], 1000)
                
                # Weekend usage reduction
                if is_weekend:
                    daily_usage = int(daily_limit * self.config.weekend_usage_factor * np.random.uniform(0.1, 0.5))
                else:
                    daily_usage = int(daily_limit * np.random.uniform(0.1, 0.8))  # Don't max out daily
                
                # Distribute usage across hours with peak patterns
                hourly_distribution = self._generate_hourly_distribution(daily_usage, current_date)
                
                for hour, hour_usage in hourly_distribution.items():
                    if hour_usage == 0:
                        continue
                    
                    # Select random users for this hour's activity
                    active_users = org_users.sample(min(len(org_users), max(1, int(len(org_users) * 0.3))))
                    
                    for _ in range(hour_usage):
                        user = active_users.sample(1).iloc[0]
                        
                        # Select endpoint category and specific endpoint
                        category = np.random.choice(list(APIEndpointCategory), 
                                                  p=[0.2, 0.15, 0.35, 0.15, 0.05, 0.08, 0.02])
                        endpoint = np.random.choice(endpoints[category])
                        
                        # Generate timestamp within the hour
                        timestamp = current_date.replace(hour=hour) + timedelta(
                            minutes=np.random.randint(0, 60),
                            seconds=np.random.randint(0, 60)
                        )
                        
                        # Generate response time (ms)
                        response_time = max(10, int(np.random.lognormal(4, 1)))  # Log-normal distribution
                        
                        # HTTP status code
                        status_code = np.random.choice([200, 201, 400, 401, 403, 404, 500], 
                                                     p=[0.85, 0.05, 0.04, 0.02, 0.01, 0.02, 0.01])
                        
                        api_logs.append({
                            'id': str(uuid.uuid4()),
                            'organization_id': org['id'],
                            'user_id': user['id'],
                            'endpoint': endpoint,
                            'category': category.value,
                            'method': np.random.choice(['GET', 'POST', 'PUT', 'DELETE'], p=[0.6, 0.25, 0.1, 0.05]),
                            'status_code': status_code,
                            'response_time_ms': response_time,
                            'ip_address': self.fake.ipv4(),
                            'user_agent': self.fake.user_agent(),
                            'timestamp': timestamp,
                            'created_at': timestamp
                        })
        
        df = pd.DataFrame(api_logs)
        logger.info(f"Generated {len(df)} API usage log entries")
        return df
    
    def _generate_hourly_distribution(self, daily_usage: int, date: datetime) -> Dict[int, int]:
        """Generate realistic hourly distribution of API usage"""
        hourly_usage = {}
        
        # Base hourly weights (higher during business hours)
        base_weights = [0.01, 0.01, 0.01, 0.01, 0.02, 0.03, 0.05, 0.07,  # 0-7
                       0.12, 0.15, 0.12, 0.10, 0.08, 0.06, 0.10, 0.12,  # 8-15
                       0.08, 0.06, 0.04, 0.03, 0.02, 0.02, 0.01, 0.01]  # 16-23
        
        # Adjust for peak hours
        adjusted_weights = base_weights.copy()
        for peak_hour in self.config.peak_hours:
            if 0 <= peak_hour < 24:
                adjusted_weights[peak_hour] *= 1.5
        
        # Normalize weights
        total_weight = sum(adjusted_weights)
        normalized_weights = [w / total_weight for w in adjusted_weights]
        
        # Distribute daily usage across hours
        remaining_usage = daily_usage
        for hour in range(24):
            if remaining_usage <= 0:
                hourly_usage[hour] = 0
            else:
                expected_usage = daily_usage * normalized_weights[hour]
                # Add some randomness
                actual_usage = max(0, int(expected_usage + np.random.normal(0, expected_usage * 0.3)))
                actual_usage = min(actual_usage, remaining_usage)
                hourly_usage[hour] = actual_usage
                remaining_usage -= actual_usage
        
        return hourly_usage
    
    def generate_audit_logs(self, organizations: pd.DataFrame, users: pd.DataFrame, 
                          subscriptions: pd.DataFrame, api_logs: pd.DataFrame,
                          num_days: int = 90) -> pd.DataFrame:
        """Generate audit logs for compliance and security tracking"""
        logger.info(f"Generating audit logs for {num_days} days")
        
        audit_logs = []
        start_date = datetime.now() - timedelta(days=num_days)
        
        for day in range(num_days):
            current_date = start_date + timedelta(days=day)
            
            for _, org in organizations.iterrows():
                org_users = users[users['organization_id'] == org['id']]
                if len(org_users) == 0:
                    continue
                
                # Generate different types of audit events
                self._generate_user_activity_events(audit_logs, org, org_users, current_date)
                self._generate_admin_events(audit_logs, org, org_users, current_date)
                self._generate_security_events(audit_logs, org, org_users, current_date)
                self._generate_subscription_events(audit_logs, org, subscriptions, current_date)
        
        # Add API-related audit events based on API logs
        self._add_api_audit_events(audit_logs, api_logs)
        
        df = pd.DataFrame(audit_logs)
        logger.info(f"Generated {len(df)} audit log entries")
        return df
    
    def _generate_user_activity_events(self, audit_logs: List[Dict], org: pd.Series, 
                                     users: pd.DataFrame, date: datetime):
        """Generate user activity audit events"""
        # Login/logout events
        num_login_events = max(1, int(len(users) * self.config.daily_active_user_rate))
        active_users = users.sample(min(len(users), num_login_events))
        
        for _, user in active_users.iterrows():
            # Login event
            login_time = date + timedelta(
                hours=np.random.randint(6, 10),
                minutes=np.random.randint(0, 60)
            )
            
            audit_logs.append({
                'id': str(uuid.uuid4()),
                'organization_id': org['id'],
                'user_id': user['id'],
                'event_type': AuditEventType.USER_LOGIN.value,
                'description': f"User {user['email']} logged in",
                'ip_address': self.fake.ipv4(),
                'user_agent': self.fake.user_agent(),
                'metadata': {
                    'success': True,
                    'method': 'email_password'
                },
                'timestamp': login_time,
                'created_at': login_time
            })
            
            # Logout event (80% of logins have corresponding logout)
            if np.random.random() < 0.8:
                session_duration = np.random.randint(*self.config.session_duration_minutes)
                logout_time = login_time + timedelta(minutes=session_duration)
                
                audit_logs.append({
                    'id': str(uuid.uuid4()),
                    'organization_id': org['id'],
                    'user_id': user['id'],
                    'event_type': AuditEventType.USER_LOGOUT.value,
                    'description': f"User {user['email']} logged out",
                    'ip_address': self.fake.ipv4(),
                    'user_agent': self.fake.user_agent(),
                    'metadata': {
                        'session_duration_minutes': session_duration
                    },
                    'timestamp': logout_time,
                    'created_at': logout_time
                })
    
    def _generate_admin_events(self, audit_logs: List[Dict], org: pd.Series, 
                             users: pd.DataFrame, date: datetime):
        """Generate admin action audit events"""
        # Admin users (assume 10% are admins)
        admin_users = users.sample(max(1, int(len(users) * 0.1)))
        
        for _, admin in admin_users.iterrows():
            # Generate admin actions
            if np.random.random() < self.config.admin_action_rate:
                action_time = date + timedelta(
                    hours=np.random.randint(9, 18),
                    minutes=np.random.randint(0, 60)
                )
                
                admin_actions = [
                    'Updated organization settings',
                    'Modified user permissions',
                    'Generated compliance report',
                    'Updated billing information',
                    'Modified API settings',
                    'Reviewed audit logs'
                ]
                
                action = np.random.choice(admin_actions)
                
                audit_logs.append({
                    'id': str(uuid.uuid4()),
                    'organization_id': org['id'],
                    'user_id': admin['id'],
                    'event_type': AuditEventType.ADMIN_ACTION.value,
                    'description': f"Admin {admin['email']}: {action}",
                    'ip_address': self.fake.ipv4(),
                    'user_agent': self.fake.user_agent(),
                    'metadata': {
                        'action': action,
                        'admin_level': 'organization_admin'
                    },
                    'timestamp': action_time,
                    'created_at': action_time
                })
    
    def _generate_security_events(self, audit_logs: List[Dict], org: pd.Series, 
                                users: pd.DataFrame, date: datetime):
        """Generate security-related audit events"""
        # Security events are rare but important
        if np.random.random() < self.config.security_event_rate * len(users):
            user = users.sample(1).iloc[0]
            
            event_time = date + timedelta(
                hours=np.random.randint(0, 24),
                minutes=np.random.randint(0, 60)
            )
            
            security_events = [
                'Failed login attempt',
                'Suspicious API usage detected',
                'Password reset requested',
                'Account locked due to multiple failed attempts',
                'Unusual access pattern detected',
                'Two-factor authentication enabled',
                'API key regenerated'
            ]
            
            event = np.random.choice(security_events)
            
            audit_logs.append({
                'id': str(uuid.uuid4()),
                'organization_id': org['id'],
                'user_id': user['id'],
                'event_type': AuditEventType.SECURITY_EVENT.value,
                'description': f"Security event for {user['email']}: {event}",
                'ip_address': self.fake.ipv4(),
                'user_agent': self.fake.user_agent(),
                'metadata': {
                    'event': event,
                    'severity': np.random.choice(['low', 'medium', 'high'], p=[0.6, 0.3, 0.1]),
                    'resolved': np.random.choice([True, False], p=[0.8, 0.2])
                },
                'timestamp': event_time,
                'created_at': event_time
            })
    
    def _generate_subscription_events(self, audit_logs: List[Dict], org: pd.Series, 
                                    subscriptions: pd.DataFrame, date: datetime):
        """Generate subscription-related audit events"""
        org_subscriptions = subscriptions[subscriptions['organization_id'] == org['id']]
        
        # Occasional subscription events
        if len(org_subscriptions) > 0 and np.random.random() < 0.02:  # 2% chance per day
            subscription = org_subscriptions.sample(1).iloc[0]
            
            event_time = date + timedelta(
                hours=np.random.randint(9, 17),
                minutes=np.random.randint(0, 60)
            )
            
            events = ['Subscription renewed', 'Subscription upgraded', 'Billing method updated', 'Usage limits modified']
            event = np.random.choice(events)
            
            audit_logs.append({
                'id': str(uuid.uuid4()),
                'organization_id': org['id'],
                'user_id': None,  # System event
                'event_type': AuditEventType.SUBSCRIPTION_CHANGE.value,
                'description': f"Subscription {subscription['id']}: {event}",
                'ip_address': None,
                'user_agent': None,
                'metadata': {
                    'subscription_id': subscription['id'],
                    'event': event,
                    'tier': subscription['tier']
                },
                'timestamp': event_time,
                'created_at': event_time
            })
    
    def _add_api_audit_events(self, audit_logs: List[Dict], api_logs: pd.DataFrame):
        """Add audit events based on API logs (for sensitive operations)"""
        # Focus on sensitive API operations
        sensitive_endpoints = ['/data/delete', '/admin/', '/users/{id}']
        
        for _, api_log in api_logs.iterrows():
            if any(endpoint in api_log['endpoint'] for endpoint in sensitive_endpoints):
                audit_logs.append({
                    'id': str(uuid.uuid4()),
                    'organization_id': api_log['organization_id'],
                    'user_id': api_log['user_id'],
                    'event_type': AuditEventType.API_CALL.value,
                    'description': f"API call: {api_log['method']} {api_log['endpoint']}",
                    'ip_address': api_log['ip_address'],
                    'user_agent': api_log['user_agent'],
                    'metadata': {
                        'endpoint': api_log['endpoint'],
                        'method': api_log['method'],
                        'status_code': api_log['status_code'],
                        'response_time_ms': api_log['response_time_ms']
                    },
                    'timestamp': api_log['timestamp'],
                    'created_at': api_log['timestamp']
                })
    
    def generate_feature_usage(self, organizations: pd.DataFrame, users: pd.DataFrame, 
                             subscriptions: pd.DataFrame, num_days: int = 90) -> pd.DataFrame:
        """Generate feature usage patterns based on subscription tiers"""
        logger.info(f"Generating feature usage data for {num_days} days")
        
        feature_usage = []
        start_date = datetime.now() - timedelta(days=num_days)
        
        # Get current subscriptions
        current_subscriptions = subscriptions[subscriptions['status'].isin(['active', 'trial'])].copy()
        
        for day in range(num_days):
            current_date = start_date + timedelta(days=day)
            
            for _, subscription in current_subscriptions.iterrows():
                org_users = users[users['organization_id'] == subscription['organization_id']]
                if len(org_users) == 0:
                    continue
                
                tier = SubscriptionTier(subscription['tier'])
                available_features = self.tier_features[tier]
                
                # Active users for this day
                active_users = org_users.sample(
                    min(len(org_users), max(1, int(len(org_users) * self.config.daily_active_user_rate)))
                )
                
                for _, user in active_users.iterrows():
                    # Each user uses some features
                    num_features_used = np.random.randint(1, min(len(available_features), 5))
                    used_features = np.random.choice(available_features, num_features_used, replace=False)
                    
                    for feature in used_features:
                        usage_time = current_date + timedelta(
                            hours=np.random.randint(8, 18),
                            minutes=np.random.randint(0, 60)
                        )
                        
                        # Usage duration (minutes)
                        duration = max(1, int(np.random.lognormal(2, 1)))
                        
                        feature_usage.append({
                            'id': str(uuid.uuid4()),
                            'organization_id': subscription['organization_id'],
                            'user_id': user['id'],
                            'subscription_id': subscription['id'],
                            'feature_name': feature,
                            'usage_duration_minutes': duration,
                            'timestamp': usage_time,
                            'created_at': usage_time
                        })
        
        df = pd.DataFrame(feature_usage)
        logger.info(f"Generated {len(df)} feature usage records")
        return df
    
    def generate_all_tenant_patterns(self, organizations: pd.DataFrame, users: pd.DataFrame, 
                                   num_days: int = 90) -> Dict[str, pd.DataFrame]:
        """Generate all tenant-specific data patterns"""
        logger.info("Generating comprehensive multi-tenant data patterns")
        
        results = {}
        
        # Generate subscriptions
        results['subscriptions'] = self.generate_subscriptions(organizations)
        
        # Generate billing records
        results['billing_records'] = self.generate_billing_records(results['subscriptions'])
        
        # Generate API usage logs
        results['api_usage_logs'] = self.generate_api_usage_logs(
            organizations, users, results['subscriptions'], num_days
        )
        
        # Generate audit logs
        results['audit_logs'] = self.generate_audit_logs(
            organizations, users, results['subscriptions'], results['api_usage_logs'], num_days
        )
        
        # Generate feature usage
        results['feature_usage'] = self.generate_feature_usage(
            organizations, users, results['subscriptions'], num_days
        )
        
        logger.info("All tenant patterns generated successfully")
        return results
    
    def save_patterns_to_files(self, patterns: Dict[str, pd.DataFrame], output_dir: Path):
        """Save all patterns to CSV files"""
        output_dir = Path(output_dir)
        output_dir.mkdir(exist_ok=True, parents=True)
        
        for pattern_name, df in patterns.items():
            output_file = output_dir / f"{pattern_name}.csv"
            df.to_csv(output_file, index=False)
            logger.info(f"Saved {len(df)} {pattern_name} records to {output_file}")

# Utility functions for easy integration
def generate_tenant_patterns(organizations: pd.DataFrame, users: pd.DataFrame, 
                           config: Optional[TenantPatternConfig] = None,
                           num_days: int = 90) -> Dict[str, pd.DataFrame]:
    """Quick function to generate all tenant patterns"""
    generator = MultiTenantPatternGenerator(config)
    return generator.generate_all_tenant_patterns(organizations, users, num_days)

def create_sample_tenant_data(num_organizations: int = 5, output_dir: Optional[Path] = None) -> Dict[str, pd.DataFrame]:
    """Create sample multi-tenant data for testing"""
    # Create sample organizations
    fake = Faker()
    organizations_data = []
    users_data = []
    
    for i in range(num_organizations):
        org_id = str(uuid.uuid4())
        created_at = fake.date_time_between(start_date='-2y', end_date='-1y')
        
        organizations_data.append({
            'id': org_id,
            'name': fake.company(),
            'api_key': fake.lexify(text='?' * 32).upper(),
            'api_secret_hash': fake.sha256(),
            'created_at': created_at,
            'updated_at': created_at + timedelta(days=random.randint(1, 365))
        })
        
        # Create users for each organization
        num_users = np.random.randint(3, 15)
        for j in range(num_users):
            user_created = fake.date_time_between(start_date=created_at, end_date='now')
            users_data.append({
                'id': str(uuid.uuid4()),
                'email': fake.email(),
                'password_hash': fake.sha256(),
                'organization_id': org_id,
                'is_active': fake.boolean(chance_of_getting_true=85),
                'created_at': user_created,
                'updated_at': user_created + timedelta(days=random.randint(1, 90))
            })
    
    organizations = pd.DataFrame(organizations_data)
    users = pd.DataFrame(users_data)
    
    # Generate patterns
    patterns = generate_tenant_patterns(organizations, users)
    patterns['organizations'] = organizations
    patterns['users'] = users
    
    # Save to files if output directory specified
    if output_dir:
        generator = MultiTenantPatternGenerator()
        generator.save_patterns_to_files(patterns, output_dir)
    
    return patterns

if __name__ == "__main__":
    # Example usage
    print("🏢 Multi-Tenant Pattern Generator")
    print("=" * 50)
    
    try:
        # Generate sample data
        sample_data = create_sample_tenant_data(
            num_organizations=5,
            output_dir=Path("sample_tenant_data")
        )
        
        print("✅ Generated sample multi-tenant data:")
        for pattern_name, df in sample_data.items():
            print(f"   - {pattern_name}: {len(df)} records")
        
        # Summary statistics
        if 'subscriptions' in sample_data:
            subscriptions = sample_data['subscriptions']
            print("\n📊 Subscription Summary:")
            print(f"   - Active: {len(subscriptions[subscriptions['status'] == 'active'])}")
            print(f"   - Trial: {len(subscriptions[subscriptions['status'] == 'trial'])}")
            print(f"   - Free tier: {len(subscriptions[subscriptions['tier'] == 'free'])}")
            print(f"   - Paid tiers: {len(subscriptions[subscriptions['tier'] != 'free'])}")
        
        if 'api_usage_logs' in sample_data:
            api_logs = sample_data['api_usage_logs']
            print(f"\n🔌 API Usage: {len(api_logs)} calls generated")
            print(f"   - Success rate: {len(api_logs[api_logs['status_code'] == 200]) / len(api_logs) * 100:.1f}%")
        
        if 'audit_logs' in sample_data:
            audit_logs = sample_data['audit_logs']
            print(f"\n📋 Audit Logs: {len(audit_logs)} events tracked")
            print(f"   - Login events: {len(audit_logs[audit_logs['event_type'] == 'user_login'])}")
            print(f"   - Security events: {len(audit_logs[audit_logs['event_type'] == 'security_event'])}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()