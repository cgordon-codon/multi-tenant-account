#!/usr/bin/env python3
"""
Script to create the first admin user for the multi-tenant SaaS platform.

This script creates an initial super admin user that can then create organizations
and other admin users through the API.
"""

import os
import sys
import asyncio
from getpass import getpass
from datetime import datetime

# Add the app directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from sqlalchemy.orm import Session
from app.core import SessionLocal, create_tables
from app.models import AdminUser
from app.crud import create_admin_user
from app.core import hash_password

def create_first_admin():
    """Create the first admin user interactively."""
    print("🔐 Multi-Tenant SaaS Platform - Admin User Creation")
    print("=" * 60)
    print("This script will create the first admin user with super admin privileges.")
    print("This admin user can then create organizations and other admin users.")
    print()
    
    # Get admin details
    username = input("Admin username: ").strip()
    if not username:
        print("❌ Username cannot be empty")
        return False
    
    email = input("Admin email: ").strip()
    if not email:
        print("❌ Email cannot be empty")
        return False
    
    first_name = input("First name (optional): ").strip() or None
    last_name = input("Last name (optional): ").strip() or None
    
    print("\n⚠️  Admin password requirements:")
    print("- At least 12 characters")
    print("- At least one uppercase letter, lowercase letter, number, and special character")
    print("- Cannot contain common admin terms")
    
    password = getpass("Admin password: ")
    if not password:
        print("❌ Password cannot be empty")
        return False
    
    password_confirm = getpass("Confirm password: ")
    if password != password_confirm:
        print("❌ Passwords do not match")
        return False
    
    print("\n🔄 Creating admin user...")
    
    try:
        # Ensure database tables exist
        create_tables()
        
        # Get database session
        db = SessionLocal()
        
        # Check if any admin users already exist
        existing_admin = db.query(AdminUser).first()
        if existing_admin:
            print(f"⚠️  Admin users already exist. First admin: {existing_admin.username}")
            confirm = input("Continue creating another admin user? (y/N): ").strip().lower()
            if confirm != 'y':
                print("❌ Admin user creation cancelled")
                return False
        
        # Create the admin user
        admin_user = create_admin_user(
            db=db,
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            is_super_admin=True  # First admin is always super admin
        )
        
        print(f"✅ Admin user created successfully!")
        print(f"   Username: {admin_user.username}")
        print(f"   Email: {admin_user.email}")
        print(f"   ID: {admin_user.id}")
        print(f"   Super Admin: {admin_user.is_super_admin}")
        print(f"   Created: {admin_user.created_at}")
        
        print("\n🎉 Setup complete!")
        print("You can now:")
        print("1. Login at: http://localhost:8000/admin/login")
        print("2. Create organizations at: POST /orgs/ (requires Bearer token)")
        print("3. Manage admin users at: /admin/users (requires super admin)")
        
        return True
        
    except ValueError as e:
        print(f"❌ Validation error: {e}")
        return False
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")
        return False
    finally:
        db.close()

if __name__ == "__main__":
    try:
        success = create_first_admin()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n❌ Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)