#!/usr/bin/env python3
"""
Simple Test Data Generator for Multi-Tenant SaaS Platform
Generates additional realistic test data for validation and demonstration.
"""

import os
import sys
import uuid
import bcrypt
import json
import random
import secrets
import string
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
import psycopg2
import psycopg2.extras
from faker import Faker

# Initialize Faker with multiple locales for international names
fake = Faker(['en_US', 'en_GB', 'fr_FR', 'de_DE', 'es_ES', 'it_IT', 'pt_BR', 'ja_JP'])

class SimpleTestDataGenerator:
    def __init__(self):
        self.conn = None
        self.industry_distribution = {
            'Technology': 25,
            'Healthcare': 15,
            'Financial Services': 15,
            'E-commerce': 12,
            'Manufacturing': 10,
            'Education': 8,
            'Consulting': 7,
            'Media & Entertainment': 5,
            'Other': 3
        }
        
    def connect_db(self):
        """Connect to PostgreSQL database"""
        try:
            self.conn = psycopg2.connect(
                host='localhost',
                port=5433,
                database='saas_db',
                user='saasuser',
                password='lua)1&MF>1.ei11D'
            )
            print("✅ Database connected successfully")
            return True
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            return False
    
    def close_db(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
    
    def generate_api_credentials(self) -> Tuple[str, str]:
        """Generate API key and secret"""
        api_key = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(64))
        api_secret = ''.join(secrets.choice(string.ascii_letters + string.digits + '_-') for _ in range(64))
        return api_key, api_secret
    
    def hash_password(self, password: str) -> str:
        """Hash password using bcrypt"""
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    def generate_organizations(self, count: int = 25) -> List[Dict]:
        """Generate realistic organization data"""
        organizations = []
        industries = []
        
        # Create industry list based on distribution
        for industry, percentage in self.industry_distribution.items():
            industries.extend([industry] * percentage)
        
        for i in range(count):
            industry = random.choice(industries)
            
            # Generate company name based on industry
            if industry == 'Technology':
                company_name = fake.company() + random.choice([' Tech', ' Systems', ' Solutions', ' Labs', ' Innovations'])
            elif industry == 'Healthcare':
                company_name = fake.company() + random.choice([' Health', ' Medical', ' Care', ' Clinic', ' Hospital'])
            elif industry == 'Financial Services':
                company_name = fake.company() + random.choice([' Financial', ' Capital', ' Bank', ' Investments', ' Credit'])
            else:
                company_name = fake.company()
            
            # Ensure unique company names
            company_name = f"{company_name} {fake.city()}"[:100]  # Limit length
            
            api_key, api_secret = self.generate_api_credentials()
            api_secret_hash = self.hash_password(api_secret)
            
            org = {
                'id': str(uuid.uuid4()),
                'name': company_name,
                'api_key': api_key,
                'api_secret_hash': api_secret_hash,
                'created_at': fake.date_time_between(start_date='-2y', end_date='now'),
                'industry': industry
            }
            
            organizations.append(org)
        
        return organizations
    
    def generate_users(self, organizations: List[Dict], users_per_org_range: Tuple[int, int] = (5, 50)) -> List[Dict]:
        """Generate realistic user data"""
        users = []
        
        # Domain distributions
        company_domains = ['company.com', 'corp.com', 'inc.com', 'ltd.com', 'group.com']
        major_domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com', 'icloud.com']
        regional_domains = ['orange.fr', 'web.de', 'yandex.ru', 'qq.com', 'naver.com']
        
        for org in organizations:
                
            users_count = random.randint(*users_per_org_range)
            org_domain = fake.domain_name()
            
            for i in range(users_count):
                # Generate international name
                first_name = fake.first_name()
                last_name = fake.last_name()
                
                # Email domain distribution: 40% company, 45% major, 15% regional
                domain_choice = random.choices(
                    ['company', 'major', 'regional'],
                    weights=[40, 45, 15],
                    k=1
                )[0]
                
                if domain_choice == 'company':
                    email_domain = org_domain
                elif domain_choice == 'major':
                    email_domain = random.choice(major_domains)
                else:
                    email_domain = random.choice(regional_domains)
                
                # Create unique email
                email_prefix = f"{first_name.lower()}.{last_name.lower()}{random.randint(1, 999)}"
                email = f"{email_prefix}@{email_domain}"[:255]  # Limit length
                
                # User role distribution: 80% active regular, 15% admin, 5% inactive
                role_choice = random.choices(
                    ['active', 'admin', 'inactive'],
                    weights=[80, 15, 5],
                    k=1
                )[0]
                
                is_active = role_choice != 'inactive'
                is_admin = role_choice == 'admin'
                
                # Generate realistic password (normally would be hashed on creation)
                password_hash = self.hash_password(f"{first_name.lower()}{random.randint(1000, 9999)}")
                
                # Registration timing (after org creation)
                min_date = max(org['created_at'], datetime.now() - timedelta(days=730))
                registration_date = fake.date_time_between(start_date=min_date, end_date='now')
                
                # Last login patterns
                if is_active:
                    last_login = fake.date_time_between(
                        start_date=registration_date,
                        end_date='now'
                    ) if random.random() > 0.1 else None  # 10% never logged in
                else:
                    last_login = None
                
                user = {
                    'id': str(uuid.uuid4()),
                    'email': email,
                    'password_hash': password_hash,
                    'organization_id': org['id'],
                    'first_name': first_name,
                    'last_name': last_name,
                    'is_active': is_active,
                    'is_admin': is_admin,
                    'email_verified': random.choice([True] * 70 + [False] * 30),  # 70% verified
                    'created_at': registration_date,
                    'updated_at': registration_date,
                    'last_login_at': last_login
                }
                
                users.append(user)
        
        return users
    
    def insert_organizations(self, organizations: List[Dict]) -> int:
        """Insert organizations into database"""
        cur = self.conn.cursor()
        inserted = 0
        
        for org in organizations:
            try:
                cur.execute("""
                    INSERT INTO organizations (
                        id, name, api_key, api_secret_hash, created_at, updated_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s
                    )
                """, (
                    org['id'], org['name'], org['api_key'], org['api_secret_hash'],
                    org['created_at'], org['created_at']
                ))
                inserted += 1
            except psycopg2.IntegrityError as e:
                if 'duplicate key' in str(e):
                    continue  # Skip duplicates
                else:
                    raise
        
        self.conn.commit()
        cur.close()
        return inserted
    
    def insert_users(self, users: List[Dict]) -> int:
        """Insert users into database"""
        cur = self.conn.cursor()
        inserted = 0
        
        for user in users:
            try:
                cur.execute("""
                    INSERT INTO users (
                        id, email, password_hash, organization_id, is_active, created_at, updated_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s
                    )
                """, (
                    user['id'], user['email'], user['password_hash'], user['organization_id'],
                    user['is_active'], user['created_at'], user['updated_at']
                ))
                inserted += 1
            except psycopg2.IntegrityError as e:
                if 'duplicate key' in str(e):
                    continue  # Skip duplicates
                else:
                    raise
        
        self.conn.commit()
        cur.close()
        return inserted
    
    def get_current_stats(self) -> Dict:
        """Get current database statistics"""
        cur = self.conn.cursor()
        
        stats = {}
        
        # Organization stats
        cur.execute("SELECT COUNT(*) FROM organizations")
        stats['active_organizations'] = cur.fetchone()[0]
        
        stats['inactive_organizations'] = 0
        
        # User stats
        cur.execute("SELECT COUNT(*) FROM users WHERE is_active = true")
        stats['active_users'] = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM users WHERE is_active = false")
        stats['inactive_users'] = cur.fetchone()[0]
        
        # Admin users not tracked in current schema
        stats['admin_users'] = 0
        
        # Users per organization distribution
        cur.execute("""
            SELECT organization_id, COUNT(*) as user_count 
            FROM users 
            GROUP BY organization_id 
            ORDER BY user_count DESC 
            LIMIT 10
        """)
        stats['top_organizations_by_users'] = cur.fetchall()
        
        cur.close()
        return stats
    
    def generate_test_data(self, org_count: int = 25, users_per_org_range: Tuple[int, int] = (5, 50)):
        """Main method to generate test data"""
        if not self.connect_db():
            return False
        
        try:
            print(f"🚀 Generating {org_count} organizations with {users_per_org_range[0]}-{users_per_org_range[1]} users each")
            
            # Get initial stats
            initial_stats = self.get_current_stats()
            print(f"📊 Initial data: {initial_stats['active_organizations']} orgs, {initial_stats['active_users']} users")
            
            # Generate organizations
            print("🏢 Generating organizations...")
            organizations = self.generate_organizations(org_count)
            org_inserted = self.insert_organizations(organizations)
            print(f"✅ Inserted {org_inserted} new organizations")
            
            # Generate users
            print("👥 Generating users...")
            users = self.generate_users(organizations, users_per_org_range)
            users_inserted = self.insert_users(users)
            print(f"✅ Inserted {users_inserted} new users")
            
            # Get final stats
            final_stats = self.get_current_stats()
            
            print("\n📈 GENERATION SUMMARY")
            print("=" * 50)
            print(f"Organizations: {initial_stats['active_organizations']} → {final_stats['active_organizations']} (+{final_stats['active_organizations'] - initial_stats['active_organizations']})")
            print(f"Users: {initial_stats['active_users']} → {final_stats['active_users']} (+{final_stats['active_users'] - initial_stats['active_users']})")
            print(f"Admin Users: {final_stats['admin_users']}")
            print(f"Inactive Users: {final_stats['inactive_users']}")
            
            print("\n🏆 Top Organizations by User Count:")
            for org_id, user_count in final_stats['top_organizations_by_users'][:5]:
                print(f"  • {user_count} users")
            
            # Export some sample credentials for testing
            sample_orgs = organizations[:3]
            print("\n🔑 Sample Organization Credentials for Testing:")
            for i, org in enumerate(sample_orgs):
                print(f"  Org {i+1}: {org['name']}")
                print(f"    API Key: {org['api_key']}")
                print(f"    API Secret: [REDACTED] # Raw secret not shown for security")
                print()
            
            return True
            
        except Exception as e:
            print(f"❌ Error generating test data: {e}")
            import traceback
            traceback.print_exc()
            return False
            
        finally:
            self.close_db()

def main():
    """Main entry point"""
    generator = SimpleTestDataGenerator()
    
    # Small dataset for demonstration
    success = generator.generate_test_data(
        org_count=15,  # 15 new organizations
        users_per_org_range=(8, 25)  # 8-25 users per org
    )
    
    if success:
        print("\n🎉 Test data generation completed successfully!")
        print("\nNext steps:")
        print("1. Test API endpoints: python api_testing_suite.py")
        print("2. Run validation: python validate_generated_data.py")
        print("3. View in UI: http://localhost:5001")
    else:
        print("\n❌ Test data generation failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()