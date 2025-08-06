#!/usr/bin/env python3
"""
Test script for the Multi-Tenant SaaS API.

This script tests the core functionality:
1. Health check
2. Organization creation 
3. User creation with authentication
4. User listing with authentication
"""

import requests
import json
import sys
from typing import Dict, Any

# API Configuration
BASE_URL = "http://localhost:8000"

class APITester:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.session = requests.Session()
        
    def test_health_check(self) -> bool:
        """Test the health check endpoint."""
        print("🔍 Testing Health Check...")
        try:
            response = self.session.get(f"{self.base_url}/health")
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Health Check: {data['status']} - Database: {data['database']}")
                return True
            else:
                print(f"❌ Health Check Failed: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            print(f"❌ Health Check Error: {e}")
            return False
    
    def test_create_organization(self) -> Dict[str, Any]:
        """Test organization creation."""
        print("\n🏢 Testing Organization Creation...")
        
        org_data = {
            "name": "Test Company Inc",
            "description": "A test organization for API testing"
        }
        
        try:
            response = self.session.post(
                f"{self.base_url}/orgs/",
                json=org_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 201:
                data = response.json()
                print(f"✅ Organization Created: {data['name']}")
                print(f"   API Key: {data['api_key'][:16]}...")
                print(f"   API Secret: {data['api_secret'][:16]}...")
                return data
            else:
                print(f"❌ Organization Creation Failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return {}
                
        except Exception as e:
            print(f"❌ Organization Creation Error: {e}")
            return {}
    
    def test_create_user(self, org_data: Dict[str, Any]) -> bool:
        """Test user creation with authentication."""
        print("\n👤 Testing User Creation...")
        
        if not org_data:
            print("❌ No organization data available")
            return False
        
        user_data = {
            "email": "john.doe@testcompany.com",
            "password": "SecurePass123!",
            "first_name": "John",
            "last_name": "Doe",
            "is_active": True
        }
        
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": org_data["api_key"],
            "X-API-Secret": org_data["api_secret"]
        }
        
        try:
            response = self.session.post(
                f"{self.base_url}/orgs/{org_data['id']}/users/",
                json=user_data,
                headers=headers
            )
            
            if response.status_code == 201:
                data = response.json()
                print(f"✅ User Created: {data['email']}")
                print(f"   Name: {data['first_name']} {data['last_name']}")
                return True
            else:
                print(f"❌ User Creation Failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ User Creation Error: {e}")
            return False
    
    def test_list_users(self, org_data: Dict[str, Any]) -> bool:
        """Test user listing with authentication."""
        print("\n📋 Testing User Listing...")
        
        if not org_data:
            print("❌ No organization data available")
            return False
        
        headers = {
            "X-API-Key": org_data["api_key"],
            "X-API-Secret": org_data["api_secret"]
        }
        
        try:
            response = self.session.get(
                f"{self.base_url}/users/",
                headers=headers
            )
            
            if response.status_code == 200:
                users = response.json()
                print(f"✅ Users Listed: {len(users)} user(s)")
                for user in users:
                    print(f"   - {user['email']} ({user['first_name']} {user['last_name']})")
                return True
            else:
                print(f"❌ User Listing Failed: {response.status_code}")
                print(f"   Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ User Listing Error: {e}")
            return False
    
    def test_authentication_failure(self) -> bool:
        """Test authentication with invalid credentials."""
        print("\n🔒 Testing Authentication Failure...")
        
        headers = {
            "X-API-Key": "invalid_key",
            "X-API-Secret": "invalid_secret"
        }
        
        try:
            response = self.session.get(
                f"{self.base_url}/users/",
                headers=headers
            )
            
            if response.status_code == 401:
                print("✅ Authentication properly rejected invalid credentials")
                return True
            else:
                print(f"❌ Expected 401, got {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Authentication Test Error: {e}")
            return False
    
    def run_all_tests(self) -> bool:
        """Run all API tests."""
        print("🚀 Starting Multi-Tenant SaaS API Tests")
        print("=" * 50)
        
        # Test 1: Health Check
        if not self.test_health_check():
            return False
        
        # Test 2: Organization Creation
        org_data = self.test_create_organization()
        if not org_data:
            return False
        
        # Test 3: User Creation
        if not self.test_create_user(org_data):
            return False
        
        # Test 4: User Listing
        if not self.test_list_users(org_data):
            return False
        
        # Test 5: Authentication Failure
        if not self.test_authentication_failure():
            return False
        
        print("\n" + "=" * 50)
        print("🎉 All tests passed successfully!")
        print("\n📝 Test Summary:")
        print("   ✅ Health Check")
        print("   ✅ Organization Creation")
        print("   ✅ User Creation with Authentication")
        print("   ✅ User Listing with Authentication")
        print("   ✅ Authentication Failure Handling")
        
        return True


def main():
    """Main function to run the tests."""
    if len(sys.argv) > 1:
        base_url = sys.argv[1]
    else:
        base_url = BASE_URL
    
    print(f"Testing API at: {base_url}")
    
    tester = APITester(base_url)
    success = tester.run_all_tests()
    
    if not success:
        print("\n❌ Some tests failed!")
        sys.exit(1)
    
    print("\n✨ API is working correctly!")


if __name__ == "__main__":
    main()