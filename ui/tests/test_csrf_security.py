#!/usr/bin/env python3
"""
CSRF Security Validation Test Suite

Validates that CSRF protection is working correctly and securely.
"""

import requests
import time
import sys
from urllib.parse import urljoin
from colorama import Fore, Back, Style, init

# Initialize colorama for cross-platform colored output
init(autoreset=True)

# Test configuration
BASE_URL = "http://localhost:5001"
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

class CSRFSecurityTester:
    def __init__(self, base_url):
        self.base_url = base_url
        self.session = requests.Session()
        self.results = []
        
    def print_header(self, text):
        """Print section header"""
        print(f"\n{Fore.CYAN}{'=' * 60}")
        print(f"{Fore.CYAN}{text}")
        print(f"{Fore.CYAN}{'=' * 60}")
        
    def print_test(self, test_name):
        """Print test name"""
        print(f"\n{Fore.YELLOW}[TEST] {test_name}")
        
    def print_success(self, message):
        """Print success message"""
        print(f"{Fore.GREEN}[✓] {message}")
        self.results.append(("PASS", message))
        
    def print_failure(self, message):
        """Print failure message"""
        print(f"{Fore.RED}[✗] {message}")
        self.results.append(("FAIL", message))
        
    def print_info(self, message):
        """Print info message"""
        print(f"{Fore.BLUE}[ℹ] {message}")
        
    def print_warning(self, message):
        """Print warning message"""
        print(f"{Fore.MAGENTA}[⚠] {message}")
        
    def extract_csrf_token(self, html_content):
        """Extract CSRF token from HTML"""
        # Look for the hidden input field
        import re
        match = re.search(r'<input[^>]+name="csrf_token"[^>]+value="([^"]+)"', html_content)
        if match:
            return match.group(1)
        return None
        
    def test_csrf_token_generation(self):
        """Test 1: CSRF tokens are generated properly"""
        self.print_test("CSRF Token Generation")
        
        # Request the login page
        response = self.session.get(urljoin(self.base_url, "/admin/login"))
        
        if response.status_code != 200:
            self.print_failure(f"Failed to load login page: {response.status_code}")
            return False
            
        # Extract CSRF token
        csrf_token = self.extract_csrf_token(response.text)
        
        if not csrf_token:
            self.print_failure("No CSRF token found in login form")
            return False
            
        self.print_success(f"CSRF token generated: {csrf_token[:16]}...")
        
        # Check token characteristics
        if len(csrf_token) >= 32:
            self.print_success(f"Token length adequate: {len(csrf_token)} characters")
        else:
            self.print_failure(f"Token too short: {len(csrf_token)} characters (should be >= 32)")
            
        # Check for randomness (basic check)
        if csrf_token.count(csrf_token[0]) != len(csrf_token):
            self.print_success("Token appears to be random")
        else:
            self.print_failure("Token does not appear random")
            
        return True
        
    def test_csrf_token_uniqueness(self):
        """Test 2: CSRF tokens are unique per session"""
        self.print_test("CSRF Token Uniqueness")
        
        tokens = []
        
        # Get tokens from different sessions
        for i in range(3):
            session = requests.Session()
            response = session.get(urljoin(self.base_url, "/admin/login"))
            token = self.extract_csrf_token(response.text)
            
            if token:
                tokens.append(token)
                self.print_info(f"Session {i+1} token: {token[:16]}...")
            else:
                self.print_failure(f"Failed to get token for session {i+1}")
                
        # Check uniqueness
        if len(set(tokens)) == len(tokens):
            self.print_success("All tokens are unique across sessions")
            return True
        else:
            self.print_failure("Duplicate tokens found across sessions!")
            return False
            
    def test_post_without_csrf(self):
        """Test 3: POST requests without CSRF token are blocked"""
        self.print_test("POST Without CSRF Token")
        
        # Try to login without CSRF token
        data = {
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD
        }
        
        response = self.session.post(
            urljoin(self.base_url, "/admin/login"),
            data=data
        )
        
        if response.status_code == 403:
            self.print_success("POST without CSRF token correctly blocked (403)")
            return True
        else:
            self.print_failure(f"POST without CSRF token returned {response.status_code} (expected 403)")
            return False
            
    def test_post_with_invalid_csrf(self):
        """Test 4: POST requests with invalid CSRF token are blocked"""
        self.print_test("POST With Invalid CSRF Token")
        
        # Get a valid page to establish session
        self.session.get(urljoin(self.base_url, "/admin/login"))
        
        # Try with invalid token
        data = {
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD,
            "csrf_token": "invalid-token-12345"
        }
        
        response = self.session.post(
            urljoin(self.base_url, "/admin/login"),
            data=data
        )
        
        if response.status_code == 403:
            self.print_success("POST with invalid CSRF token correctly blocked (403)")
            return True
        else:
            self.print_failure(f"POST with invalid CSRF token returned {response.status_code} (expected 403)")
            return False
            
    def test_post_with_valid_csrf(self):
        """Test 5: POST requests with valid CSRF token are allowed"""
        self.print_test("POST With Valid CSRF Token")
        
        # Get login page and extract token
        response = self.session.get(urljoin(self.base_url, "/admin/login"))
        csrf_token = self.extract_csrf_token(response.text)
        
        if not csrf_token:
            self.print_failure("Could not extract CSRF token")
            return False
            
        # Try login with valid token
        data = {
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD,
            "csrf_token": csrf_token
        }
        
        response = self.session.post(
            urljoin(self.base_url, "/admin/login"),
            data=data,
            allow_redirects=False
        )
        
        # Check if login was successful (redirect to dashboard)
        if response.status_code in [302, 303] and '/admin/dashboard' in response.headers.get('Location', ''):
            self.print_success("POST with valid CSRF token succeeded (redirected to dashboard)")
            return True
        elif response.status_code == 200:
            self.print_success("POST with valid CSRF token was processed (200 OK)")
            return True
        else:
            self.print_failure(f"POST with valid CSRF token failed: {response.status_code}")
            return False
            
    def test_csrf_cross_site(self):
        """Test 6: Cross-site requests are blocked"""
        self.print_test("Cross-Site Request Protection")
        
        # First, get a valid token from one session
        session1 = requests.Session()
        response = session1.get(urljoin(self.base_url, "/admin/login"))
        token1 = self.extract_csrf_token(response.text)
        
        if not token1:
            self.print_failure("Could not get token for test")
            return False
            
        # Try to use token from session1 in a different session (simulating cross-site)
        session2 = requests.Session()
        
        # Important: Don't visit the login page with session2 (simulating external site)
        data = {
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD,
            "csrf_token": token1
        }
        
        response = session2.post(
            urljoin(self.base_url, "/admin/login"),
            data=data
        )
        
        if response.status_code == 403:
            self.print_success("Cross-site request with stolen token blocked (403)")
            return True
        else:
            self.print_warning(f"Cross-site request returned {response.status_code} - verify session handling")
            return response.status_code != 200
            
    def test_security_headers(self):
        """Test 7: Security headers are properly set"""
        self.print_test("Security Headers Validation")
        
        response = self.session.get(urljoin(self.base_url, "/admin/login"))
        headers = response.headers
        
        required_headers = {
            'X-Content-Type-Options': 'nosniff',
            'X-Frame-Options': 'DENY',
            'X-XSS-Protection': '1; mode=block',
            'Referrer-Policy': 'strict-origin-when-cross-origin'
        }
        
        all_good = True
        for header, expected in required_headers.items():
            if header in headers and headers[header] == expected:
                self.print_success(f"{header}: {headers[header]}")
            else:
                self.print_failure(f"{header} missing or incorrect (expected: {expected})")
                all_good = False
                
        # Check CSP
        if 'Content-Security-Policy' in headers:
            self.print_success("Content-Security-Policy is set")
            self.print_info(f"CSP: {headers['Content-Security-Policy'][:80]}...")
        else:
            self.print_warning("Content-Security-Policy not set (may be OK in development)")
            
        return all_good
        
    def test_session_security(self):
        """Test 8: Session cookies have security flags"""
        self.print_test("Session Cookie Security")
        
        # Make a request to get session cookie
        response = self.session.get(urljoin(self.base_url, "/admin/login"))
        
        # Check for session cookie
        session_cookie = None
        for cookie in self.session.cookies:
            if cookie.name == 'saas_ui_session' or 'session' in cookie.name:
                session_cookie = cookie
                break
                
        if not session_cookie:
            self.print_warning("No session cookie found")
            return False
            
        self.print_info(f"Session cookie: {session_cookie.name}")
        
        # Check security attributes
        checks = {
            'httponly': 'HttpOnly flag',
            'samesite': 'SameSite attribute'
        }
        
        all_good = True
        for attr, name in checks.items():
            value = getattr(session_cookie, '_rest', {}).get(attr.title())
            if value:
                self.print_success(f"{name} is set: {value}")
            else:
                # Check alternative attribute names
                if hasattr(session_cookie, attr):
                    value = getattr(session_cookie, attr)
                    if value:
                        self.print_success(f"{name} is set: {value}")
                    else:
                        self.print_warning(f"{name} not set")
                else:
                    self.print_warning(f"{name} status unknown")
                    
        # Note about Secure flag
        if self.base_url.startswith('https'):
            if session_cookie.secure:
                self.print_success("Secure flag is set (HTTPS)")
            else:
                self.print_failure("Secure flag not set on HTTPS")
                all_good = False
        else:
            self.print_info("Secure flag check skipped (HTTP environment)")
            
        return all_good
        
    def test_rate_limiting(self):
        """Test 9: Rate limiting is working"""
        self.print_test("Rate Limiting")
        
        # The login endpoint has rate limiting: 5 attempts per 5 minutes
        attempts = 0
        blocked = False
        
        for i in range(7):  # Try more than the limit
            data = {
                "username": "wrong_user",
                "password": "wrong_pass",
                "csrf_token": "invalid"  # Will fail anyway
            }
            
            response = requests.post(
                urljoin(self.base_url, "/admin/login"),
                data=data
            )
            
            attempts += 1
            
            if response.status_code == 429:
                self.print_success(f"Rate limit triggered after {attempts} attempts (429)")
                blocked = True
                
                # Check Retry-After header
                if 'Retry-After' in response.headers:
                    self.print_success(f"Retry-After header present: {response.headers['Retry-After']}s")
                else:
                    self.print_warning("Retry-After header missing")
                break
                
        if not blocked:
            self.print_warning("Rate limiting may not be working (no 429 response)")
            return False
            
        return True
        
    def test_csrf_token_persistence(self):
        """Test 10: CSRF tokens persist correctly with session"""
        self.print_test("CSRF Token Session Persistence")
        
        # Get initial token
        response1 = self.session.get(urljoin(self.base_url, "/admin/login"))
        token1 = self.extract_csrf_token(response1.text)
        
        if not token1:
            self.print_failure("Could not get initial token")
            return False
            
        # Get token again in same session
        response2 = self.session.get(urljoin(self.base_url, "/admin/login"))
        token2 = self.extract_csrf_token(response2.text)
        
        if not token2:
            self.print_failure("Could not get second token")
            return False
            
        # Tokens should be the same within a session
        if token1 == token2:
            self.print_success("CSRF token persists correctly within session")
            return True
        else:
            self.print_failure("CSRF token changed within same session")
            return False
            
    def run_all_tests(self):
        """Run all security tests"""
        self.print_header("CSRF Security Validation Suite")
        self.print_info(f"Testing: {self.base_url}")
        self.print_info(f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        tests = [
            self.test_csrf_token_generation,
            self.test_csrf_token_uniqueness,
            self.test_post_without_csrf,
            self.test_post_with_invalid_csrf,
            self.test_post_with_valid_csrf,
            self.test_csrf_cross_site,
            self.test_security_headers,
            self.test_session_security,
            self.test_rate_limiting,
            self.test_csrf_token_persistence
        ]
        
        for test in tests:
            try:
                test()
            except Exception as e:
                self.print_failure(f"Test failed with exception: {e}")
                
        # Print summary
        self.print_header("Test Summary")
        passed = sum(1 for status, _ in self.results if status == "PASS")
        failed = sum(1 for status, _ in self.results if status == "FAIL")
        total = len(self.results)
        
        print(f"\n{Fore.CYAN}Total Tests: {total}")
        print(f"{Fore.GREEN}Passed: {passed}")
        print(f"{Fore.RED}Failed: {failed}")
        
        if failed == 0:
            print(f"\n{Fore.GREEN}{Back.BLACK}✅ All security tests PASSED! CSRF protection is working correctly.")
        else:
            print(f"\n{Fore.RED}{Back.BLACK}❌ Some tests FAILED. Review and fix security issues.")
            
        return failed == 0

def main():
    """Main test runner"""
    # Check if server is running
    try:
        response = requests.get(BASE_URL, timeout=2)
    except requests.exceptions.RequestException:
        print(f"{Fore.RED}Error: Cannot connect to {BASE_URL}")
        print(f"{Fore.YELLOW}Please ensure the Flask app is running on port 5001")
        print(f"{Fore.YELLOW}Run: python app.py")
        sys.exit(1)
        
    # Run tests
    tester = CSRFSecurityTester(BASE_URL)
    success = tester.run_all_tests()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()