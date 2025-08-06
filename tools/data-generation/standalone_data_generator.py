#!/usr/bin/env python3
"""
Standalone Test Data Generator for Multi-Tenant SaaS Platform

This script is completely self-contained and generates realistic test data
matching the specifications without depending on complex configuration systems.

Generates:
- Organizations (75-100): Realistic company names, API credentials, industry distribution
- Users (1000-1500): International names, realistic email distribution, proper relationships
- Admin Users (8-12): System administrators with proper roles and permissions
"""

import os
import sys
import logging
import secrets
import random
import string
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from uuid import uuid4
import json

import bcrypt
import pandas as pd
from faker import Faker
from sqlalchemy import (
    create_engine, Column, String, DateTime, ForeignKey, Boolean, Text, 
    func, Index, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session
from sqlalchemy.dialects.postgresql import UUID
from tqdm import tqdm

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform")

# Initialize Faker with international support
fake = Faker([
    'en_US', 'en_GB', 'es_ES', 'fr_FR', 'de_DE', 'it_IT', 
    'pt_BR', 'ja_JP', 'ko_KR', 'zh_CN', 'ru_RU', 'ar_SA'
])

# Create database components
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Utility functions
def hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def generate_api_key(length: int = 64) -> str:
    """Generate secure API key."""
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def generate_api_secret(length: int = 128) -> str:
    """Generate secure API secret."""
    return secrets.token_urlsafe(length)[:length]

# Define complete models based on the application specifications
class Organization(Base):
    """Organization model for multi-tenant system."""
    
    __tablename__ = "organizations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    api_key = Column(String(64), nullable=False, unique=True, index=True)
    api_secret_hash = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index("idx_org_name_active", "name", "is_active"),
        Index("idx_org_api_key_active", "api_key", "is_active"),
    )


class User(Base):
    """User model with organization-based multi-tenancy."""
    
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    email = Column(String(255), nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    is_admin = Column(Boolean, default=False, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    organization = relationship("Organization", back_populates="users")
    
    # Multi-tenant constraints and indexes
    __table_args__ = (
        UniqueConstraint("email", "organization_id", name="uq_user_email_org"),
        Index("idx_user_org_email", "organization_id", "email"),
        Index("idx_user_org_active", "organization_id", "is_active"),
        Index("idx_user_org_admin", "organization_id", "is_admin"),
        Index("idx_user_email_verified", "email_verified", "organization_id"),
    )


class AdminUser(Base):
    """System admin user model."""
    
    __tablename__ = "admin_users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    username = Column(String(100), nullable=False, unique=True, index=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    is_super_admin = Column(Boolean, default=False, nullable=False)
    require_password_change = Column(Boolean, default=False, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    last_password_change = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Indexes
    __table_args__ = (
        Index("idx_admin_username_active", "username", "is_active"),
        Index("idx_admin_email_active", "email", "is_active"),
    )


class DataGenerator:
    """Comprehensive test data generator."""
    
    def __init__(self):
        self.session: Optional[Session] = None
        
        # Configuration matching specifications
        self.config = {
            "organizations": {
                "min": 75, "max": 100,
                "active_percentage": 0.85
            },
            "users": {
                "min": 1000, "max": 1500,
                "min_per_org": 5, "max_per_org": 50,
                "active_percentage": 0.80,
                "admin_percentage": 0.15
            },
            "admin_users": {
                "min": 8, "max": 12,
                "super_admin_count": 2
            },
            "temporal": {
                "start_date": datetime.now() - timedelta(days=730),
                "growth_pattern": "realistic"
            }
        }
        
        # Industry distribution (matches specifications)
        self.industries = {
            "Technology": 0.25,
            "Healthcare": 0.15,
            "Financial Services": 0.15,
            "E-commerce": 0.12,
            "Manufacturing": 0.10,
            "Education": 0.08,
            "Consulting": 0.06,
            "Media": 0.04,
            "Non-profit": 0.03,
            "Other": 0.02
        }
        
        # Email domain distribution (realistic)
        self.email_domains = {
            "gmail.com": 0.20,
            "outlook.com": 0.10, 
            "yahoo.com": 0.08,
            "hotmail.com": 0.07,
            "company": 0.40,  # Company domains derived from org names
            "other": 0.15     # Regional and other providers
        }
        
        self.other_domains = [
            "icloud.com", "aol.com", "live.com", "mail.com", "protonmail.com",
            "yandex.ru", "qq.com", "naver.com", "web.de", "orange.fr", 
            "libero.it", "tutanota.com", "fastmail.com"
        ]
    
    def __enter__(self):
        self.session = SessionLocal()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            if exc_type:
                logger.error(f"Error occurred: {exc_val}")
                self.session.rollback()
            self.session.close()
    
    def validate_database(self) -> bool:
        """Validate database connection and tables."""
        try:
            # Test connection
            self.session.execute("SELECT 1")
            logger.info("✅ Database connection successful")
            
            # Create tables if they don't exist
            Base.metadata.create_all(bind=engine)
            logger.info("✅ Database tables verified/created")
            
            # Check existing data
            org_count = self.session.query(func.count(Organization.id)).scalar() or 0
            user_count = self.session.query(func.count(User.id)).scalar() or 0
            admin_count = self.session.query(func.count(AdminUser.id)).scalar() or 0
            
            logger.info(f"Current data - Organizations: {org_count}, Users: {user_count}, Admins: {admin_count}")
            
            if org_count > 0 or user_count > 0 or admin_count > 0:
                response = input("Existing data found. Add more data? (y/N): ")
                if response.lower() != 'y':
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Database validation failed: {e}")
            return False
    
    def generate_company_name(self, industry: str) -> str:
        """Generate industry-appropriate company name."""
        industry_patterns = {
            "Technology": {
                "suffixes": ["Tech", "Systems", "Solutions", "Labs", "Digital", "AI", "Cloud", "Data"],
                "prefixes": ["Smart", "Next", "Future", "Quantum", "Cyber", "Neural", "Meta"],
                "keywords": ["Innovation", "Platform", "Engine", "Hub", "Network", "Studio"]
            },
            "Healthcare": {
                "suffixes": ["Health", "Medical", "Care", "Clinic", "Hospital", "Pharma", "Bio"],
                "prefixes": ["Life", "Vital", "Prime", "Care", "Health", "Med", "Bio"],
                "keywords": ["Systems", "Group", "Associates", "Partners", "Institute"]
            },
            "Financial Services": {
                "suffixes": ["Capital", "Finance", "Bank", "Investment", "Wealth", "Asset", "Fund"],
                "prefixes": ["Prime", "First", "Global", "Strategic", "Elite", "Premier"],
                "keywords": ["Management", "Group", "Partners", "Advisory", "Holdings"]
            },
            "E-commerce": {
                "suffixes": ["Market", "Store", "Shop", "Retail", "Commerce", "Trade", "Direct"],
                "prefixes": ["Quick", "Smart", "Global", "Direct", "Prime", "Express"],
                "keywords": ["Solutions", "Platform", "Network", "Hub", "Exchange"]
            },
            "Manufacturing": {
                "suffixes": ["Manufacturing", "Industries", "Corp", "Works", "Production"],
                "prefixes": ["Advanced", "Precision", "Global", "Premier", "Elite"],
                "keywords": ["Systems", "Solutions", "Group", "International", "Enterprises"]
            }
        }
        
        if industry in industry_patterns:
            pattern = industry_patterns[industry]
            strategy = random.choice(["prefix_keyword", "keyword_suffix", "simple_suffix", "founder_name"])
            
            if strategy == "prefix_keyword":
                prefix = random.choice(pattern["prefixes"])
                keyword = random.choice(pattern["keywords"])
                return f"{prefix} {keyword}"
            elif strategy == "keyword_suffix":
                keyword = random.choice(pattern["keywords"])
                suffix = random.choice(pattern["suffixes"])
                return f"{keyword} {suffix}"
            elif strategy == "simple_suffix":
                base = fake.company().split()[0]
                suffix = random.choice(pattern["suffixes"])
                return f"{base} {suffix}"
            else:  # founder_name
                founder = fake.last_name()
                suffix = random.choice(pattern["suffixes"])
                return f"{founder} {suffix}"
        
        return fake.company()
    
    def get_email_domain(self, org_name: str = None) -> str:
        """Get realistic email domain based on distribution."""
        rand = random.random()
        cumulative = 0
        
        for domain, prob in self.email_domains.items():
            cumulative += prob
            if rand <= cumulative:
                if domain == "company" and org_name:
                    # Generate company domain
                    base = org_name.lower().replace(" ", "").replace("-", "")
                    base = "".join(c for c in base if c.isalnum())[:20]
                    return f"{base}.com"
                elif domain == "other":
                    return random.choice(self.other_domains)
                else:
                    return domain
        
        return "gmail.com"
    
    def generate_realistic_dates(self, count: int) -> List[datetime]:
        """Generate realistic creation dates with growth patterns."""
        dates = []
        start_date = self.config["temporal"]["start_date"]
        end_date = datetime.now()
        total_days = (end_date - start_date).days
        
        # Realistic growth simulation
        for i in range(count):
            # Exponential growth with seasonal variations
            progress = random.betavariate(2, 5)  # Bias toward recent dates
            base_date = start_date + timedelta(days=int(progress * total_days))
            
            # Seasonal adjustments (higher activity in Q1 and Q3)
            month = base_date.month
            seasonal_factor = random.uniform(-15, 15) if month in [1, 2, 3, 9, 10, 11] else random.uniform(-5, 5)
            
            # Weekend reduction
            weekday = base_date.weekday()
            if weekday >= 5:  # Weekend
                seasonal_factor -= random.uniform(0, 30)
            
            final_date = base_date + timedelta(days=int(seasonal_factor))
            final_date = max(start_date, min(final_date, end_date))
            
            # Add random time (business hours bias)
            time_offset = timedelta(
                hours=random.randint(8, 18),
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )
            
            dates.append(final_date + time_offset)
        
        return sorted(dates)
    
    def generate_organizations(self) -> List[Dict]:
        """Generate organization data matching specifications."""
        logger.info("🏢 Generating organizations...")
        
        org_count = random.randint(self.config["organizations"]["min"], 
                                 self.config["organizations"]["max"])
        
        # Generate creation dates
        creation_dates = self.generate_realistic_dates(org_count)
        
        # Distribute across industries
        industries = []
        for industry, percentage in self.industries.items():
            count = int(org_count * percentage)
            industries.extend([industry] * count)
        
        # Fill remaining slots
        while len(industries) < org_count:
            industries.append(random.choice(list(self.industries.keys())))
        
        random.shuffle(industries)
        
        organizations = []
        used_names = set()
        
        with tqdm(total=org_count, desc="Creating organizations") as pbar:
            for i in range(org_count):
                industry = industries[i]
                created_at = creation_dates[i]
                
                # Generate unique company name
                name = self.generate_company_name(industry)
                attempt = 0
                original_name = name
                while name in used_names:
                    attempt += 1
                    name = f"{original_name} {attempt}"
                used_names.add(name)
                
                # Generate API credentials
                api_key = generate_api_key()
                api_secret = generate_api_secret()
                api_secret_hash = hash_password(api_secret)
                
                # Generate description (70% have descriptions)
                descriptions = [
                    f"Leading {industry.lower()} company focused on innovation and customer success.",
                    f"Established {industry.lower()} organization serving global markets with excellence.",
                    f"Dynamic {industry.lower()} company committed to driving industry transformation.",
                    f"Premier {industry.lower()} solutions provider with proven track record.",
                    f"Forward-thinking {industry.lower()} enterprise delivering cutting-edge solutions."
                ]
                description = random.choice(descriptions) if random.random() < 0.7 else None
                
                # Status (85% active as per specs)
                is_active = random.random() < self.config["organizations"]["active_percentage"]
                
                org_data = {
                    "id": uuid4(),
                    "name": name,
                    "api_key": api_key,
                    "api_secret_hash": api_secret_hash,
                    "description": description,
                    "is_active": is_active,
                    "created_at": created_at,
                    "updated_at": created_at,
                    "_industry": industry  # For internal tracking
                }
                
                organizations.append(org_data)
                pbar.update(1)
        
        logger.info(f"Generated {len(organizations)} organizations")
        return organizations
    
    def generate_users(self, organizations: List[Dict]) -> List[Dict]:
        """Generate user data matching specifications."""
        logger.info("👥 Generating users...")
        
        # Use only active organizations for user assignment
        active_orgs = [org for org in organizations if org["is_active"]]
        
        total_users = random.randint(self.config["users"]["min"], 
                                   self.config["users"]["max"])
        
        # Distribute users across organizations (5-50 per org)
        user_distribution = self.calculate_user_distribution(active_orgs, total_users)
        
        # Generate creation dates
        all_creation_dates = self.generate_realistic_dates(total_users)
        
        users = []
        date_index = 0
        
        with tqdm(total=total_users, desc="Creating users") as pbar:
            for org_data in active_orgs:
                org_user_count = user_distribution.get(str(org_data["id"]), 0)
                if org_user_count == 0:
                    continue
                
                # Assign creation dates to this org's users
                org_dates = all_creation_dates[date_index:date_index + org_user_count]
                date_index += org_user_count
                
                # Generate users for this organization
                org_emails = set()  # Track emails within org
                
                for created_at in org_dates:
                    user_data = self.generate_single_user(org_data, created_at, org_emails)
                    users.append(user_data)
                    pbar.update(1)
        
        # Fill any remaining users
        remaining = total_users - len(users)
        if remaining > 0:
            logger.info(f"Generating {remaining} additional users...")
            for i in range(remaining):
                org_data = random.choice(active_orgs)
                created_at = fake.date_time_between(start_date=self.config["temporal"]["start_date"])
                user_data = self.generate_single_user(org_data, created_at, set())
                users.append(user_data)
                pbar.update(1)
        
        logger.info(f"Generated {len(users)} users")
        return users
    
    def calculate_user_distribution(self, orgs: List[Dict], total_users: int) -> Dict[str, int]:
        """Calculate realistic user distribution across organizations."""
        distribution = {}
        
        # Sort organizations by age (older orgs tend to have more users)
        sorted_orgs = sorted(orgs, key=lambda x: x["created_at"])
        
        # Calculate weights using power law distribution
        weights = []
        for i, org in enumerate(sorted_orgs):
            # Age weight (older = higher weight)
            age_weight = (len(sorted_orgs) - i) / len(sorted_orgs)
            # Random factor
            random_weight = random.uniform(0.5, 1.5)
            # Industry weight (tech companies might be larger)
            industry_weight = 1.2 if org.get("_industry") == "Technology" else 1.0
            
            final_weight = age_weight * random_weight * industry_weight
            weights.append(final_weight)
        
        # Normalize and distribute users
        total_weight = sum(weights)
        remaining_users = total_users
        
        for i, org in enumerate(sorted_orgs[:-1]):
            user_count = int((weights[i] / total_weight) * total_users)
            
            # Apply constraints (5-50 users per org)
            user_count = max(self.config["users"]["min_per_org"], 
                           min(user_count, self.config["users"]["max_per_org"]))
            
            # Don't exceed remaining users
            user_count = min(user_count, remaining_users - len(sorted_orgs) + i + 1)
            
            distribution[str(org["id"])] = user_count
            remaining_users -= user_count
        
        # Last organization gets remaining users
        if sorted_orgs:
            last_org = sorted_orgs[-1]
            remaining_users = max(self.config["users"]["min_per_org"], remaining_users)
            distribution[str(last_org["id"])] = min(remaining_users, self.config["users"]["max_per_org"])
        
        return distribution
    
    def generate_single_user(self, org_data: Dict, created_at: datetime, 
                           existing_emails: set) -> Dict:
        """Generate single user data."""
        # Generate international name
        profile = fake.profile(fields=['name'])
        full_name = profile['name']
        name_parts = full_name.split()
        first_name = name_parts[0] if name_parts else ""
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
        
        # Generate unique email within organization
        email_domain = self.get_email_domain(org_data["name"])
        
        base_email = f"{first_name.lower()}.{last_name.lower()}".replace(" ", "")
        base_email = "".join(c for c in base_email if c.isalnum() or c == ".")
        email = f"{base_email}@{email_domain}"
        
        # Ensure uniqueness within organization
        counter = 1
        original_email = email
        while email in existing_emails:
            base, domain = original_email.split("@")
            email = f"{base}{counter}@{domain}"
            counter += 1
        existing_emails.add(email)
        
        # Generate secure password
        password = fake.password(length=16)
        password_hash = hash_password(password)
        
        # User status (80% active, 15% admin as per specs)
        is_active = random.random() < self.config["users"]["active_percentage"]
        is_admin = random.random() < self.config["users"]["admin_percentage"]
        
        # Email verification (90% of active users have verified emails)
        email_verified = is_active and random.random() < 0.9
        email_verified_at = (
            fake.date_time_between(start_date=created_at, 
                                 end_date=created_at + timedelta(days=7))
            if email_verified else None
        )
        
        # Last login patterns
        last_login_at = self.generate_last_login(created_at, is_active)
        
        return {
            "id": uuid4(),
            "email": email,
            "password_hash": password_hash,
            "organization_id": org_data["id"],
            "first_name": first_name,
            "last_name": last_name,
            "is_active": is_active,
            "is_admin": is_admin,
            "email_verified": email_verified,
            "email_verified_at": email_verified_at,
            "last_login_at": last_login_at,
            "created_at": created_at,
            "updated_at": created_at
        }
    
    def generate_last_login(self, created_at: datetime, is_active: bool) -> Optional[datetime]:
        """Generate realistic last login patterns."""
        if not is_active or random.random() > 0.8:  # 20% never logged in
            return None
        
        now = datetime.now()
        days_since_creation = (now - created_at).days
        
        if days_since_creation < 7:  # New users
            return fake.date_time_between(start_date=created_at, end_date=now)
        elif days_since_creation < 30:  # Recent users
            return fake.date_time_between(start_date=now - timedelta(days=7), end_date=now)
        else:  # Established users
            activity_level = random.random()
            if activity_level > 0.8:  # Very active (20%)
                return fake.date_time_between(start_date=now - timedelta(days=3), end_date=now)
            elif activity_level > 0.5:  # Moderately active (30%)
                return fake.date_time_between(start_date=now - timedelta(days=14), end_date=now)
            else:  # Less active (30%)
                return fake.date_time_between(start_date=now - timedelta(days=60), end_date=now)
    
    def generate_admin_users(self) -> List[Dict]:
        """Generate system admin users matching specifications."""
        logger.info("👑 Generating admin users...")
        
        admin_count = random.randint(self.config["admin_users"]["min"], 
                                   self.config["admin_users"]["max"])
        
        # Generate creation dates (admins created earlier, more controlled)
        admin_start_date = self.config["temporal"]["start_date"] - timedelta(days=30)
        creation_dates = self.generate_realistic_dates(admin_count)
        # Adjust to earlier dates for admins
        creation_dates = [date - timedelta(days=random.randint(30, 90)) for date in creation_dates]
        creation_dates.sort()
        
        admin_users = []
        used_usernames = set()
        used_emails = set()
        
        with tqdm(total=admin_count, desc="Creating admin users") as pbar:
            for i in range(admin_count):
                created_at = creation_dates[i]
                
                # Generate profile
                profile = fake.profile(fields=['name', 'mail'])
                full_name = profile['name']
                email = profile['mail']
                
                # Parse name
                name_parts = full_name.split()
                first_name = name_parts[0] if name_parts else ""
                last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
                
                # Generate unique username
                username = f"{first_name.lower()}.{last_name.lower()}".replace(" ", "")
                username = "".join(c for c in username if c.isalnum() or c == ".")
                
                counter = 1
                original_username = username
                while username in used_usernames:
                    username = f"{original_username}{counter}"
                    counter += 1
                used_usernames.add(username)
                
                # Generate unique email
                counter = 1
                original_email = email
                while email in used_emails:
                    base, domain = original_email.split("@")
                    email = f"{base}{counter}@{domain}"
                    counter += 1
                used_emails.add(email)
                
                # Generate secure password
                password = fake.password(length=20)
                password_hash = hash_password(password)
                
                # Super admin status (first N users as per specs)
                is_super_admin = i < self.config["admin_users"]["super_admin_count"]
                
                # Admin users are generally active
                is_active = True
                
                # Security settings
                require_password_change = random.random() < 0.1  # 10% need to change password
                
                # Last password change
                last_password_change = fake.date_time_between(
                    start_date=created_at,
                    end_date=created_at + timedelta(days=random.randint(1, 30))
                )
                
                # Last login (admins are very active)
                last_login_at = self.generate_last_login(created_at, True)
                if last_login_at and random.random() < 0.95:  # 95% of admins have recent login
                    last_login_at = fake.date_time_between(
                        start_date=datetime.now() - timedelta(days=7),
                        end_date=datetime.now()
                    )
                
                admin_data = {
                    "id": uuid4(),
                    "username": username,
                    "email": email,
                    "password_hash": password_hash,
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_active": is_active,
                    "is_super_admin": is_super_admin,
                    "require_password_change": require_password_change,
                    "last_login_at": last_login_at,
                    "last_password_change": last_password_change,
                    "created_at": created_at,
                    "updated_at": created_at
                }
                
                admin_users.append(admin_data)
                pbar.update(1)
        
        logger.info(f"Generated {len(admin_users)} admin users ({self.config['admin_users']['super_admin_count']} super admins)")
        return admin_users
    
    def save_to_database(self, organizations: List[Dict], users: List[Dict], 
                        admin_users: List[Dict]) -> bool:
        """Save all data to database with proper transaction handling."""
        try:
            logger.info("💾 Saving data to database...")
            
            # Save organizations first
            logger.info("Inserting organizations...")
            for org_data in tqdm(organizations, desc="Saving organizations"):
                # Remove internal fields
                model_data = {k: v for k, v in org_data.items() if not k.startswith("_")}
                org = Organization(**model_data)
                self.session.add(org)
            
            self.session.flush()
            
            # Save users
            logger.info("Inserting users...")
            for user_data in tqdm(users, desc="Saving users"):
                user = User(**user_data)
                self.session.add(user)
            
            self.session.flush()
            
            # Save admin users
            logger.info("Inserting admin users...")
            for admin_data in tqdm(admin_users, desc="Saving admin users"):
                admin = AdminUser(**admin_data)
                self.session.add(admin)
            
            self.session.flush()
            
            # Commit all changes
            logger.info("Committing transaction...")
            self.session.commit()
            
            logger.info("✅ All data saved successfully!")
            return True
            
        except Exception as e:
            logger.error(f"Database error: {e}", exc_info=True)
            self.session.rollback()
            return False
    
    def generate_summary_stats(self, organizations: List[Dict], users: List[Dict], 
                             admin_users: List[Dict]) -> Dict:
        """Generate comprehensive summary statistics."""
        # Basic counts
        stats = {
            "generation_timestamp": datetime.now().isoformat(),
            "organizations": {
                "total": len(organizations),
                "active": sum(1 for org in organizations if org["is_active"]),
                "inactive": sum(1 for org in organizations if not org["is_active"]),
            },
            "users": {
                "total": len(users),
                "active": sum(1 for user in users if user["is_active"]),
                "inactive": sum(1 for user in users if not user["is_active"]),
                "admin": sum(1 for user in users if user["is_admin"]),
                "verified": sum(1 for user in users if user["email_verified"]),
            },
            "admin_users": {
                "total": len(admin_users),
                "super_admin": sum(1 for admin in admin_users if admin["is_super_admin"]),
                "regular_admin": sum(1 for admin in admin_users if not admin["is_super_admin"]),
            }
        }
        
        # Calculate percentages
        if stats["organizations"]["total"] > 0:
            stats["organizations"]["active_percentage"] = (
                stats["organizations"]["active"] / stats["organizations"]["total"] * 100
            )
        
        if stats["users"]["total"] > 0:
            stats["users"]["active_percentage"] = stats["users"]["active"] / stats["users"]["total"] * 100
            stats["users"]["admin_percentage"] = stats["users"]["admin"] / stats["users"]["total"] * 100
            stats["users"]["verified_percentage"] = stats["users"]["verified"] / stats["users"]["total"] * 100
        
        # Industry distribution
        industry_count = {}
        for org in organizations:
            industry = org.get("_industry", "Unknown")
            industry_count[industry] = industry_count.get(industry, 0) + 1
        stats["organizations"]["by_industry"] = industry_count
        
        # User distribution per organization
        org_user_counts = {}
        for user in users:
            org_id = str(user["organization_id"])
            org_user_counts[org_id] = org_user_counts.get(org_id, 0) + 1
        
        if org_user_counts:
            stats["users"]["per_organization"] = {
                "min": min(org_user_counts.values()),
                "max": max(org_user_counts.values()),
                "avg": sum(org_user_counts.values()) / len(org_user_counts)
            }
        
        # Email domain distribution
        domain_counts = {}
        for user in users:
            domain = user["email"].split("@")[1]
            domain_counts[domain] = domain_counts.get(domain, 0) + 1
        
        # Top 10 domains
        sorted_domains = sorted(domain_counts.items(), key=lambda x: x[1], reverse=True)
        stats["users"]["email_domains"] = dict(sorted_domains[:10])
        
        return stats
    
    def print_summary(self, stats: Dict):
        """Print formatted summary report."""
        print("\n" + "="*70)
        print("🎉 COMPREHENSIVE TEST DATA GENERATION COMPLETED")
        print("="*70)
        
        # Summary statistics
        org_stats = stats["organizations"]
        user_stats = stats["users"]
        admin_stats = stats["admin_users"]
        
        print(f"\n📊 GENERATION SUMMARY:")
        print(f"   Organizations: {org_stats['total']:,} ({org_stats['active']:,} active, {org_stats.get('active_percentage', 0):.1f}%)")
        print(f"   Users: {user_stats['total']:,} ({user_stats['active']:,} active, {user_stats.get('active_percentage', 0):.1f}%)")
        print(f"   Admin Users (tenant): {user_stats['admin']:,} ({user_stats.get('admin_percentage', 0):.1f}%)")
        print(f"   System Admins: {admin_stats['total']:,} ({admin_stats['super_admin']:,} super admin)")
        print(f"   Verified Users: {user_stats['verified']:,} ({user_stats.get('verified_percentage', 0):.1f}%)")
        
        # User distribution
        if "per_organization" in user_stats:
            dist = user_stats["per_organization"]
            print(f"\n👥 USERS PER ORGANIZATION:")
            print(f"   Min: {dist['min']:,}, Max: {dist['max']:,}, Avg: {dist['avg']:.1f}")
        
        # Industry distribution
        if "by_industry" in org_stats:
            print(f"\n🏢 INDUSTRY DISTRIBUTION:")
            sorted_industries = sorted(org_stats["by_industry"].items(), 
                                     key=lambda x: x[1], reverse=True)
            for industry, count in sorted_industries:
                percentage = (count / org_stats["total"] * 100) if org_stats["total"] > 0 else 0
                print(f"   {industry}: {count:,} ({percentage:.1f}%)")
        
        # Email domain distribution
        if "email_domains" in user_stats:
            print(f"\n📧 TOP EMAIL DOMAINS:")
            for domain, count in list(user_stats["email_domains"].items())[:5]:
                percentage = (count / user_stats["total"] * 100) if user_stats["total"] > 0 else 0
                print(f"   {domain}: {count:,} ({percentage:.1f}%)")
        
        print(f"\n⏱️  Generation completed at: {stats['generation_timestamp']}")
        print("="*70)


def main():
    """Main execution function."""
    print("🚀 Multi-Tenant SaaS Platform - Comprehensive Test Data Generator")
    print("="*70)
    
    print("\n📋 SPECIFICATIONS:")
    print("   • Organizations: 75-100 (85% active, realistic industry distribution)")
    print("   • Users: 1000-1500 (80% active, 15% admin, 5-50 per org)")
    print("   • Admin Users: 8-12 (2 super admin)")
    print("   • Time Period: 2 years with realistic growth patterns")
    print("   • International names, realistic email domains, secure credentials")
    
    # Confirm execution
    response = input(f"\nProceed with data generation? (y/N): ")
    if response.lower() != 'y':
        print("Data generation cancelled.")
        return 0
    
    try:
        with DataGenerator() as generator:
            # Validate database
            if not generator.validate_database():
                logger.error("Database validation failed")
                return 1
            
            # Generate all data
            logger.info("Starting comprehensive data generation...")
            organizations = generator.generate_organizations()
            users = generator.generate_users(organizations)
            admin_users = generator.generate_admin_users()
            
            # Save to database
            if generator.save_to_database(organizations, users, admin_users):
                # Generate statistics and summary
                stats = generator.generate_summary_stats(organizations, users, admin_users)
                generator.print_summary(stats)
                
                # Save detailed report
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                report_file = f"comprehensive_data_report_{timestamp}.json"
                
                with open(report_file, 'w', encoding='utf-8') as f:
                    json.dump(stats, f, indent=2, ensure_ascii=False, default=str)
                
                print(f"\n📄 Detailed report saved to: {report_file}")
                print("✅ Data generation completed successfully!")
                return 0
            else:
                logger.error("Failed to save data to database")
                return 1
    
    except KeyboardInterrupt:
        print("\n⏹️ Data generation interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Fatal error during generation: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())