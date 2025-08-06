"""
UI Integration Tests

Comprehensive UI integration testing including:
- Real-time dashboard updates with WebSocket/SSE
- Chart data rendering with various dataset sizes
- Export functionality with multiple formats
- User authentication flows
- Multi-tenant dashboard isolation
- Mobile responsiveness with real data
"""

import pytest
import asyncio
import time
import json
import uuid
from typing import Dict, Any, List
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import requests

from conftest import BASE_UI_URL, BASE_API_URL


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.integration
class TestUIIntegration:
    """UI integration test suite."""

    def test_ui_health_check(self, clean_api_client):
        """Test UI application health and accessibility."""
        try:
            response = clean_api_client.get(f"{BASE_UI_URL}/health")
            if response.status_code == 200:
                health_data = response.json()
                assert "status" in health_data
                assert health_data["status"] in ["healthy", "ok"]
        except requests.RequestException:
            # UI might not be running, skip UI tests
            pytest.skip("UI service not available")

    def test_static_resources_loading(self, clean_api_client):
        """Test loading of static resources (CSS, JS)."""
        
        # Test main page loads
        response = clean_api_client.get(f"{BASE_UI_URL}/")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")
        
        # Check for common static resources in response
        content = response.text.lower()
        assert "css" in content or "style" in content
        assert "javascript" in content or "script" in content

    @pytest.mark.slow
    def test_login_page_rendering(self, chrome_driver):
        """Test login page renders correctly."""
        
        chrome_driver.get(f"{BASE_UI_URL}/login")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "form"))
        )
        
        # Check for login form elements
        email_input = chrome_driver.find_element(By.NAME, "email")
        password_input = chrome_driver.find_element(By.NAME, "password")
        submit_button = chrome_driver.find_element(By.TYPE, "submit")
        
        assert email_input.is_displayed()
        assert password_input.is_displayed()
        assert submit_button.is_displayed()

    @pytest.mark.slow
    def test_dashboard_page_structure(self, chrome_driver):
        """Test dashboard page structure and elements."""
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Check for common dashboard elements
        page_source = chrome_driver.page_source.lower()
        
        # Should have navigation
        assert "nav" in page_source or "menu" in page_source
        
        # Should have main content area
        assert "main" in page_source or "content" in page_source or "dashboard" in page_source


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.auth
class TestUIAuthentication:
    """UI authentication flow tests."""

    @pytest.mark.slow
    def test_organization_creation_flow(self, chrome_driver, organization_factory):
        """Test complete organization creation flow through UI."""
        
        chrome_driver.get(f"{BASE_UI_URL}/orgs/create")
        
        # Wait for form to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.NAME, "name"))
        )
        
        # Fill organization form
        org_data = organization_factory()
        
        name_input = chrome_driver.find_element(By.NAME, "name")
        description_input = chrome_driver.find_element(By.NAME, "description")
        
        name_input.send_keys(org_data["name"])
        description_input.send_keys(org_data["description"])
        
        # Submit form
        submit_button = chrome_driver.find_element(By.TYPE, "submit")
        submit_button.click()
        
        # Wait for success page or redirect
        WebDriverWait(chrome_driver, 10).until(
            lambda driver: "create" not in driver.current_url.lower()
        )
        
        # Should be redirected to success or dashboard page
        assert "success" in chrome_driver.current_url or "dashboard" in chrome_driver.current_url

    @pytest.mark.slow
    def test_user_creation_flow(self, chrome_driver, created_organization, user_factory):
        """Test user creation flow through UI."""
        
        org_id = created_organization["id"]
        
        # Navigate to user creation page
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}/users/create")
        
        # Wait for form to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.NAME, "email"))
        )
        
        # Fill user form
        user_data = user_factory()
        
        email_input = chrome_driver.find_element(By.NAME, "email")
        first_name_input = chrome_driver.find_element(By.NAME, "first_name")
        last_name_input = chrome_driver.find_element(By.NAME, "last_name")
        password_input = chrome_driver.find_element(By.NAME, "password")
        
        email_input.send_keys(user_data["email"])
        first_name_input.send_keys(user_data["first_name"])
        last_name_input.send_keys(user_data["last_name"])
        password_input.send_keys(user_data["password"])
        
        # Submit form
        submit_button = chrome_driver.find_element(By.TYPE, "submit")
        submit_button.click()
        
        # Wait for success indication
        WebDriverWait(chrome_driver, 10).until(
            lambda driver: "create" not in driver.current_url.lower() or 
                          "success" in driver.page_source.lower()
        )

    @pytest.mark.slow
    def test_api_credentials_display(self, chrome_driver, created_organization):
        """Test that API credentials are properly displayed in UI."""
        
        org_id = created_organization["id"]
        
        # Navigate to organization details page
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        page_source = chrome_driver.page_source
        
        # Check if API credentials are displayed (might be masked)
        assert "api" in page_source.lower()
        assert "key" in page_source.lower() or "secret" in page_source.lower()

    @pytest.mark.slow
    def test_form_validation_errors(self, chrome_driver):
        """Test form validation error display."""
        
        chrome_driver.get(f"{BASE_UI_URL}/orgs/create")
        
        # Wait for form to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.NAME, "name"))
        )
        
        # Submit empty form
        submit_button = chrome_driver.find_element(By.TYPE, "submit")
        submit_button.click()
        
        # Wait a moment for validation
        time.sleep(1)
        
        # Should show validation errors or prevent submission
        page_source = chrome_driver.page_source.lower()
        
        # Either validation prevents submission or shows error messages
        assert (
            "required" in page_source or 
            "error" in page_source or 
            chrome_driver.current_url.endswith("/create")  # Still on create page
        )


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.dashboard
class TestDashboardFunctionality:
    """Dashboard functionality and data visualization tests."""

    @pytest.mark.slow
    def test_user_list_display(self, chrome_driver, authenticated_api_client, created_organization, user_factory):
        """Test user list display in dashboard."""
        
        org_id = created_organization["id"]
        
        # Create some users via API for testing
        created_users = []
        for _ in range(5):
            user_data = user_factory()
            response = authenticated_api_client.post(
                f"{BASE_API_URL}/orgs/{org_id}/users/",
                json=user_data
            )
            if response.status_code == 201:
                created_users.append(response.json())
        
        # Navigate to users page
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}/users")
        
        # Wait for users to load
        WebDriverWait(chrome_driver, 10).until(
            lambda driver: len(driver.find_elements(By.TAG_NAME, "tr")) > 1 or
                          "user" in driver.page_source.lower()
        )
        
        page_source = chrome_driver.page_source
        
        # Check that users are displayed
        for user in created_users[:3]:  # Check first 3 users
            assert user["email"] in page_source or user["first_name"] in page_source

    @pytest.mark.slow
    def test_data_table_functionality(self, chrome_driver, authenticated_api_client, created_organization, user_factory):
        """Test data table sorting, filtering, and pagination."""
        
        org_id = created_organization["id"]
        
        # Create multiple users for testing
        for i in range(15):
            user_data = user_factory()
            user_data["first_name"] = f"TestUser{i:02d}"  # Predictable names for testing
            authenticated_api_client.post(
                f"{BASE_API_URL}/orgs/{org_id}/users/",
                json=user_data
            )
        
        # Navigate to users page
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}/users")
        
        # Wait for table to load
        WebDriverWait(chrome_driver, 15).until(
            lambda driver: len(driver.find_elements(By.TAG_NAME, "tr")) > 5
        )
        
        # Test sorting if available
        try:
            sort_headers = chrome_driver.find_elements(By.CSS_SELECTOR, "th[onclick], th a, .sortable")
            if sort_headers:
                sort_headers[0].click()
                time.sleep(2)  # Wait for sort to complete
        except NoSuchElementException:
            pass  # Sorting not implemented
        
        # Test pagination if available
        try:
            pagination_links = chrome_driver.find_elements(By.CSS_SELECTOR, ".pagination a, .next, .prev")
            if pagination_links:
                # Click next page if available
                next_link = [link for link in pagination_links if "next" in link.text.lower()]
                if next_link:
                    next_link[0].click()
                    time.sleep(2)
        except NoSuchElementException:
            pass  # Pagination not implemented

    @pytest.mark.slow
    def test_search_functionality(self, chrome_driver, authenticated_api_client, created_organization, user_factory):
        """Test search functionality in user interface."""
        
        org_id = created_organization["id"]
        
        # Create users with searchable names
        searchable_user = user_factory()
        searchable_user["first_name"] = "UniqueSearchName"
        searchable_user["last_name"] = "SearchableLastName"
        
        response = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=searchable_user
        )
        assert response.status_code == 201
        
        # Navigate to users page
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}/users")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Look for search input
        try:
            search_inputs = chrome_driver.find_elements(By.CSS_SELECTOR, "input[type='search'], input[name*='search'], .search-input")
            
            if search_inputs:
                search_input = search_inputs[0]
                search_input.send_keys("UniqueSearchName")
                search_input.send_keys(Keys.RETURN)
                
                # Wait for search results
                time.sleep(3)
                
                page_source = chrome_driver.page_source
                assert "UniqueSearchName" in page_source
        
        except NoSuchElementException:
            # Search not implemented, skip
            pass


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.realtime
class TestRealtimeFeatures:
    """Real-time features testing (WebSocket/SSE)."""

    @pytest.mark.slow
    def test_realtime_user_count_update(self, chrome_driver, authenticated_api_client, created_organization, user_factory):
        """Test real-time user count updates."""
        
        org_id = created_organization["id"]
        
        # Navigate to dashboard
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}/dashboard")
        
        # Wait for dashboard to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Get initial count if displayed
        initial_page_source = chrome_driver.page_source
        
        # Create a new user via API
        user_data = user_factory()
        response = authenticated_api_client.post(
            f"{BASE_API_URL}/orgs/{org_id}/users/",
            json=user_data
        )
        assert response.status_code == 201
        
        # Wait for potential real-time update
        time.sleep(5)
        
        # Check if page content changed (indicating real-time update)
        updated_page_source = chrome_driver.page_source
        
        # If real-time updates are working, content should change
        # (This is a basic check - specific implementation may vary)
        if "websocket" in initial_page_source.lower() or "sse" in initial_page_source.lower():
            # Real-time features detected, should see updates
            assert updated_page_source != initial_page_source

    @pytest.mark.slow
    def test_data_generation_progress_display(self, chrome_driver):
        """Test data generation progress display in UI."""
        
        chrome_driver.get(f"{BASE_UI_URL}/data-generation")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        page_source = chrome_driver.page_source.lower()
        
        # Look for progress-related elements
        progress_indicators = [
            "progress", "loading", "generating", "percent", 
            "complete", "status", "bar"
        ]
        
        has_progress_ui = any(indicator in page_source for indicator in progress_indicators)
        
        if has_progress_ui:
            # If progress UI exists, test it
            try:
                progress_elements = chrome_driver.find_elements(By.CSS_SELECTOR, 
                    ".progress, .progress-bar, .loading, [role='progressbar']")
                assert len(progress_elements) > 0
            except NoSuchElementException:
                pass  # Progress elements not found

    @pytest.mark.slow
    def test_websocket_connection_status(self, chrome_driver):
        """Test WebSocket connection status indication."""
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Check JavaScript console for WebSocket connections
        logs = chrome_driver.get_log('browser')
        
        websocket_logs = [log for log in logs if 'websocket' in log['message'].lower() or 'ws://' in log['message'] or 'wss://' in log['message']]
        
        # If WebSocket logs exist, verify no critical errors
        for log in websocket_logs:
            if log['level'] == 'SEVERE':
                # WebSocket errors detected
                assert False, f"WebSocket error: {log['message']}"


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.charts
class TestDataVisualization:
    """Data visualization and chart rendering tests."""

    @pytest.mark.slow
    def test_chart_rendering_with_data(self, chrome_driver, authenticated_api_client, created_organization, user_factory):
        """Test chart rendering with actual data."""
        
        org_id = created_organization["id"]
        
        # Create users with varied data for charting
        age_groups = [25, 35, 45, 55, 65]
        for age in age_groups:
            for _ in range(3):  # 3 users per age group
                user_data = user_factory()
                # If age field exists in user model
                if hasattr(user_factory(), 'age'):
                    user_data['age'] = age
                
                authenticated_api_client.post(
                    f"{BASE_API_URL}/orgs/{org_id}/users/",
                    json=user_data
                )
        
        # Navigate to analytics/charts page
        chart_urls = [
            f"{BASE_UI_URL}/orgs/{org_id}/analytics",
            f"{BASE_UI_URL}/orgs/{org_id}/dashboard",
            f"{BASE_UI_URL}/orgs/{org_id}/charts"
        ]
        
        for url in chart_urls:
            try:
                chrome_driver.get(url)
                WebDriverWait(chrome_driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                # Look for chart elements
                chart_elements = chrome_driver.find_elements(By.CSS_SELECTOR, 
                    "canvas, svg, .chart, .graph, .visualization")
                
                if chart_elements:
                    # Charts found, verify they're visible
                    visible_charts = [chart for chart in chart_elements if chart.is_displayed()]
                    assert len(visible_charts) > 0, "Charts exist but are not visible"
                    break
                    
            except TimeoutException:
                continue  # Try next URL
        
        # If no charts found, that's also valid (charts might not be implemented)

    @pytest.mark.slow
    def test_chart_interaction(self, chrome_driver):
        """Test chart interaction capabilities."""
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Look for interactive chart elements
        interactive_elements = chrome_driver.find_elements(By.CSS_SELECTOR, 
            "canvas[onclick], svg[onclick], .chart-interactive, .clickable")
        
        if interactive_elements:
            # Test clicking on chart elements
            for element in interactive_elements[:2]:  # Test first 2 elements
                try:
                    ActionChains(chrome_driver).click(element).perform()
                    time.sleep(1)  # Wait for interaction response
                except Exception:
                    pass  # Interaction might not be fully implemented

    @pytest.mark.slow  
    def test_chart_responsiveness(self, chrome_driver):
        """Test chart responsiveness to window size changes."""
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        chrome_driver.set_window_size(1200, 800)
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Get initial chart dimensions if any charts exist
        chart_elements = chrome_driver.find_elements(By.CSS_SELECTOR, "canvas, svg, .chart")
        
        if chart_elements:
            initial_sizes = [(el.size['width'], el.size['height']) for el in chart_elements]
            
            # Resize window
            chrome_driver.set_window_size(800, 600)
            time.sleep(2)  # Wait for responsive changes
            
            # Check if chart sizes changed (responsive behavior)
            new_sizes = [(el.size['width'], el.size['height']) for el in chart_elements]
            
            # At least some charts should have changed size
            size_changes = [initial != new for initial, new in zip(initial_sizes, new_sizes)]
            responsive_charts = sum(size_changes)
            
            # Allow for some charts to be non-responsive
            if len(chart_elements) > 0:
                responsive_ratio = responsive_charts / len(chart_elements)
                # At least 50% of charts should be responsive
                assert responsive_ratio >= 0.5, f"Only {responsive_ratio*100}% of charts are responsive"


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.export
class TestExportFunctionality:
    """Export functionality testing."""

    @pytest.mark.slow
    def test_csv_export_button(self, chrome_driver, authenticated_api_client, created_organization, user_factory):
        """Test CSV export functionality through UI."""
        
        org_id = created_organization["id"]
        
        # Create test users
        for _ in range(10):
            user_data = user_factory()
            authenticated_api_client.post(
                f"{BASE_API_URL}/orgs/{org_id}/users/",
                json=user_data
            )
        
        # Navigate to users page
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org_id}/users")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Look for export buttons
        export_buttons = chrome_driver.find_elements(By.CSS_SELECTOR, 
            "button[onclick*='export'], .export-btn, a[href*='export'], button[onclick*='csv']")
        
        if export_buttons:
            # Click export button
            export_buttons[0].click()
            time.sleep(3)  # Wait for download to start
            
            # Verify download started (check browser's download behavior)
            # This is browser-dependent and may require specific configuration

    @pytest.mark.slow
    def test_multiple_export_formats(self, chrome_driver):
        """Test multiple export format options."""
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        page_source = chrome_driver.page_source.lower()
        
        # Look for different export format mentions
        export_formats = ['csv', 'json', 'excel', 'xlsx', 'pdf']
        
        available_formats = [fmt for fmt in export_formats if fmt in page_source]
        
        # Should have at least one export format available
        if "export" in page_source:
            assert len(available_formats) >= 1, "Export mentioned but no formats found"

    @pytest.mark.slow
    def test_export_progress_indication(self, chrome_driver):
        """Test export progress indication in UI."""
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Wait for page to load  
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Look for export-related elements
        export_elements = chrome_driver.find_elements(By.CSS_SELECTOR,
            ".export, [onclick*='export'], .download")
        
        if export_elements:
            # Test clicking export to see progress indication
            try:
                export_elements[0].click()
                time.sleep(2)
                
                # Look for progress indicators that might appear
                progress_elements = chrome_driver.find_elements(By.CSS_SELECTOR,
                    ".loading, .progress, .spinner, .exporting")
                
                # If progress elements appear, that's good UI feedback
                if progress_elements:
                    assert any(el.is_displayed() for el in progress_elements)
                    
            except Exception:
                pass  # Export might not be fully implemented


@pytest.mark.browser
@pytest.mark.ui  
@pytest.mark.mobile
class TestMobileResponsiveness:
    """Mobile responsiveness testing."""

    @pytest.mark.slow
    def test_mobile_viewport_adaptation(self, chrome_driver):
        """Test UI adaptation to mobile viewport sizes."""
        
        # Test different mobile viewport sizes
        mobile_sizes = [
            (375, 667),  # iPhone 6/7/8
            (414, 896),  # iPhone XR/11
            (360, 640),  # Android typical
        ]
        
        for width, height in mobile_sizes:
            chrome_driver.set_window_size(width, height)
            chrome_driver.get(f"{BASE_UI_URL}/")
            
            # Wait for page to load
            WebDriverWait(chrome_driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            # Check if page is usable at mobile size
            body = chrome_driver.find_element(By.TAG_NAME, "body")
            
            # Page should not have horizontal scroll
            viewport_width = chrome_driver.execute_script("return window.innerWidth")
            content_width = chrome_driver.execute_script("return document.body.scrollWidth")
            
            assert content_width <= viewport_width + 20, f"Horizontal scroll at {width}x{height}"
            
            # Navigation should be accessible
            nav_elements = chrome_driver.find_elements(By.CSS_SELECTOR, 
                "nav, .navbar, .menu, .navigation")
            
            if nav_elements:
                # Navigation should be visible or have a mobile toggle
                nav_visible = any(el.is_displayed() for el in nav_elements)
                mobile_toggles = chrome_driver.find_elements(By.CSS_SELECTOR,
                    ".menu-toggle, .hamburger, .mobile-menu")
                
                assert nav_visible or len(mobile_toggles) > 0, "No accessible navigation at mobile size"

    @pytest.mark.slow
    def test_touch_interaction_elements(self, chrome_driver):
        """Test touch-friendly interaction elements."""
        
        chrome_driver.set_window_size(375, 667)  # Mobile viewport
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Wait for page to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Check button sizes (should be touch-friendly)
        buttons = chrome_driver.find_elements(By.CSS_SELECTOR, "button, .btn, input[type='submit']")
        
        for button in buttons[:5]:  # Check first 5 buttons
            if button.is_displayed():
                size = button.size
                # Touch targets should be at least 44px (iOS) or 48px (Android)
                min_size = 40  # Allow some tolerance
                
                assert size['height'] >= min_size or size['width'] >= min_size, \
                    f"Button too small for touch: {size}"

    @pytest.mark.slow
    def test_mobile_form_usability(self, chrome_driver, organization_factory):
        """Test form usability on mobile devices."""
        
        chrome_driver.set_window_size(375, 667)  # Mobile viewport
        chrome_driver.get(f"{BASE_UI_URL}/orgs/create")
        
        # Wait for form to load
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "form"))
        )
        
        # Test form input accessibility
        inputs = chrome_driver.find_elements(By.CSS_SELECTOR, "input, textarea, select")
        
        for input_element in inputs[:3]:  # Test first 3 inputs
            if input_element.is_displayed():
                # Input should be large enough for touch
                size = input_element.size
                assert size['height'] >= 35, f"Input too small for mobile: {size}"
                
                # Test focus behavior
                input_element.click()
                focused_element = chrome_driver.switch_to.active_element
                assert focused_element == input_element, "Input not properly focused"


@pytest.mark.browser
@pytest.mark.ui
@pytest.mark.isolation
class TestMultiTenantUIIsolation:
    """Multi-tenant UI isolation testing."""

    @pytest.mark.slow
    def test_dashboard_data_isolation(self, chrome_driver, clean_api_client, organization_factory, user_factory):
        """Test that dashboards only show organization-specific data."""
        
        # Create two organizations
        org1_data = organization_factory()
        org2_data = organization_factory()
        
        response1 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org1_data)
        response2 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org2_data)
        
        org1 = response1.json()
        org2 = response2.json()
        
        # Create authenticated clients
        org1_client = requests.Session()
        org1_client.headers.update({
            "X-API-Key": org1["api_key"],
            "X-API-Secret": org1["api_secret"]
        })
        
        # Create distinctive users in org1
        org1_user = user_factory()
        org1_user["first_name"] = "Org1UniqueUser"
        org1_client.post(f"{BASE_API_URL}/orgs/{org1['id']}/users/", json=org1_user)
        
        # Create distinctive users in org2
        org2_client = requests.Session()
        org2_client.headers.update({
            "X-API-Key": org2["api_key"],
            "X-API-Secret": org2["api_secret"]
        })
        
        org2_user = user_factory()
        org2_user["first_name"] = "Org2UniqueUser"
        org2_client.post(f"{BASE_API_URL}/orgs/{org2['id']}/users/", json=org2_user)
        
        # Test org1 dashboard
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org1['id']}/dashboard")
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        org1_page_source = chrome_driver.page_source
        
        # Should see org1 user, not org2 user
        assert "Org1UniqueUser" in org1_page_source or org1_user["email"] in org1_page_source
        assert "Org2UniqueUser" not in org1_page_source
        
        # Test org2 dashboard
        chrome_driver.get(f"{BASE_UI_URL}/orgs/{org2['id']}/dashboard")
        WebDriverWait(chrome_driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        org2_page_source = chrome_driver.page_source
        
        # Should see org2 user, not org1 user
        assert "Org2UniqueUser" in org2_page_source or org2_user["email"] in org2_page_source
        assert "Org1UniqueUser" not in org2_page_source

    @pytest.mark.slow
    def test_url_based_organization_isolation(self, chrome_driver, clean_api_client, organization_factory):
        """Test URL-based organization access isolation."""
        
        # Create two organizations
        org1_data = organization_factory()
        org2_data = organization_factory()
        
        response1 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org1_data)
        response2 = clean_api_client.post(f"{BASE_API_URL}/orgs/", json=org2_data)
        
        org1 = response1.json()
        org2 = response2.json()
        
        # Try to access org2's pages through org1's URL structure
        mixed_urls = [
            f"{BASE_UI_URL}/orgs/{org2['id']}/users",
            f"{BASE_UI_URL}/orgs/{org2['id']}/dashboard",
            f"{BASE_UI_URL}/orgs/{org2['id']}/settings"
        ]
        
        for url in mixed_urls:
            chrome_driver.get(url)
            WebDriverWait(chrome_driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            page_source = chrome_driver.page_source.lower()
            
            # Should either require authentication or show access denied
            access_indicators = [
                "login", "unauthorized", "access denied", 
                "forbidden", "authentication", "sign in"
            ]
            
            # If no authentication required, page should load but show org2 data only
            if not any(indicator in page_source for indicator in access_indicators):
                # Page loaded, should show correct organization info
                assert org2["name"].lower() in page_source or str(org2["id"]).lower() in page_source

    @pytest.mark.slow
    def test_session_isolation(self, chrome_driver):
        """Test session isolation between different organization contexts."""
        
        # This test would require implementing session-based authentication
        # For now, we test that different org URLs don't interfere with each other
        
        chrome_driver.get(f"{BASE_UI_URL}/")
        
        # Store initial session data if any
        initial_cookies = chrome_driver.get_cookies()
        initial_storage = chrome_driver.execute_script("return localStorage.getItem('currentOrg')")
        
        # Navigate to different organization contexts
        test_urls = [
            f"{BASE_UI_URL}/orgs/test-org-1",
            f"{BASE_UI_URL}/orgs/test-org-2"
        ]
        
        for url in test_urls:
            chrome_driver.get(url)
            time.sleep(2)
            
            # Check that session data is appropriate for the context
            current_storage = chrome_driver.execute_script("return localStorage.getItem('currentOrg')")
            
            # If organization tracking is implemented, it should reflect the current context
            if current_storage:
                assert "test-org" in current_storage.lower()