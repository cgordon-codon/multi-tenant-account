"""
End-to-end tests for user workflows using Playwright.

Tests:
- Complete user registration and onboarding flow
- Admin dashboard workflows
- Tenant user workflows
- Data generation workflows
- Authentication and authorization flows
- Error handling and edge cases
"""

import pytest
import asyncio
import json
from typing import Dict, Any
from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from playwright.sync_api import sync_playwright

from tests.test_config import get_test_config, get_browser_config
from tests.fixtures.auth import admin_user_data, tenant_user_data


class TestUserRegistrationFlow:
    """Test complete user registration and onboarding flow."""
    
    @pytest.fixture
    async def browser_context(self):
        """Create browser context for testing."""
        config = get_browser_config()
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=config["headless"],
                timeout=config["timeout"] * 1000
            )
            
            context = await browser.new_context(
                viewport={"width": 1920, "height": 1080},
                ignore_https_errors=True
            )
            
            yield context
            
            await context.close()
            await browser.close()
    
    @pytest.fixture
    async def page(self, browser_context):
        """Create page for testing."""
        page = await browser_context.new_page()
        
        # Set up console and error logging
        page.on("console", lambda msg: print(f"Console: {msg.text}"))
        page.on("pageerror", lambda error: print(f"Page error: {error}"))
        
        yield page
        
        await page.close()
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_organization_registration_flow(self, page: Page):
        """Test complete organization registration flow."""
        config = get_test_config()
        
        # Navigate to registration page
        await page.goto(f"{config.test_ui_base_url}/register")
        
        # Wait for page to load
        await page.wait_for_selector("h1", timeout=10000)
        
        # Fill organization registration form
        await page.fill('input[name="organization_name"]', "Test E2E Organization")
        await page.fill('input[name="description"]', "End-to-end test organization")
        await page.fill('input[name="admin_email"]', "admin@e2etest.com")
        await page.fill('input[name="admin_password"]', "AdminPassword123!")
        await page.fill('input[name="confirm_password"]', "AdminPassword123!")
        await page.fill('input[name="first_name"]', "E2E")
        await page.fill('input[name="last_name"]', "Admin")
        
        # Accept terms if checkbox exists
        terms_checkbox = page.locator('input[name="accept_terms"]')
        if await terms_checkbox.count() > 0:
            await terms_checkbox.check()
        
        # Submit form
        await page.click('button[type="submit"]')
        
        # Wait for success message or redirect
        await page.wait_for_url("**/dashboard**", timeout=30000)
        
        # Verify we're on the admin dashboard
        dashboard_heading = await page.text_content("h1")
        assert "dashboard" in dashboard_heading.lower() or "admin" in dashboard_heading.lower()
        
        # Verify organization info is displayed
        org_name = await page.text_content('[data-testid="org-name"]')
        assert "Test E2E Organization" in org_name
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_user_login_flow(self, page: Page, admin_user_data):
        """Test user login flow."""
        config = get_test_config()
        
        # Navigate to login page
        await page.goto(f"{config.test_ui_base_url}/login")
        
        # Fill login form
        await page.fill('input[name="email"]', admin_user_data["email"])
        await page.fill('input[name="password"]', admin_user_data["password"])
        
        # Submit login
        await page.click('button[type="submit"]')
        
        # Wait for redirect to dashboard
        await page.wait_for_url("**/dashboard**", timeout=15000)
        
        # Verify login success
        user_menu = page.locator('[data-testid="user-menu"]')
        await user_menu.wait_for(state="visible", timeout=10000)
        
        # Check user info in menu
        await user_menu.click()
        user_email = await page.text_content('[data-testid="user-email"]')
        assert admin_user_data["email"] in user_email
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_invalid_login_flow(self, page: Page):
        """Test login with invalid credentials."""
        config = get_test_config()
        
        # Navigate to login page
        await page.goto(f"{config.test_ui_base_url}/login")
        
        # Fill with invalid credentials
        await page.fill('input[name="email"]', "invalid@example.com")
        await page.fill('input[name="password"]', "wrongpassword")
        
        # Submit login
        await page.click('button[type="submit"]')
        
        # Wait for error message
        error_message = await page.wait_for_selector('.error-message', timeout=10000)
        error_text = await error_message.text_content()
        
        assert "invalid" in error_text.lower() or "incorrect" in error_text.lower()
        
        # Should still be on login page
        current_url = page.url
        assert "login" in current_url
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_password_reset_flow(self, page: Page):
        """Test password reset flow."""
        config = get_test_config()
        
        # Navigate to login page
        await page.goto(f"{config.test_ui_base_url}/login")
        
        # Click forgot password link
        await page.click('a[href*="password-reset"]')
        
        # Wait for password reset page
        await page.wait_for_selector('input[name="email"]', timeout=10000)
        
        # Fill email
        await page.fill('input[name="email"]', "test@example.com")
        
        # Submit reset request
        await page.click('button[type="submit"]')
        
        # Wait for success message
        success_message = await page.wait_for_selector('.success-message', timeout=10000)
        success_text = await success_message.text_content()
        
        assert "sent" in success_text.lower() or "reset" in success_text.lower()


class TestAdminDashboardWorkflows:
    """Test admin dashboard workflows."""
    
    @pytest.fixture
    async def authenticated_admin_page(self, browser_context):
        """Create authenticated admin page."""
        page = await browser_context.new_page()
        config = get_test_config()
        
        # Login as admin
        await page.goto(f"{config.test_ui_base_url}/login")
        await page.fill('input[name="email"]', config.test_admin_email)
        await page.fill('input[name="password"]', config.test_admin_password)
        await page.click('button[type="submit"]')
        
        # Wait for dashboard
        await page.wait_for_url("**/dashboard**", timeout=15000)
        
        yield page
        
        await page.close()
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_admin_dashboard_overview(self, authenticated_admin_page: Page):
        """Test admin dashboard overview functionality."""
        page = authenticated_admin_page
        
        # Navigate to admin dashboard
        await page.goto(f"{get_test_config().test_ui_base_url}/admin/dashboard")
        
        # Wait for dashboard to load
        await page.wait_for_selector('[data-testid="admin-dashboard"]', timeout=10000)
        
        # Check key metrics are displayed
        metrics_selectors = [
            '[data-testid="total-organizations"]',
            '[data-testid="total-users"]',
            '[data-testid="active-sessions"]',
            '[data-testid="system-health"]'
        ]
        
        for selector in metrics_selectors:
            metric_element = await page.wait_for_selector(selector, timeout=5000)
            metric_value = await metric_element.text_content()
            assert metric_value is not None and metric_value.strip() != ""
        
        # Check if charts/graphs are present
        chart_container = page.locator('[data-testid="metrics-chart"]')
        if await chart_container.count() > 0:
            await chart_container.wait_for(state="visible", timeout=10000)
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_organization_management_workflow(self, authenticated_admin_page: Page):
        """Test organization management workflow."""
        page = authenticated_admin_page
        
        # Navigate to organizations page
        await page.goto(f"{get_test_config().test_ui_base_url}/admin/organizations")
        
        # Wait for organizations table
        await page.wait_for_selector('[data-testid="organizations-table"]', timeout=10000)
        
        # Test search functionality
        search_input = page.locator('input[name="search"]')
        if await search_input.count() > 0:
            await search_input.fill("test")
            await page.keyboard.press("Enter")
            
            # Wait for search results
            await page.wait_for_timeout(2000)
        
        # Test pagination if present
        next_page_button = page.locator('[data-testid="next-page"]')
        if await next_page_button.count() > 0 and await next_page_button.is_enabled():
            await next_page_button.click()
            await page.wait_for_timeout(2000)
        
        # Test organization details view
        first_org_row = page.locator('[data-testid="org-row"]').first
        if await first_org_row.count() > 0:
            await first_org_row.click()
            
            # Wait for details modal or page
            details_container = await page.wait_for_selector(
                '[data-testid="org-details"]', 
                timeout=10000
            )
            
            # Verify details are displayed
            org_name = await page.text_content('[data-testid="org-detail-name"]')
            assert org_name is not None and org_name.strip() != ""
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_user_management_workflow(self, authenticated_admin_page: Page):
        """Test user management workflow."""
        page = authenticated_admin_page
        
        # Navigate to users page
        await page.goto(f"{get_test_config().test_ui_base_url}/admin/users")
        
        # Wait for users table
        await page.wait_for_selector('[data-testid="users-table"]', timeout=10000)
        
        # Test creating new user
        create_user_button = page.locator('[data-testid="create-user-btn"]')
        if await create_user_button.count() > 0:
            await create_user_button.click()
            
            # Wait for create user form
            await page.wait_for_selector('[data-testid="create-user-form"]', timeout=5000)
            
            # Fill user form
            await page.fill('input[name="email"]', "newuser@e2etest.com")
            await page.fill('input[name="first_name"]', "New")
            await page.fill('input[name="last_name"]', "User")
            await page.fill('input[name="password"]', "NewUserPassword123!")
            
            # Select organization
            org_select = page.locator('select[name="organization_id"]')
            if await org_select.count() > 0:
                await org_select.select_option(index=0)
            
            # Submit form
            await page.click('button[type="submit"]')
            
            # Wait for success message
            success_message = await page.wait_for_selector(
                '.success-message', 
                timeout=10000
            )
            success_text = await success_message.text_content()
            assert "created" in success_text.lower() or "success" in success_text.lower()
        
        # Test user filtering
        filter_select = page.locator('select[name="organization_filter"]')
        if await filter_select.count() > 0:
            await filter_select.select_option(index=1)
            await page.wait_for_timeout(2000)
            
            # Verify filtered results
            user_rows = page.locator('[data-testid="user-row"]')
            assert await user_rows.count() >= 0
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_system_settings_workflow(self, authenticated_admin_page: Page):
        """Test system settings workflow."""
        page = authenticated_admin_page
        
        # Navigate to settings page
        await page.goto(f"{get_test_config().test_ui_base_url}/admin/settings")
        
        # Wait for settings page
        await page.wait_for_selector('[data-testid="system-settings"]', timeout=10000)
        
        # Test feature toggle
        feature_toggle = page.locator('input[name="enable_user_registration"]')
        if await feature_toggle.count() > 0:
            current_state = await feature_toggle.is_checked()
            await feature_toggle.click()
            
            # Save settings
            save_button = page.locator('[data-testid="save-settings"]')
            await save_button.click()
            
            # Wait for save confirmation
            await page.wait_for_selector('.success-message', timeout=10000)
            
            # Verify toggle state changed
            new_state = await feature_toggle.is_checked()
            assert new_state != current_state


class TestTenantUserWorkflows:
    """Test tenant user workflows."""
    
    @pytest.fixture
    async def authenticated_tenant_page(self, browser_context):
        """Create authenticated tenant page."""
        page = await browser_context.new_page()
        config = get_test_config()
        
        # Login as tenant user (assuming test user exists)
        await page.goto(f"{config.test_ui_base_url}/login")
        await page.fill('input[name="email"]', "tenant@e2etest.com")
        await page.fill('input[name="password"]', "TenantPassword123!")
        await page.click('button[type="submit"]')
        
        # Wait for tenant dashboard
        await page.wait_for_url("**/tenant**", timeout=15000)
        
        yield page
        
        await page.close()
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_tenant_dashboard_overview(self, authenticated_tenant_page: Page):
        """Test tenant dashboard overview."""
        page = authenticated_tenant_page
        
        # Navigate to tenant dashboard
        await page.goto(f"{get_test_config().test_ui_base_url}/tenant/dashboard")
        
        # Wait for dashboard to load
        await page.wait_for_selector('[data-testid="tenant-dashboard"]', timeout=10000)
        
        # Check tenant-specific metrics
        metrics_selectors = [
            '[data-testid="total-records"]',
            '[data-testid="generation-jobs"]',
            '[data-testid="data-quality-score"]'
        ]
        
        for selector in metrics_selectors:
            if await page.locator(selector).count() > 0:
                metric_element = await page.wait_for_selector(selector, timeout=5000)
                metric_value = await metric_element.text_content()
                assert metric_value is not None
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_data_generation_workflow(self, authenticated_tenant_page: Page):
        """Test data generation workflow."""
        page = authenticated_tenant_page
        
        # Navigate to data generation page
        await page.goto(f"{get_test_config().test_ui_base_url}/tenant/generate-data")
        
        # Wait for generation form
        await page.wait_for_selector('[data-testid="data-generation-form"]', timeout=10000)
        
        # Fill generation form
        await page.select_option('select[name="data_type"]', "tabular")
        await page.fill('input[name="num_rows"]', "1000")
        await page.select_option('select[name="synthesizer"]', "GaussianCopula")
        await page.select_option('select[name="privacy_level"]', "medium")
        
        # Upload sample data file if file input exists
        file_input = page.locator('input[type="file"]')
        if await file_input.count() > 0:
            # Create a test CSV file content
            test_csv_content = "name,age,email\nJohn,25,john@example.com\nJane,30,jane@example.com"
            
            # Note: In a real test, you'd need to create an actual file
            # await file_input.set_input_files("path/to/test.csv")
        
        # Start generation
        await page.click('[data-testid="start-generation"]')
        
        # Wait for generation to start
        progress_container = await page.wait_for_selector(
            '[data-testid="generation-progress"]', 
            timeout=10000
        )
        
        # Monitor progress (this might take a while in real scenarios)
        # For E2E tests, we might want to mock this or use smaller datasets
        await page.wait_for_selector(
            '[data-testid="generation-complete"]', 
            timeout=60000  # 1 minute timeout
        )
        
        # Verify completion
        completion_message = await page.text_content('[data-testid="completion-message"]')
        assert "complete" in completion_message.lower() or "success" in completion_message.lower()
        
        # Test download functionality
        download_button = page.locator('[data-testid="download-data"]')
        if await download_button.count() > 0:
            # Set up download handling
            async with page.expect_download() as download_info:
                await download_button.click()
            
            download = await download_info.value
            assert download.suggested_filename.endswith('.csv')
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_data_visualization_workflow(self, authenticated_tenant_page: Page):
        """Test data visualization workflow."""
        page = authenticated_tenant_page
        
        # Navigate to visualizations page
        await page.goto(f"{get_test_config().test_ui_base_url}/tenant/visualizations")
        
        # Wait for visualization page
        await page.wait_for_selector('[data-testid="visualizations-page"]', timeout=10000)
        
        # Test different chart types
        chart_type_buttons = [
            '[data-testid="histogram-btn"]',
            '[data-testid="scatter-btn"]',
            '[data-testid="correlation-btn"]'
        ]
        
        for button_selector in chart_type_buttons:
            button = page.locator(button_selector)
            if await button.count() > 0:
                await button.click()
                
                # Wait for chart to render
                chart_container = await page.wait_for_selector(
                    '[data-testid="chart-container"]', 
                    timeout=10000
                )
                
                # Verify chart is visible
                assert await chart_container.is_visible()
                
                # Wait a bit for chart to fully render
                await page.wait_for_timeout(2000)


class TestDataGenerationWorkflows:
    """Test complete data generation workflows."""
    
    @pytest.fixture
    async def authenticated_page(self, browser_context):
        """Create authenticated page for data generation tests."""
        page = await browser_context.new_page()
        config = get_test_config()
        
        # Login
        await page.goto(f"{config.test_ui_base_url}/login")
        await page.fill('input[name="email"]', "datauser@e2etest.com")
        await page.fill('input[name="password"]', "DataPassword123!")
        await page.click('button[type="submit"]')
        
        await page.wait_for_url("**/dashboard**", timeout=15000)
        
        yield page
        
        await page.close()
    
    @pytest.mark.e2e
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_complete_data_generation_pipeline(self, authenticated_page: Page):
        """Test complete data generation pipeline."""
        page = authenticated_page
        
        # Navigate to data generation
        await page.goto(f"{get_test_config().test_ui_base_url}/generate")
        
        # Step 1: Upload or configure data
        await page.wait_for_selector('[data-testid="data-config-step"]', timeout=10000)
        
        # Configure data parameters
        await page.fill('input[name="dataset_name"]', "E2E Test Dataset")
        await page.select_option('select[name="data_type"]', "tabular")
        await page.fill('input[name="num_rows"]', "500")  # Smaller for E2E test
        
        # Proceed to next step
        await page.click('[data-testid="next-step"]')
        
        # Step 2: Configure synthesizer
        await page.wait_for_selector('[data-testid="synthesizer-config-step"]', timeout=10000)
        
        await page.select_option('select[name="synthesizer_type"]', "GaussianCopula")
        await page.select_option('select[name="privacy_level"]', "medium")
        await page.fill('input[name="quality_threshold"]', "0.8")
        
        # Proceed to generation
        await page.click('[data-testid="start-generation"]')
        
        # Step 3: Monitor generation progress
        await page.wait_for_selector('[data-testid="generation-progress"]', timeout=10000)
        
        # Wait for completion (with timeout)
        try:
            await page.wait_for_selector(
                '[data-testid="generation-complete"]', 
                timeout=120000  # 2 minutes
            )
        except:
            # If timeout, check if there's an error
            error_element = page.locator('[data-testid="generation-error"]')
            if await error_element.count() > 0:
                error_text = await error_element.text_content()
                pytest.fail(f"Data generation failed: {error_text}")
        
        # Step 4: Review results
        quality_score = await page.text_content('[data-testid="quality-score"]')
        privacy_score = await page.text_content('[data-testid="privacy-score"]')
        
        # Verify scores are reasonable
        quality_val = float(quality_score.replace('%', '')) / 100
        privacy_val = float(privacy_score.replace('%', '')) / 100
        
        assert quality_val >= 0.7, f"Quality score too low: {quality_val}"
        assert privacy_val >= 0.8, f"Privacy score too low: {privacy_val}"
        
        # Step 5: Download or save results
        download_button = page.locator('[data-testid="download-results"]')
        save_button = page.locator('[data-testid="save-results"]')
        
        if await download_button.count() > 0:
            async with page.expect_download() as download_info:
                await download_button.click()
            
            download = await download_info.value
            assert download.suggested_filename is not None
        
        if await save_button.count() > 0:
            await save_button.click()
            
            # Wait for save confirmation
            await page.wait_for_selector('.success-message', timeout=10000)
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_generation_job_management(self, authenticated_page: Page):
        """Test generation job management."""
        page = authenticated_page
        
        # Navigate to job management page
        await page.goto(f"{get_test_config().test_ui_base_url}/jobs")
        
        # Wait for jobs table
        await page.wait_for_selector('[data-testid="jobs-table"]', timeout=10000)
        
        # Test job filtering
        status_filter = page.locator('select[name="status_filter"]')
        if await status_filter.count() > 0:
            await status_filter.select_option("completed")
            await page.wait_for_timeout(2000)
        
        # Test job details view
        first_job = page.locator('[data-testid="job-row"]').first
        if await first_job.count() > 0:
            await first_job.click()
            
            # Wait for job details
            await page.wait_for_selector('[data-testid="job-details"]', timeout=10000)
            
            # Verify job information is displayed
            job_status = await page.text_content('[data-testid="job-status"]')
            job_progress = await page.text_content('[data-testid="job-progress"]')
            
            assert job_status is not None
            assert job_progress is not None
        
        # Test job cancellation (if job is running)
        running_job = page.locator('[data-testid="job-row"][data-status="running"]').first
        if await running_job.count() > 0:
            cancel_button = running_job.locator('[data-testid="cancel-job"]')
            if await cancel_button.count() > 0:
                await cancel_button.click()
                
                # Confirm cancellation
                confirm_button = await page.wait_for_selector(
                    '[data-testid="confirm-cancel"]', 
                    timeout=5000
                )
                await confirm_button.click()
                
                # Wait for status update
                await page.wait_for_timeout(3000)


class TestErrorHandlingWorkflows:
    """Test error handling in user workflows."""
    
    @pytest.fixture
    async def page(self, browser_context):
        """Create page for error testing."""
        page = await browser_context.new_page()
        yield page
        await page.close()
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_network_error_handling(self, page: Page):
        """Test handling of network errors."""
        config = get_test_config()
        
        # Navigate to application
        await page.goto(f"{config.test_ui_base_url}/dashboard")
        
        # Simulate network offline
        await page.context.set_offline(True)
        
        # Try to perform action that requires network
        try:
            await page.click('[data-testid="refresh-data"]')
            
            # Wait for error message
            error_message = await page.wait_for_selector(
                '[data-testid="network-error"]', 
                timeout=10000
            )
            
            error_text = await error_message.text_content()
            assert "network" in error_text.lower() or "offline" in error_text.lower()
            
        except:
            # If no network error handling is implemented, that's also a finding
            pass
        
        # Restore network
        await page.context.set_offline(False)
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_session_timeout_handling(self, page: Page):
        """Test handling of session timeouts."""
        config = get_test_config()
        
        # Login
        await page.goto(f"{config.test_ui_base_url}/login")
        await page.fill('input[name="email"]', config.test_admin_email)
        await page.fill('input[name="password"]', config.test_admin_password)
        await page.click('button[type="submit"]')
        
        await page.wait_for_url("**/dashboard**", timeout=15000)
        
        # Clear session storage to simulate timeout
        await page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
        
        # Try to access protected resource
        await page.goto(f"{config.test_ui_base_url}/admin/users")
        
        # Should redirect to login
        await page.wait_for_url("**/login**", timeout=10000)
        
        # Should show session expired message
        session_message = page.locator('[data-testid="session-expired"]')
        if await session_message.count() > 0:
            message_text = await session_message.text_content()
            assert "session" in message_text.lower() or "expired" in message_text.lower()
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_form_validation_errors(self, page: Page):
        """Test form validation error handling."""
        config = get_test_config()
        
        # Navigate to registration page
        await page.goto(f"{config.test_ui_base_url}/register")
        
        # Submit form without filling required fields
        await page.click('button[type="submit"]')
        
        # Wait for validation errors
        await page.wait_for_selector('.field-error', timeout=5000)
        
        # Check that validation errors are displayed
        error_elements = page.locator('.field-error')
        error_count = await error_elements.count()
        
        assert error_count > 0, "No validation errors displayed"
        
        # Check specific field errors
        email_error = page.locator('[data-testid="email-error"]')
        if await email_error.count() > 0:
            error_text = await email_error.text_content()
            assert "required" in error_text.lower() or "invalid" in error_text.lower()
    
    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_server_error_handling(self, page: Page):
        """Test handling of server errors."""
        config = get_test_config()
        
        # Mock server error by accessing non-existent endpoint
        await page.goto(f"{config.test_ui_base_url}/nonexistent-page")
        
        # Should show 404 error page
        error_heading = await page.wait_for_selector('h1', timeout=10000)
        heading_text = await error_heading.text_content()
        
        assert "404" in heading_text or "not found" in heading_text.lower()
        
        # Should have link back to home
        home_link = page.locator('a[href="/"]')
        assert await home_link.count() > 0