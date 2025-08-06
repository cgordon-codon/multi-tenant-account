#!/usr/bin/env python3
"""
Script to create the first admin user non-interactively.
"""

import os
import sys

# Add the app directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from sqlalchemy.orm import Session
from app.core import SessionLocal, create_tables
from app.models import AdminUser
from app.crud import create_admin_user

def create_first_admin():
    """Create the first admin user with predefined credentials."""
    print("🔐 Creating first admin user...")
    
    try:
        # Ensure database tables exist
        create_tables()
        
        # Get database session
        db = SessionLocal()
        
        # Check if any admin users already exist
        existing_admin = db.query(AdminUser).first()
        if existing_admin:
            print(f"✅ Admin users already exist. First admin: {existing_admin.username}")
            print(f"   ID: {existing_admin.id}")
            print(f"   Email: {existing_admin.email}")
            print(f"   Super Admin: {existing_admin.is_super_admin}")
            return True
        
        # Create the first admin user with secure credentials
        admin_user = create_admin_user(
            db=db,
            username="admin",
            email="admin@example.com",
            password="SecureAdminPass123!",  # This should be changed on first login
            first_name="System",
            last_name="Administrator",
            is_super_admin=True
        )
        
        print(f"✅ First admin user created successfully!")
        print(f"   Username: {admin_user.username}")
        print(f"   Password: SecureAdminPass123! (CHANGE IMMEDIATELY)")
        print(f"   Email: {admin_user.email}")
        print(f"   ID: {admin_user.id}")
        print(f"   Super Admin: {admin_user.is_super_admin}")
        print(f"   Created: {admin_user.created_at}")
        
        print("\n🎉 Setup complete!")
        print("⚠️  IMPORTANT: Change the default password immediately after first login!")
        print("\nYou can now:")
        print("1. Login at: POST /admin/login")
        print("2. Create organizations at: POST /orgs/ (requires Bearer token)")
        print("3. Manage admin users at: /admin/users (requires super admin)")
        
        return True
        
    except ValueError as e:
        print(f"❌ Validation error: {e}")
        return False
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if 'db' in locals():
            db.close()

if __name__ == "__main__":
    try:
        success = create_first_admin()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)