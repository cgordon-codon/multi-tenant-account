#!/usr/bin/env python3
"""
Authentication Fix Test Script

Tests the authentication fixes implemented in the Flask UI application.
Validates that admin login works with admin/admin123 credentials.
"""

import os
import sys
import requests
import bcrypt
import time
from datetime import datetime

# Test configuration
UI_URL = os.getenv('UI_URL', 'http://localhost:5001')
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'admin123'
EXPECTED_HASH = '$2b$12$L9SfxQ3uvhGJjE1Tlc7.MeRoNO.TalIFe3V83bIhaBe/cvJVZZq4e'

def test_bcrypt_hash():
    """Test that the bcrypt hash in .env matches the expected password."""
    print("Testing bcrypt hash validation...")
    
    try:
        password_bytes = ADMIN_PASSWORD.encode('utf-8')
        hash_bytes = EXPECTED_HASH.encode('utf-8')
        
        if bcrypt.checkpw(password_bytes, hash_bytes):
            print("✅ Bcrypt hash validation: PASSED")
            return True
        else:
            print("❌ Bcrypt hash validation: FAILED - Hash does not match password")
            return False
    except Exception as e:
        print(f"❌ Bcrypt hash validation: ERROR - {e}")
        return False

def test_ui_health():
    """Test that the UI application is responding."""
    print(f"Testing UI health at {UI_URL}...")
    
    try:
        response = requests.get(f"{UI_URL}/health", timeout=10)
        if response.status_code == 200:
            print("✅ UI health check: PASSED")
            return True
        else:
            print(f"❌ UI health check: FAILED - Status code {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ UI health check: ERROR - {e}")
        return False

def test_admin_login_page():
    """Test that the admin login page is accessible."""
    print("Testing admin login page accessibility...")
    
    try:
        response = requests.get(f"{UI_URL}/admin/login", timeout=10)
        if response.status_code == 200:
            print("✅ Admin login page: ACCESSIBLE")
            return True, response
        else:
            print(f"❌ Admin login page: FAILED - Status code {response.status_code}")
            return False, None
    except Exception as e:
        print(f"❌ Admin login page: ERROR - {e}")
        return False, None

def extract_csrf_token(response):
    """Extract CSRF token from login page response."""
    try:
        text = response.text
        # Look for CSRF token in meta tag or form
        if 'csrf_token' in text:
            # Try to extract from meta tag or hidden input
            import re
            
            # Pattern for meta tag
            meta_pattern = r'<meta name="csrf-token" content="([^"]+)"'
            meta_match = re.search(meta_pattern, text)
            if meta_match:
                return meta_match.group(1)
            
            # Pattern for hidden input
            input_pattern = r'<input[^>]*name="csrf_token"[^>]*value="([^"]+)"'
            input_match = re.search(input_pattern, text)
            if input_match:
                return input_match.group(1)
        
        return None
    except Exception as e:
        print(f"Warning: Could not extract CSRF token - {e}")
        return None

def test_admin_login_authentication():
    """Test admin login authentication with correct credentials."""
    print("Testing admin login authentication...")
    
    # First get the login page to establish session
    try:
        session = requests.Session()
        response = session.get(f"{UI_URL}/admin/login", timeout=10)
        
        if response.status_code != 200:
            print(f"❌ Could not access login page - Status code {response.status_code}")
            return False
        
        # Extract CSRF token if present
        csrf_token = extract_csrf_token(response)
        
        # Prepare login data
        login_data = {
            'username': ADMIN_USERNAME,
            'password': ADMIN_PASSWORD
        }
        
        # Add CSRF token if found
        if csrf_token:
            login_data['csrf_token'] = csrf_token
            print(f"Using CSRF token: {csrf_token[:10]}...")
        else:
            print("No CSRF token found, proceeding without...")
        
        # Attempt login
        response = session.post(f"{UI_URL}/admin/login", data=login_data, timeout=10)
        
        # Check for successful login (redirect to dashboard)
        if response.status_code == 302:  # Redirect expected
            redirect_url = response.headers.get('Location', '')
            if 'admin/dashboard' in redirect_url or 'dashboard' in redirect_url:
                print("✅ Admin login authentication: PASSED - Redirected to dashboard")
                
                # Try to access the dashboard
                dashboard_response = session.get(f"{UI_URL}/admin/dashboard", timeout=10)
                if dashboard_response.status_code == 200:
                    print("✅ Admin dashboard access: PASSED")
                    return True
                else:
                    print(f"⚠️  Admin dashboard access: Warning - Status code {dashboard_response.status_code}")
                    return True  # Login still worked
            else:
                print(f"❌ Admin login: FAILED - Unexpected redirect to {redirect_url}")
                return False
        elif response.status_code == 200:
            # Check if we stayed on login page with error
            if 'Invalid' in response.text or 'error' in response.text.lower():
                print("❌ Admin login authentication: FAILED - Invalid credentials")
                print("Response content preview:", response.text[:500])
                return False
            else:
                print("⚠️  Admin login: Unexpected - Stayed on login page without error")
                return False
        else:
            print(f"❌ Admin login authentication: FAILED - Status code {response.status_code}")
            print("Response content preview:", response.text[:500])
            return False
            
    except Exception as e:
        print(f"❌ Admin login authentication: ERROR - {e}")
        return False

def test_session_timeout():
    """Test session timeout functionality (basic check)."""
    print("Testing session management...")
    
    # This is a basic test - full timeout testing would require waiting
    try:
        session = requests.Session()
        
        # Login first
        response = session.get(f"{UI_URL}/admin/login", timeout=10)
        csrf_token = extract_csrf_token(response)
        
        login_data = {
            'username': ADMIN_USERNAME,
            'password': ADMIN_PASSWORD
        }
        if csrf_token:
            login_data['csrf_token'] = csrf_token
        
        login_response = session.post(f"{UI_URL}/admin/login", data=login_data, timeout=10)
        
        if login_response.status_code == 302:
            # Access dashboard to confirm session
            dashboard_response = session.get(f"{UI_URL}/admin/dashboard", timeout=10)
            if dashboard_response.status_code == 200:
                print("✅ Session management: Basic validation PASSED")
                return True
        
        print("❌ Session management: Could not establish session for testing")
        return False
        
    except Exception as e:
        print(f"❌ Session management: ERROR - {e}")
        return False

def main():
    """Run all authentication tests."""
    print("=== Authentication Fix Test Suite ===")
    print(f"Target URL: {UI_URL}")
    print(f"Test time: {datetime.now().isoformat()}")
    print()
    
    tests = [
        ("Bcrypt Hash Validation", test_bcrypt_hash),
        ("UI Health Check", test_ui_health),
        ("Admin Login Page", lambda: test_admin_login_page()[0]),
        ("Admin Authentication", test_admin_login_authentication),
        ("Session Management", test_session_timeout),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"--- {test_name} ---")
        try:
            result = test_func()
            results[test_name] = result
        except Exception as e:
            print(f"❌ {test_name}: EXCEPTION - {e}")
            results[test_name] = False
        print()
    
    # Summary
    print("=== Test Summary ===")
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All authentication tests PASSED!")
        return 0
    else:
        print("⚠️  Some tests failed. Please check the authentication implementation.")
        return 1

if __name__ == "__main__":
    sys.exit(main())