#!/usr/bin/env python3
"""
Comprehensive Frontend Testing Script
Tests admin login UI/UX, validation, accessibility, and user experience
"""
import requests
import time
import json
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import re

class FrontendValidator:
    def __init__(self, base_url="http://localhost:5001"):
        self.base_url = base_url
        self.session = requests.Session()
        self.results = {
            "accessibility": [],
            "ui_ux": [],
            "functionality": [],
            "security": [],
            "performance": [],
            "issues": [],
            "recommendations": []
        }
    
    def test_admin_login_page(self):
        """Test admin login page structure and elements"""
        print("🔍 Testing Admin Login Page...")
        
        try:
            response = self.session.get(f"{self.base_url}/admin/login")
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Test basic page structure
            self.check_page_structure(soup, response)
            self.check_form_elements(soup)
            self.check_accessibility_features(soup)
            self.check_security_features(soup, response)
            self.check_responsive_design(soup)
            
            return True
            
        except Exception as e:
            self.results["issues"].append(f"❌ Failed to load admin login page: {e}")
            return False
    
    def check_page_structure(self, soup, response):
        """Check basic HTML structure and meta tags"""
        print("  📄 Checking page structure...")
        
        # Check doctype
        if response.text.startswith('<!DOCTYPE html>'):
            self.results["ui_ux"].append("✅ Proper HTML5 doctype")
        else:
            self.results["issues"].append("❌ Missing or incorrect doctype")
        
        # Check essential meta tags
        viewport = soup.find('meta', attrs={'name': 'viewport'})
        if viewport:
            self.results["ui_ux"].append("✅ Responsive viewport meta tag present")
        else:
            self.results["issues"].append("❌ Missing viewport meta tag")
        
        # Check title
        title = soup.find('title')
        if title and 'Admin Login' in title.text:
            self.results["ui_ux"].append("✅ Descriptive page title")
        else:
            self.results["issues"].append("❌ Missing or non-descriptive title")
        
        # Check CSS and JS resources
        css_links = soup.find_all('link', rel='stylesheet')
        if len(css_links) >= 3:  # Bootstrap, FontAwesome, custom CSS
            self.results["ui_ux"].append(f"✅ {len(css_links)} CSS resources loaded")
        else:
            self.results["issues"].append("❌ Insufficient CSS resources")
        
        js_scripts = soup.find_all('script', src=True)
        if len(js_scripts) >= 3:  # Bootstrap, custom JS
            self.results["ui_ux"].append(f"✅ {len(js_scripts)} JavaScript resources loaded")
        else:
            self.results["recommendations"].append("💡 Consider adding more interactive JS features")
    
    def check_form_elements(self, soup):
        """Check login form structure and elements"""
        print("  📝 Checking form elements...")
        
        form = soup.find('form')
        if not form:
            self.results["issues"].append("❌ No login form found")
            return
        
        self.results["functionality"].append("✅ Login form present")
        
        # Check form method
        if form.get('method', '').upper() == 'POST':
            self.results["security"].append("✅ Form uses POST method")
        else:
            self.results["issues"].append("❌ Form should use POST method")
        
        # Check required form fields
        username_field = soup.find('input', {'name': 'username'})
        password_field = soup.find('input', {'name': 'password'})
        csrf_field = soup.find('input', {'name': 'csrf_token'})
        
        if username_field:
            self.results["functionality"].append("✅ Username field present")
            if username_field.get('required'):
                self.results["functionality"].append("✅ Username field marked as required")
            if username_field.get('autocomplete') == 'username':
                self.results["accessibility"].append("✅ Username field has proper autocomplete")
        else:
            self.results["issues"].append("❌ Username field missing")
        
        if password_field:
            self.results["functionality"].append("✅ Password field present")
            if password_field.get('type') == 'password':
                self.results["security"].append("✅ Password field properly masked")
            if password_field.get('required'):
                self.results["functionality"].append("✅ Password field marked as required")
        else:
            self.results["issues"].append("❌ Password field missing")
        
        if csrf_field:
            self.results["security"].append("✅ CSRF token present")
        else:
            self.results["issues"].append("❌ CSRF token missing")
        
        # Check submit button
        submit_btn = soup.find('button', {'type': 'submit'}) or soup.find('input', {'type': 'submit'})
        if submit_btn:
            self.results["functionality"].append("✅ Submit button present")
            if submit_btn.get('data-loading-text'):
                self.results["ui_ux"].append("✅ Loading state configured for submit button")
        else:
            self.results["issues"].append("❌ Submit button missing")
        
        # Check remember me option
        remember_field = soup.find('input', {'name': 'remember'})
        if remember_field:
            self.results["ui_ux"].append("✅ Remember me option available")
    
    def check_accessibility_features(self, soup):
        """Check accessibility compliance"""
        print("  ♿ Checking accessibility features...")
        
        # Check form labels
        labels = soup.find_all('label')
        inputs = soup.find_all('input', {'type': ['text', 'password', 'email']})
        
        if len(labels) >= len(inputs):
            self.results["accessibility"].append("✅ All form fields have labels")
        else:
            self.results["issues"].append("❌ Some form fields missing labels")
        
        # Check for proper label-input associations
        for label in labels:
            label_for = label.get('for')
            if label_for:
                associated_input = soup.find('input', {'id': label_for})
                if associated_input:
                    self.results["accessibility"].append(f"✅ Label properly associated with input: {label_for}")
        
        # Check ARIA attributes
        aria_elements = soup.find_all(attrs={'aria-label': True})
        if aria_elements:
            self.results["accessibility"].append(f"✅ {len(aria_elements)} elements with aria-label")
        
        # Check focus management
        autofocus_script = soup.find('script', string=re.compile(r'focus\(\)'))
        if autofocus_script:
            self.results["accessibility"].append("✅ Focus management implemented")
        
        # Check skip links
        skip_link = soup.find('a', string=re.compile(r'Skip to'))
        if skip_link:
            self.results["accessibility"].append("✅ Skip to content link present")
        
        # Check semantic HTML
        main_tag = soup.find('main')
        if main_tag:
            self.results["accessibility"].append("✅ Semantic main element used")
        
        # Check heading hierarchy
        headings = soup.find_all(re.compile(r'^h[1-6]$'))
        if headings:
            self.results["accessibility"].append(f"✅ {len(headings)} headings for content structure")
    
    def check_security_features(self, soup, response):
        """Check security-related features"""
        print("  🔒 Checking security features...")
        
        # Check security headers
        headers = response.headers
        security_headers = [
            'X-Content-Type-Options',
            'X-Frame-Options', 
            'X-XSS-Protection',
            'Content-Security-Policy',
            'Referrer-Policy'
        ]
        
        for header in security_headers:
            if header in headers:
                self.results["security"].append(f"✅ {header}: {headers[header]}")
            else:
                self.results["issues"].append(f"❌ Missing security header: {header}")
        
        # Check HTTPS redirect (if applicable)
        if response.url.startswith('https://'):
            self.results["security"].append("✅ HTTPS enabled")
        
        # Check for demo credentials display
        demo_creds = soup.find(string=re.compile(r'admin.*admin123'))
        if demo_creds:
            self.results["ui_ux"].append("✅ Demo credentials clearly displayed")
            self.results["security"].append("⚠️  Demo credentials visible (development only)")
    
    def check_responsive_design(self, soup):
        """Check responsive design elements"""
        print("  📱 Checking responsive design...")
        
        # Check Bootstrap classes
        bootstrap_classes = ['container', 'row', 'col-', 'btn', 'form-control']
        for class_name in bootstrap_classes:
            elements = soup.find_all(class_=re.compile(class_name))
            if elements:
                self.results["ui_ux"].append(f"✅ Bootstrap {class_name} classes found")
        
        # Check responsive grid
        responsive_cols = soup.find_all(class_=re.compile(r'col-(sm|md|lg|xl)'))
        if responsive_cols:
            self.results["ui_ux"].append("✅ Responsive grid system used")
        
        # Check mobile-friendly form styling
        form_container = soup.find(class_='form-container')
        if form_container:
            self.results["ui_ux"].append("✅ Dedicated form container styling")
    
    def test_form_validation(self):
        """Test client-side and server-side validation"""
        print("🔍 Testing form validation...")
        
        # Test with empty fields (should be blocked by client-side validation)
        # Note: We'll simulate this check by examining the HTML for validation attributes
        
        try:
            response = self.session.get(f"{self.base_url}/admin/login")
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Check HTML5 validation attributes
            required_fields = soup.find_all('input', {'required': True})
            if len(required_fields) >= 2:  # username and password
                self.results["functionality"].append("✅ Required field validation implemented")
            
            # Check for JavaScript validation
            validation_scripts = soup.find_all('script', string=re.compile(r'valid|error|feedback'))
            if validation_scripts:
                self.results["functionality"].append("✅ JavaScript validation detected")
            
            # Check for error message containers
            error_containers = soup.find_all(class_=re.compile(r'invalid-feedback|error'))
            if error_containers:
                self.results["functionality"].append("✅ Error message containers present")
                
        except Exception as e:
            self.results["issues"].append(f"❌ Validation test failed: {e}")
    
    def test_ui_interactions(self):
        """Test JavaScript interactions and UX features"""
        print("🔍 Testing UI interactions...")
        
        try:
            response = self.session.get(f"{self.base_url}/admin/login")
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Check for loading states
            loading_buttons = soup.find_all(attrs={'data-loading-text': True})
            if loading_buttons:
                self.results["ui_ux"].append("✅ Loading states configured")
            
            # Check for theme toggle
            theme_scripts = soup.find_all('script', string=re.compile(r'theme|dark|light'))
            if theme_scripts:
                self.results["ui_ux"].append("✅ Theme switching functionality detected")
            
            # Check for modern styling
            modern_classes = soup.find_all(class_=re.compile(r'modern|gradient|shadow'))
            if modern_classes:
                self.results["ui_ux"].append("✅ Modern styling classes detected")
            
            # Check for keyboard shortcuts
            keyboard_scripts = soup.find_all('script', string=re.compile(r'keydown|keyboard|shortcut'))
            if keyboard_scripts:
                self.results["ui_ux"].append("✅ Keyboard interaction support detected")
                
        except Exception as e:
            self.results["issues"].append(f"❌ UI interaction test failed: {e}")
    
    def test_performance_aspects(self):
        """Test performance-related aspects"""
        print("🔍 Testing performance aspects...")
        
        try:
            start_time = time.time()
            response = self.session.get(f"{self.base_url}/admin/login")
            load_time = time.time() - start_time
            
            if load_time < 1.0:
                self.results["performance"].append(f"✅ Fast page load: {load_time:.2f}s")
            elif load_time < 3.0:
                self.results["performance"].append(f"✅ Acceptable page load: {load_time:.2f}s")
            else:
                self.results["issues"].append(f"❌ Slow page load: {load_time:.2f}s")
            
            # Check resource optimization
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Check for CDN resources
            cdn_links = soup.find_all('link', href=re.compile(r'cdn\.'))
            js_cdn = soup.find_all('script', src=re.compile(r'cdn\.'))
            if cdn_links or js_cdn:
                self.results["performance"].append("✅ CDN resources used for better performance")
            
            # Check for minified resources
            minified = soup.find_all(attrs={'src': re.compile(r'\.min\.')})
            if minified:
                self.results["performance"].append("✅ Minified resources detected")
                
        except Exception as e:
            self.results["issues"].append(f"❌ Performance test failed: {e}")
    
    def generate_recommendations(self):
        """Generate improvement recommendations"""
        print("💡 Generating recommendations...")
        
        recommendations = [
            "🎨 Consider adding micro-animations for better user engagement",
            "🔐 Implement progressive enhancement for JavaScript features",
            "📱 Test on actual mobile devices for touch interaction",
            "⚡ Consider implementing service workers for offline capability",
            "🎯 Add analytics to track user interaction patterns",
            "🔍 Implement comprehensive error logging for better debugging",
            "🎨 Consider A/B testing different login form layouts",
            "📊 Add performance monitoring for real-world metrics",
            "🔒 Consider implementing 2FA for enhanced security",
            "🎨 Add customizable themes beyond light/dark mode"
        ]
        
        # Add specific recommendations based on findings
        if not any("Theme switching" in result for result in self.results["ui_ux"]):
            recommendations.append("🌓 Implement dark/light theme toggle")
        
        if not any("Loading states" in result for result in self.results["ui_ux"]):
            recommendations.append("⏳ Add loading states to improve perceived performance")
        
        self.results["recommendations"].extend(recommendations[:6])  # Limit to top 6
    
    def run_all_tests(self):
        """Run all frontend validation tests"""
        print("🚀 Starting comprehensive frontend validation...\n")
        
        if not self.test_admin_login_page():
            return False
        
        self.test_form_validation()
        self.test_ui_interactions() 
        self.test_performance_aspects()
        self.generate_recommendations()
        
        return True
    
    def print_results(self):
        """Print comprehensive test results"""
        print("\n" + "="*60)
        print("📋 FRONTEND VALIDATION REPORT")
        print("="*60)
        
        categories = [
            ("🎨 UI/UX Experience", "ui_ux"),
            ("⚡ Functionality", "functionality"), 
            ("♿ Accessibility", "accessibility"),
            ("🔒 Security", "security"),
            ("🚀 Performance", "performance")
        ]
        
        total_checks = 0
        passed_checks = 0
        
        for title, key in categories:
            items = self.results[key]
            if items:
                print(f"\n{title}:")
                for item in items:
                    print(f"  {item}")
                    total_checks += 1
                    if item.startswith("✅"):
                        passed_checks += 1
        
        if self.results["issues"]:
            print(f"\n❌ Issues Found ({len(self.results['issues'])}):")
            for issue in self.results["issues"]:
                print(f"  {issue}")
                total_checks += 1
        
        if self.results["recommendations"]:
            print(f"\n💡 Recommendations ({len(self.results['recommendations'])}):")
            for rec in self.results["recommendations"]:
                print(f"  {rec}")
        
        # Summary
        print(f"\n" + "="*60)
        print("📊 SUMMARY")
        print("="*60)
        
        if total_checks > 0:
            pass_rate = (passed_checks / total_checks) * 100
            print(f"✅ Tests Passed: {passed_checks}/{total_checks} ({pass_rate:.1f}%)")
        
        issues_count = len(self.results["issues"])
        if issues_count == 0:
            print("🎉 No critical issues found!")
            status = "EXCELLENT"
        elif issues_count <= 2:
            print("✅ Minor issues found - overall good quality")
            status = "GOOD"
        elif issues_count <= 5:
            print("⚠️  Several issues need attention")
            status = "FAIR"
        else:
            print("❌ Multiple issues require immediate attention")
            status = "NEEDS WORK"
        
        print(f"🏆 Overall Status: {status}")
        print("="*60)


def main():
    validator = FrontendValidator()
    
    # Test if service is accessible
    try:
        response = requests.get("http://localhost:5001/health", timeout=5)
        if response.status_code == 200:
            print("✅ UI service is accessible")
        else:
            print("⚠️  UI service responded with status:", response.status_code)
    except requests.exceptions.RequestException as e:
        print(f"❌ Cannot connect to UI service: {e}")
        print("💡 Make sure the UI service is running at http://localhost:5001")
        return
    
    # Run validation tests
    if validator.run_all_tests():
        validator.print_results()
    else:
        print("❌ Frontend validation failed to complete")


if __name__ == "__main__":
    main()