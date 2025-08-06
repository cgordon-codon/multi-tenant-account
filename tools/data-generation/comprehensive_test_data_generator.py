#!/usr/bin/env python3
"""
Comprehensive Test Data Generation Script for Multi-Tenant SaaS Platform

This script generates realistic test data following the specifications:
- Organizations (75-100 records) with realistic company names and API credentials
- Users (1000-1500 records) with international names and proper distribution
- Admin Users (8-12 records) with system administration privileges

Features:
- Realistic temporal patterns and growth simulation
- Proper foreign key relationships and constraints
- International character support and diverse naming
- Bcrypt password hashing and secure API key generation
- Progress tracking and validation
- Rollback capabilities on error
"""

import os
import sys
import logging
import secrets
import random
import string
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any
from pathlib import Path
from dataclasses import dataclass
from uuid import uuid4
import json

import bcrypt
import pandas as pd
from faker import Faker
from faker.providers import internet, company, person
from sqlalchemy import create_engine, text, func
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from tqdm import tqdm

# Import application models and utilities
try:
    from app.models import Organization, User, AdminUser, Base
    from app.core import (
        get_db, hash_password, generate_api_key, generate_api_secret, 
        hash_secret, settings, engine
    )
    from app.env_config import get_config
except ImportError as e:
    print(f"Error importing application modules: {e}")
    print("Please ensure the script is run from the backend directory")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('data_generation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize multi-locale Faker for international data
fake = Faker([
    'en_US', 'en_GB', 'es_ES', 'fr_FR', 'de_DE', 'it_IT', 
    'pt_BR', 'ja_JP', 'ko_KR', 'zh_CN', 'ru_RU', 'ar_SA'
])

@dataclass
class GenerationConfig:
    """Configuration for data generation parameters."""
    
    # Organization settings
    min_organizations: int = 75
    max_organizations: int = 100
    org_active_percentage: float = 0.85
    
    # User settings
    min_users: int = 1000
    max_users: int = 1500
    min_users_per_org: int = 5
    max_users_per_org: int = 50
    user_active_percentage: float = 0.80
    admin_user_percentage: float = 0.15
    
    # Admin user settings
    min_admin_users: int = 8
    max_admin_users: int = 12
    super_admin_count: int = 2
    
    # Temporal settings
    data_start_date: datetime = datetime.now() - timedelta(days=730)  # 2 years ago
    growth_pattern: str = "realistic"  # "linear", "exponential", "realistic"
    
    # Industry distribution for organizations
    industries: Dict[str, float] = None
    
    def __post_init__(self):
        if self.industries is None:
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


class IndustryDataProvider:
    """Provides industry-specific company names and characteristics."""
    
    INDUSTRY_PATTERNS = {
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
            "suffixes": ["Manufacturing", "Industries", "Corp", "Works", "Production", "Factory"],
            "prefixes": ["Advanced", "Precision", "Global", "Premier", "Elite", "Master"],
            "keywords": ["Systems", "Solutions", "Group", "International", "Enterprises"]
        }
    }
    
    @classmethod
    def generate_company_name(cls, industry: str) -> str:
        """Generate a realistic company name for the given industry."""
        if industry in cls.INDUSTRY_PATTERNS:
            pattern = cls.INDUSTRY_PATTERNS[industry]
            
            # Choose generation strategy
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
        else:
            # Fallback to faker company name
            return fake.company()


class EmailDomainProvider:
    """Provides realistic email domain distribution."""
    
    DOMAIN_DISTRIBUTION = {
        # Company domains (40%)
        "company": 0.40,
        # Major providers (45%)
        "gmail.com": 0.20,
        "outlook.com": 0.10,
        "yahoo.com": 0.08,
        "hotmail.com": 0.07,
        # Regional and other providers (15%)
        "yandex.ru": 0.02,
        "qq.com": 0.02,
        "naver.com": 0.01,
        "gmail.co.uk": 0.01,
        "web.de": 0.01,
        "orange.fr": 0.01,
        "libero.it": 0.01,
        "protonmail.com": 0.01,
        "tutanota.com": 0.005,
        "fastmail.com": 0.005,
        "other": 0.04
    }
    
    OTHER_DOMAINS = [
        "icloud.com", "aol.com", "live.com", "mail.com", "zoho.com",
        "gmx.com", "seznam.cz", "t-online.de", "alice.it", "terra.com.br"
    ]
    
    @classmethod
    def get_email_domain(cls, organization_name: Optional[str] = None) -> str:
        """Get a realistic email domain based on distribution."""
        rand = random.random()
        cumulative = 0
        
        for domain, probability in cls.DOMAIN_DISTRIBUTION.items():
            cumulative += probability
            if rand <= cumulative:
                if domain == "company" and organization_name:
                    # Generate company domain
                    base = organization_name.lower().replace(" ", "").replace("-", "")
                    base = "".join(c for c in base if c.isalnum())[:20]
                    return f"{base}.com"
                elif domain == "other":
                    return random.choice(cls.OTHER_DOMAINS)
                else:
                    return domain
        
        return "gmail.com"  # Fallback


class TemporalPatternGenerator:
    """Generates realistic temporal patterns for user registration and activity."""
    
    @staticmethod
    def generate_creation_dates(count: int, start_date: datetime, 
                              pattern: str = "realistic") -> List[datetime]:
        """Generate realistic creation dates with specified growth pattern."""
        end_date = datetime.now()
        total_days = (end_date - start_date).days
        
        if pattern == "linear":
            # Linear growth
            dates = [
                start_date + timedelta(days=int(i * total_days / count))
                for i in range(count)
            ]
        elif pattern == "exponential":
            # Exponential growth (more recent dates)
            exponential_values = np.random.exponential(scale=0.3, size=count)
            exponential_values = np.clip(exponential_values, 0, 1)
            dates = [
                start_date + timedelta(days=int(val * total_days))
                for val in sorted(exponential_values)
            ]
        else:  # realistic
            # Realistic growth with seasonal variations and some randomness
            dates = []
            current_date = start_date
            
            # Simulate growth spurts and quiet periods
            daily_growth_rates = []
            for day in range(total_days):
                # Base growth rate
                base_rate = count / total_days
                
                # Seasonal multiplier (higher in Q1 and Q3)
                month = (start_date + timedelta(days=day)).month
                seasonal_mult = 1.2 if month in [1, 2, 3, 9, 10, 11] else 0.8
                
                # Random variation
                random_mult = random.uniform(0.5, 2.0)
                
                # Weekend reduction
                weekday = (start_date + timedelta(days=day)).weekday()
                weekend_mult = 0.3 if weekday >= 5 else 1.0
                
                daily_rate = base_rate * seasonal_mult * random_mult * weekend_mult
                daily_growth_rates.append(max(0, daily_rate))
            
            # Distribute registrations based on growth rates
            total_weight = sum(daily_growth_rates)
            normalized_rates = [rate / total_weight * count for rate in daily_growth_rates]
            
            for day, rate in enumerate(normalized_rates):
                registrations_today = int(random.poisson(rate))
                for _ in range(registrations_today):
                    if len(dates) < count:
                        # Add some random time within the day
                        time_offset = timedelta(
                            hours=random.randint(0, 23),
                            minutes=random.randint(0, 59),
                            seconds=random.randint(0, 59)
                        )
                        dates.append(start_date + timedelta(days=day) + time_offset)
            
            # Ensure we have exactly the right count
            while len(dates) < count:
                dates.append(fake.date_time_between(start_date=start_date, end_date=end_date))
            dates = dates[:count]
            dates.sort()
        
        return dates
    
    @staticmethod
    def generate_last_login_dates(creation_dates: List[datetime], 
                                active_percentage: float = 0.8) -> List[Optional[datetime]]:
        """Generate realistic last login dates based on user activity patterns."""
        login_dates = []
        now = datetime.now()
        
        for created_at in creation_dates:
            if random.random() > active_percentage:
                # Inactive user - no recent login or very old login
                if random.random() < 0.5:
                    login_dates.append(None)  # Never logged in
                else:
                    # Old login (more than 90 days ago)
                    old_login = fake.date_time_between(
                        start_date=created_at,
                        end_date=min(now - timedelta(days=90), now)
                    )
                    login_dates.append(old_login)
            else:
                # Active user - recent login with realistic patterns
                days_since_creation = (now - created_at).days
                
                if days_since_creation < 7:
                    # New user - likely to have logged in recently
                    last_login = fake.date_time_between(
                        start_date=created_at,
                        end_date=now
                    )
                elif days_since_creation < 30:
                    # Recent user - active within last week
                    last_login = fake.date_time_between(
                        start_date=now - timedelta(days=7),
                        end_date=now
                    )
                else:
                    # Established user - varied activity
                    activity_score = random.random()
                    if activity_score > 0.8:  # Very active
                        last_login = fake.date_time_between(
                            start_date=now - timedelta(days=3),
                            end_date=now
                        )
                    elif activity_score > 0.5:  # Moderately active
                        last_login = fake.date_time_between(
                            start_date=now - timedelta(days=14),
                            end_date=now
                        )
                    else:  # Less active
                        last_login = fake.date_time_between(
                            start_date=now - timedelta(days=60),
                            end_date=now
                        )
                
                login_dates.append(last_login)
        
        return login_dates


class ComprehensiveDataGenerator:
    """Main data generation class with validation and rollback capabilities."""
    
    def __init__(self, config: GenerationConfig = None):
        self.config = config or GenerationConfig()
        self.session: Optional[Session] = None
        self.generated_data = {
            "organizations": [],
            "users": [],
            "admin_users": []
        }
        self.stats = {}
        
    def __enter__(self):
        """Context manager entry - create database session."""
        self.session = next(get_db())
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup session."""
        if self.session:
            if exc_type:
                logger.error(f"Error occurred: {exc_val}")
                logger.info("Rolling back transaction...")
                self.session.rollback()
            self.session.close()
        
        return False  # Don't suppress exceptions
    
    def validate_preconditions(self) -> bool:
        """Validate that the database is ready for data generation."""
        try:
            # Test database connection
            self.session.execute(text("SELECT 1"))
            
            # Check if tables exist
            result = self.session.execute(text("""
                SELECT table_name FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('organizations', 'users', 'admin_users')
            """))
            
            existing_tables = [row[0] for row in result.fetchall()]
            required_tables = ['organizations', 'users', 'admin_users']
            
            missing_tables = set(required_tables) - set(existing_tables)
            if missing_tables:
                logger.error(f"Missing required tables: {missing_tables}")
                return False
            
            # Check current data counts
            org_count = self.session.query(func.count(Organization.id)).scalar()
            user_count = self.session.query(func.count(User.id)).scalar()
            admin_count = self.session.query(func.count(AdminUser.id)).scalar()
            
            logger.info(f"Current data counts - Organizations: {org_count}, Users: {user_count}, Admins: {admin_count}")
            
            if org_count > 0 or user_count > 0:
                response = input("Existing data found. Continue and add more data? (y/N): ")
                if response.lower() != 'y':
                    logger.info("Data generation cancelled by user")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Precondition validation failed: {e}")
            return False
    
    def generate_organizations(self) -> List[Dict]:
        """Generate realistic organization data."""
        logger.info("Generating organizations...")
        
        org_count = random.randint(self.config.min_organizations, self.config.max_organizations)
        organizations = []
        
        # Generate creation dates with realistic growth pattern
        creation_dates = TemporalPatternGenerator.generate_creation_dates(
            count=org_count,
            start_date=self.config.data_start_date,
            pattern=self.config.growth_pattern
        )
        
        # Distribute organizations across industries
        industries = []
        for industry, percentage in self.config.industries.items():
            count = int(org_count * percentage)
            industries.extend([industry] * count)
        
        # Fill remaining with random selection
        while len(industries) < org_count:
            industries.append(random.choice(list(self.config.industries.keys())))
        
        random.shuffle(industries)
        
        with tqdm(total=org_count, desc="Creating organizations") as pbar:
            for i in range(org_count):
                industry = industries[i]
                created_at = creation_dates[i]
                
                # Generate company name based on industry
                name = IndustryDataProvider.generate_company_name(industry)
                
                # Ensure unique name
                attempt = 0
                original_name = name
                while any(org["name"] == name for org in organizations):
                    attempt += 1
                    name = f"{original_name} {attempt}"
                
                # Generate API credentials
                api_key = generate_api_key()
                api_secret = generate_api_secret()
                api_secret_hash = hash_secret(api_secret)
                
                # Generate description
                descriptions = [
                    f"Leading {industry.lower()} company focused on innovation and excellence.",
                    f"Established {industry.lower()} organization serving global markets.",
                    f"Dynamic {industry.lower()} company committed to customer success.",
                    f"Premier {industry.lower()} solutions provider with proven expertise.",
                    f"Forward-thinking {industry.lower()} company driving industry transformation."
                ]
                
                description = random.choice(descriptions) if random.random() < 0.7 else None
                
                # Determine active status
                is_active = random.random() < self.config.org_active_percentage
                
                org_data = {
                    "id": uuid4(),
                    "name": name,
                    "api_key": api_key,
                    "api_secret_hash": api_secret_hash,
                    "description": description,
                    "is_active": is_active,
                    "created_at": created_at,
                    "updated_at": created_at,
                    "industry": industry  # Store for user generation
                }
                
                organizations.append(org_data)
                pbar.update(1)
        
        self.generated_data["organizations"] = organizations
        logger.info(f"Generated {len(organizations)} organizations")
        return organizations
    
    def generate_users(self, organizations: List[Dict]) -> List[Dict]:
        """Generate realistic user data for organizations."""
        logger.info("Generating users...")
        
        # Filter active organizations for user generation
        active_orgs = [org for org in organizations if org["is_active"]]
        
        total_users = random.randint(self.config.min_users, self.config.max_users)
        users = []
        
        # Distribute users across organizations with realistic patterns
        user_distribution = self._calculate_user_distribution(active_orgs, total_users)
        
        all_creation_dates = TemporalPatternGenerator.generate_creation_dates(
            count=total_users,
            start_date=self.config.data_start_date,
            pattern=self.config.growth_pattern
        )
        
        date_index = 0
        
        with tqdm(total=total_users, desc="Creating users") as pbar:
            for org_data in active_orgs:
                org_user_count = user_distribution.get(org_data["id"], 0)
                if org_user_count == 0:
                    continue
                
                # Get creation dates for this organization's users
                org_creation_dates = all_creation_dates[date_index:date_index + org_user_count]
                date_index += org_user_count
                
                # Generate last login dates
                last_login_dates = TemporalPatternGenerator.generate_last_login_dates(
                    org_creation_dates, self.config.user_active_percentage
                )
                
                for i in range(org_user_count):
                    user_data = self._generate_single_user(
                        org_data, 
                        org_creation_dates[i],
                        last_login_dates[i]
                    )
                    users.append(user_data)
                    pbar.update(1)
        
        # Fill remaining users if needed
        remaining_count = total_users - len(users)
        if remaining_count > 0:
            logger.info(f"Generating {remaining_count} additional users for random organizations")
            for i in range(remaining_count):
                org_data = random.choice(active_orgs)
                creation_date = all_creation_dates[date_index + i] if date_index + i < len(all_creation_dates) else fake.date_time_between(start_date=self.config.data_start_date)
                last_login = TemporalPatternGenerator.generate_last_login_dates([creation_date], self.config.user_active_percentage)[0]
                
                user_data = self._generate_single_user(org_data, creation_date, last_login)
                users.append(user_data)
                pbar.update(1)
        
        self.generated_data["users"] = users
        logger.info(f"Generated {len(users)} users across {len(active_orgs)} organizations")
        return users
    
    def _calculate_user_distribution(self, organizations: List[Dict], total_users: int) -> Dict[str, int]:
        """Calculate realistic user distribution across organizations."""
        distribution = {}
        
        # Sort organizations by creation date (older orgs tend to have more users)
        sorted_orgs = sorted(organizations, key=lambda x: x["created_at"])
        
        # Use a power law distribution for organization sizes
        weights = []
        for i, org in enumerate(sorted_orgs):
            # Older organizations get higher weight
            age_weight = (len(sorted_orgs) - i) / len(sorted_orgs)
            # Add some randomness
            random_weight = random.uniform(0.5, 1.5)
            # Industry weight (tech companies might have more users)
            industry_weight = 1.2 if org.get("industry") == "Technology" else 1.0
            
            weights.append(age_weight * random_weight * industry_weight)
        
        # Normalize weights
        total_weight = sum(weights)
        normalized_weights = [w / total_weight for w in weights]
        
        # Distribute users
        remaining_users = total_users
        for i, org in enumerate(sorted_orgs[:-1]):  # All except last
            user_count = int(normalized_weights[i] * total_users)
            user_count = max(self.config.min_users_per_org, 
                           min(user_count, self.config.max_users_per_org))
            user_count = min(user_count, remaining_users - len(sorted_orgs) + i + 1)
            
            distribution[org["id"]] = user_count
            remaining_users -= user_count
        
        # Give remaining users to last organization
        if sorted_orgs:
            last_org = sorted_orgs[-1]
            distribution[last_org["id"]] = max(self.config.min_users_per_org, remaining_users)
        
        return distribution
    
    def _generate_single_user(self, org_data: Dict, created_at: datetime, 
                            last_login_at: Optional[datetime]) -> Dict:
        """Generate a single user's data."""
        # Generate realistic names with international support
        profile = fake.profile(fields=['name', 'sex'])
        full_name = profile['name']
        
        # Split name into first and last
        name_parts = full_name.split()
        first_name = name_parts[0] if name_parts else ""
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
        
        # Generate email
        email_domain = EmailDomainProvider.get_email_domain(org_data["name"])
        
        # Create email from name
        base_email = f"{first_name.lower()}.{last_name.lower()}".replace(" ", "")
        base_email = "".join(c for c in base_email if c.isalnum() or c == ".")
        email = f"{base_email}@{email_domain}"
        
        # Ensure unique email within organization
        existing_emails = [
            user["email"] for user in self.generated_data["users"] 
            if user["organization_id"] == org_data["id"]
        ]
        
        counter = 1
        original_email = email
        while email in existing_emails:
            base, domain = original_email.split("@")
            email = f"{base}{counter}@{domain}"
            counter += 1
        
        # Generate password hash
        password = fake.password(length=16)
        password_hash = hash_password(password)
        
        # Determine user status
        is_active = random.random() < self.config.user_active_percentage
        is_admin = random.random() < self.config.admin_user_percentage
        
        # Email verification (most active users have verified emails)
        email_verified = is_active and random.random() < 0.9
        email_verified_at = (
            fake.date_time_between(start_date=created_at, end_date=created_at + timedelta(days=7))
            if email_verified else None
        )
        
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
    
    def generate_admin_users(self) -> List[Dict]:
        """Generate system admin users."""
        logger.info("Generating admin users...")
        
        admin_count = random.randint(self.config.min_admin_users, self.config.max_admin_users)
        admin_users = []
        
        # Generate creation dates (admins created earlier)
        admin_start_date = self.config.data_start_date - timedelta(days=30)
        creation_dates = TemporalPatternGenerator.generate_creation_dates(
            count=admin_count,
            start_date=admin_start_date,
            pattern="linear"  # More controlled for admin users
        )
        
        # Generate last login dates (admins are generally more active)
        last_login_dates = TemporalPatternGenerator.generate_last_login_dates(
            creation_dates, active_percentage=0.95
        )
        
        with tqdm(total=admin_count, desc="Creating admin users") as pbar:
            for i in range(admin_count):
                # Generate admin profile
                profile = fake.profile(fields=['name', 'mail'])
                full_name = profile['name']
                email = profile['mail']
                
                # Split name
                name_parts = full_name.split()
                first_name = name_parts[0] if name_parts else ""
                last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
                
                # Generate username from name
                username = f"{first_name.lower()}.{last_name.lower()}".replace(" ", "")
                username = "".join(c for c in username if c.isalnum() or c == ".")
                
                # Ensure unique username
                existing_usernames = [admin["username"] for admin in admin_users]
                counter = 1
                original_username = username
                while username in existing_usernames:
                    username = f"{original_username}{counter}"
                    counter += 1
                
                # Ensure unique email
                existing_emails = [admin["email"] for admin in admin_users]
                counter = 1
                original_email = email
                while email in existing_emails:
                    base, domain = original_email.split("@")
                    email = f"{base}{counter}@{domain}"
                    counter += 1
                
                # Generate secure password
                password = fake.password(length=20)
                password_hash = hash_password(password)
                
                # Determine super admin status (first N users)
                is_super_admin = i < self.config.super_admin_count
                
                # Admin users are generally active
                is_active = True
                
                # Password change policy
                require_password_change = random.random() < 0.1  # 10% need to change
                
                # Last password change
                last_password_change = fake.date_time_between(
                    start_date=creation_dates[i],
                    end_date=creation_dates[i] + timedelta(days=30)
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
                    "last_login_at": last_login_dates[i],
                    "last_password_change": last_password_change,
                    "created_at": creation_dates[i],
                    "updated_at": creation_dates[i]
                }
                
                admin_users.append(admin_data)
                pbar.update(1)
        
        self.generated_data["admin_users"] = admin_users
        logger.info(f"Generated {len(admin_users)} admin users ({self.config.super_admin_count} super admins)")
        return admin_users
    
    def save_to_database(self) -> bool:
        """Save all generated data to the database with transaction safety."""
        try:
            logger.info("Saving data to database...")
            
            # Save organizations first (parent table)
            logger.info("Inserting organizations...")
            for org_data in tqdm(self.generated_data["organizations"], desc="Saving organizations"):
                org = Organization(**{k: v for k, v in org_data.items() if k != "industry"})
                self.session.add(org)
            
            self.session.flush()  # Flush to get IDs but don't commit yet
            
            # Save users
            logger.info("Inserting users...")
            for user_data in tqdm(self.generated_data["users"], desc="Saving users"):
                user = User(**user_data)
                self.session.add(user)
            
            self.session.flush()
            
            # Save admin users
            logger.info("Inserting admin users...")
            for admin_data in tqdm(self.generated_data["admin_users"], desc="Saving admin users"):
                admin = AdminUser(**admin_data)
                self.session.add(admin)
            
            self.session.flush()
            
            # Commit transaction
            logger.info("Committing transaction...")
            self.session.commit()
            
            logger.info("✅ Data successfully saved to database!")
            return True
            
        except IntegrityError as e:
            logger.error(f"Database integrity error: {e}")
            self.session.rollback()
            return False
        except SQLAlchemyError as e:
            logger.error(f"Database error: {e}")
            self.session.rollback()
            return False
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            self.session.rollback()
            return False
    
    def generate_summary_stats(self) -> Dict[str, Any]:
        """Generate comprehensive summary statistics."""
        stats = {
            "generation_timestamp": datetime.now().isoformat(),
            "organizations": {
                "total": len(self.generated_data["organizations"]),
                "active": sum(1 for org in self.generated_data["organizations"] if org["is_active"]),
                "inactive": sum(1 for org in self.generated_data["organizations"] if not org["is_active"]),
            },
            "users": {
                "total": len(self.generated_data["users"]),
                "active": sum(1 for user in self.generated_data["users"] if user["is_active"]),
                "inactive": sum(1 for user in self.generated_data["users"] if not user["is_active"]),
                "admin": sum(1 for user in self.generated_data["users"] if user["is_admin"]),
                "verified": sum(1 for user in self.generated_data["users"] if user["email_verified"]),
            },
            "admin_users": {
                "total": len(self.generated_data["admin_users"]),
                "super_admin": sum(1 for admin in self.generated_data["admin_users"] if admin["is_super_admin"]),
                "regular_admin": sum(1 for admin in self.generated_data["admin_users"] if not admin["is_super_admin"]),
            }
        }
        
        # Industry distribution
        if self.generated_data["organizations"]:
            industry_count = {}
            for org in self.generated_data["organizations"]:
                industry = org.get("industry", "Unknown")
                industry_count[industry] = industry_count.get(industry, 0) + 1
            stats["organizations"]["by_industry"] = industry_count
        
        # User distribution by organization
        if self.generated_data["users"]:
            org_user_count = {}
            for user in self.generated_data["users"]:
                org_id = str(user["organization_id"])
                org_user_count[org_id] = org_user_count.get(org_id, 0) + 1
            
            stats["users"]["per_organization"] = {
                "min": min(org_user_count.values()) if org_user_count else 0,
                "max": max(org_user_count.values()) if org_user_count else 0,
                "avg": sum(org_user_count.values()) / len(org_user_count) if org_user_count else 0
            }
        
        # Email domain distribution
        if self.generated_data["users"]:
            domain_count = {}
            for user in self.generated_data["users"]:
                domain = user["email"].split("@")[1]
                domain_count[domain] = domain_count.get(domain, 0) + 1
            
            # Top 10 domains
            sorted_domains = sorted(domain_count.items(), key=lambda x: x[1], reverse=True)
            stats["users"]["email_domains"] = dict(sorted_domains[:10])
        
        self.stats = stats
        return stats
    
    def save_summary_report(self, filename: str = None) -> str:
        """Save a detailed summary report to file."""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"data_generation_report_{timestamp}.json"
        
        report = {
            "config": {
                "min_organizations": self.config.min_organizations,
                "max_organizations": self.config.max_organizations,
                "min_users": self.config.min_users,
                "max_users": self.config.max_users,
                "min_admin_users": self.config.min_admin_users,
                "max_admin_users": self.config.max_admin_users,
                "data_start_date": self.config.data_start_date.isoformat(),
                "growth_pattern": self.config.growth_pattern,
                "industries": self.config.industries
            },
            "statistics": self.stats
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📊 Summary report saved to: {filename}")
        return filename
    
    def print_summary(self):
        """Print a formatted summary to console."""
        print("\n" + "="*60)
        print("🎉 DATA GENERATION COMPLETED SUCCESSFULLY")
        print("="*60)
        
        if self.stats:
            print(f"\n📈 SUMMARY STATISTICS:")
            print(f"   Organizations: {self.stats['organizations']['total']:,} ({self.stats['organizations']['active']:,} active)")
            print(f"   Users:         {self.stats['users']['total']:,} ({self.stats['users']['active']:,} active, {self.stats['users']['admin']:,} admin)")
            print(f"   Admin Users:   {self.stats['admin_users']['total']:,} ({self.stats['admin_users']['super_admin']:,} super admin)")
            
            if 'per_organization' in self.stats['users']:
                user_dist = self.stats['users']['per_organization']
                print(f"\n👥 USERS PER ORGANIZATION:")
                print(f"   Min: {user_dist['min']:,}, Max: {user_dist['max']:,}, Avg: {user_dist['avg']:.1f}")
            
            if 'by_industry' in self.stats['organizations']:
                print(f"\n🏢 INDUSTRY DISTRIBUTION:")
                for industry, count in sorted(self.stats['organizations']['by_industry'].items(), key=lambda x: x[1], reverse=True):
                    print(f"   {industry}: {count:,}")
            
            if 'email_domains' in self.stats['users']:
                print(f"\n📧 TOP EMAIL DOMAINS:")
                for domain, count in list(self.stats['users']['email_domains'].items())[:5]:
                    print(f"   {domain}: {count:,}")
        
        print("\n" + "="*60)


def main():
    """Main function to run the data generation process."""
    print("🚀 Multi-Tenant SaaS Platform - Comprehensive Test Data Generator")
    print("="*70)
    
    # Configuration
    config = GenerationConfig()
    
    # Display configuration
    print(f"\n📋 GENERATION CONFIGURATION:")
    print(f"   Organizations: {config.min_organizations}-{config.max_organizations}")
    print(f"   Users: {config.min_users}-{config.max_users}")
    print(f"   Admin Users: {config.min_admin_users}-{config.max_admin_users}")
    print(f"   Data Period: {config.data_start_date.strftime('%Y-%m-%d')} to {datetime.now().strftime('%Y-%m-%d')}")
    print(f"   Growth Pattern: {config.growth_pattern}")
    
    # Confirm execution
    response = input(f"\nProceed with data generation? (y/N): ")
    if response.lower() != 'y':
        print("Data generation cancelled.")
        return
    
    try:
        # Generate data
        with ComprehensiveDataGenerator(config) as generator:
            # Validate preconditions
            if not generator.validate_preconditions():
                logger.error("Precondition validation failed. Aborting.")
                return
            
            # Generate all data
            organizations = generator.generate_organizations()
            users = generator.generate_users(organizations)
            admin_users = generator.generate_admin_users()
            
            # Save to database
            if generator.save_to_database():
                # Generate and save statistics
                stats = generator.generate_summary_stats()
                report_file = generator.save_summary_report()
                
                # Display summary
                generator.print_summary()
                
                print(f"\n📋 Detailed report saved to: {report_file}")
                print("✅ Data generation completed successfully!")
            else:
                logger.error("Failed to save data to database.")
                return 1
    
    except KeyboardInterrupt:
        print("\n\n⏹️ Data generation interrupted by user.")
        return 1
    except Exception as e:
        logger.error(f"Fatal error during data generation: {e}", exc_info=True)
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())