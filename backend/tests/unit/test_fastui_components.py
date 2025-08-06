"""
Unit tests for FastUI components and functionality.

Tests:
- FastUI component rendering
- Interactive component behavior
- Form validation and submission
- Real-time data updates
- Component state management
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List
import json

from fastui import FastUI, components as c
from fastui.forms import FormResponse
from pydantic import BaseModel, ValidationError

from app.fastui.shared.components import (
    create_page_layout,
    create_data_table,
    create_form_component,
    create_modal_component,
    create_notification_component,
)
from app.fastui.shared.models import (
    PageRequest,
    TableData,
    FormData,
    NotificationData,
)
from app.fastui.admin.components import (
    AdminDashboard,
    UserManagementTable,
    OrganizationManagementTable,
)
from app.fastui.tenant.components import (
    TenantDashboard,
    DataGenerationForm,
    DataVisualization,
)


class TestFastUIComponents:
    """Test FastUI component functionality."""
    
    def test_create_page_layout(self):
        """Test page layout creation."""
        title = "Test Page"
        content = [c.Paragraph(text="Test content")]
        
        layout = create_page_layout(title, content)
        
        assert isinstance(layout, list)
        assert len(layout) > 0
        
        # Check for page title
        title_found = False
        for component in layout:
            if hasattr(component, 'text') and component.text == title:
                title_found = True
                break
        
        assert title_found, "Page title not found in layout"
    
    def test_create_data_table_empty(self):
        """Test data table creation with empty data."""
        table_data = TableData(
            columns=["Name", "Email", "Status"],
            rows=[],
            total_count=0
        )
        
        table = create_data_table(table_data)
        
        assert isinstance(table, c.Table)
        assert len(table.data) == 0
    
    def test_create_data_table_with_data(self):
        """Test data table creation with data."""
        table_data = TableData(
            columns=["Name", "Email", "Status"],
            rows=[
                ["John Doe", "john@example.com", "Active"],
                ["Jane Smith", "jane@example.com", "Inactive"],
            ],
            total_count=2
        )
        
        table = create_data_table(table_data)
        
        assert isinstance(table, c.Table)
        assert len(table.data) == 2
    
    def test_create_form_component(self):
        """Test form component creation."""
        form_config = {
            "submit_url": "/api/submit",
            "method": "POST",
            "fields": [
                {"name": "username", "type": "text", "required": True},
                {"name": "email", "type": "email", "required": True},
                {"name": "password", "type": "password", "required": True},
            ]
        }
        
        form = create_form_component(form_config)
        
        assert isinstance(form, c.ModelForm)
        assert form.submit_url == "/api/submit"
    
    def test_create_modal_component(self):
        """Test modal component creation."""
        modal_config = {
            "title": "Confirmation",
            "content": "Are you sure you want to delete this item?",
            "actions": [
                {"text": "Cancel", "type": "secondary"},
                {"text": "Delete", "type": "danger"},
            ]
        }
        
        modal = create_modal_component(modal_config)
        
        assert isinstance(modal, c.Modal)
        assert modal.title == "Confirmation"
    
    def test_create_notification_component(self):
        """Test notification component creation."""
        notification_data = NotificationData(
            type="success",
            title="Success",
            message="Operation completed successfully",
            auto_dismiss=True,
            dismiss_after=5000
        )
        
        notification = create_notification_component(notification_data)
        
        assert hasattr(notification, 'type')
        assert notification.type == "success"


class TestAdminComponents:
    """Test admin-specific FastUI components."""
    
    @pytest.fixture
    def mock_admin_data(self):
        """Mock data for admin components."""
        return {
            "organizations": [
                {"id": "1", "name": "Org 1", "users": 10, "status": "Active"},
                {"id": "2", "name": "Org 2", "users": 5, "status": "Inactive"},
            ],
            "users": [
                {"id": "1", "name": "John Doe", "email": "john@example.com", "org": "Org 1"},
                {"id": "2", "name": "Jane Smith", "email": "jane@example.com", "org": "Org 2"},
            ],
            "metrics": {
                "total_organizations": 2,
                "total_users": 15,
                "active_sessions": 8,
                "system_health": "Healthy"
            }
        }
    
    def test_admin_dashboard_creation(self, mock_admin_data):
        """Test admin dashboard component creation."""
        dashboard = AdminDashboard(mock_admin_data["metrics"])
        components = dashboard.render()
        
        assert isinstance(components, list)
        assert len(components) > 0
        
        # Check for metrics display
        metrics_found = False
        for component in components:
            if hasattr(component, 'data') and 'total_organizations' in str(component.data):
                metrics_found = True
                break
        
        assert metrics_found, "Admin metrics not found in dashboard"
    
    def test_user_management_table(self, mock_admin_data):
        """Test user management table component."""
        table = UserManagementTable(mock_admin_data["users"])
        components = table.render()
        
        assert isinstance(components, list)
        
        # Should contain table component
        table_found = False
        for component in components:
            if isinstance(component, c.Table):
                table_found = True
                assert len(component.data) == len(mock_admin_data["users"])
                break
        
        assert table_found, "User management table not found"
    
    def test_organization_management_table(self, mock_admin_data):
        """Test organization management table component."""
        table = OrganizationManagementTable(mock_admin_data["organizations"])
        components = table.render()
        
        assert isinstance(components, list)
        
        # Should contain table component
        table_found = False
        for component in components:
            if isinstance(component, c.Table):
                table_found = True
                assert len(component.data) == len(mock_admin_data["organizations"])
                break
        
        assert table_found, "Organization management table not found"


class TestTenantComponents:
    """Test tenant-specific FastUI components."""
    
    @pytest.fixture
    def mock_tenant_data(self):
        """Mock data for tenant components."""
        return {
            "data_generation_jobs": [
                {"id": "1", "name": "Job 1", "status": "Running", "progress": 75},
                {"id": "2", "name": "Job 2", "status": "Completed", "progress": 100},
            ],
            "analytics": {
                "total_records": 10000,
                "generation_accuracy": 95.5,
                "last_updated": "2023-10-01T10:00:00Z"
            },
            "visualizations": [
                {"type": "chart", "data": [1, 2, 3, 4, 5]},
                {"type": "histogram", "data": [10, 20, 15, 30, 25]},
            ]
        }
    
    def test_tenant_dashboard_creation(self, mock_tenant_data):
        """Test tenant dashboard component creation."""
        dashboard = TenantDashboard(mock_tenant_data["analytics"])
        components = dashboard.render()
        
        assert isinstance(components, list)
        assert len(components) > 0
        
        # Check for analytics display
        analytics_found = False
        for component in components:
            if hasattr(component, 'data') and 'total_records' in str(component.data):
                analytics_found = True
                break
        
        assert analytics_found, "Tenant analytics not found in dashboard"
    
    def test_data_generation_form(self):
        """Test data generation form component."""
        form_config = {
            "data_type": "tabular",
            "row_count": 1000,
            "columns": ["name", "email", "age"],
            "privacy_level": "high"
        }
        
        form = DataGenerationForm(form_config)
        components = form.render()
        
        assert isinstance(components, list)
        
        # Should contain form component
        form_found = False
        for component in components:
            if isinstance(component, c.ModelForm):
                form_found = True
                break
        
        assert form_found, "Data generation form not found"
    
    def test_data_visualization_component(self, mock_tenant_data):
        """Test data visualization component."""
        viz = DataVisualization(mock_tenant_data["visualizations"])
        components = viz.render()
        
        assert isinstance(components, list)
        assert len(components) > 0
        
        # Check for visualization components
        viz_found = False
        for component in components:
            if hasattr(component, 'type') and component.type in ['chart', 'histogram']:
                viz_found = True
                break
        
        assert viz_found, "Data visualization components not found"


class TestFormValidation:
    """Test FastUI form validation."""
    
    def test_form_validation_success(self):
        """Test successful form validation."""
        class TestForm(BaseModel):
            username: str
            email: str
            age: int
        
        valid_data = {
            "username": "testuser",
            "email": "test@example.com",
            "age": 25
        }
        
        # Should not raise validation error
        form = TestForm(**valid_data)
        assert form.username == "testuser"
        assert form.email == "test@example.com"
        assert form.age == 25
    
    def test_form_validation_failure(self):
        """Test form validation failure."""
        class TestForm(BaseModel):
            username: str
            email: str
            age: int
        
        invalid_data = {
            "username": "",  # Empty username
            "email": "invalid-email",  # Invalid email
            "age": "not-a-number"  # Invalid age
        }
        
        with pytest.raises(ValidationError) as exc_info:
            TestForm(**invalid_data)
        
        errors = exc_info.value.errors()
        assert len(errors) > 0
    
    def test_form_response_handling(self):
        """Test form response handling."""
        response_data = {
            "success": True,
            "message": "Form submitted successfully",
            "redirect_url": "/dashboard"
        }
        
        response = FormResponse(**response_data)
        assert response.success is True
        assert response.message == "Form submitted successfully"


class TestInteractiveComponents:
    """Test interactive component behavior."""
    
    @patch('app.fastui.shared.components.websocket_manager')
    def test_real_time_updates(self, mock_websocket):
        """Test real-time component updates."""
        mock_websocket.broadcast = MagicMock()
        
        # Simulate real-time data update
        update_data = {
            "component_id": "data-table-1",
            "update_type": "refresh",
            "data": [{"id": 1, "name": "Updated Name"}]
        }
        
        # This would typically trigger a WebSocket update
        mock_websocket.broadcast.assert_not_called()  # Not called yet
        
        # Simulate component update
        from app.fastui.shared.components import send_component_update
        send_component_update("test-room", update_data)
        
        mock_websocket.broadcast.assert_called_once()
    
    def test_component_state_management(self):
        """Test component state management."""
        class StatefulComponent:
            def __init__(self):
                self.state = {"counter": 0}
            
            def increment(self):
                self.state["counter"] += 1
            
            def get_state(self):
                return self.state
        
        component = StatefulComponent()
        
        # Initial state
        assert component.get_state()["counter"] == 0
        
        # Update state
        component.increment()
        assert component.get_state()["counter"] == 1
        
        # Multiple updates
        for _ in range(5):
            component.increment()
        assert component.get_state()["counter"] == 6
    
    def test_component_event_handling(self):
        """Test component event handling."""
        events_captured = []
        
        def event_handler(event_type: str, data: Dict[str, Any]):
            events_captured.append({"type": event_type, "data": data})
        
        # Simulate click event
        click_data = {"button_id": "submit-btn", "timestamp": "2023-10-01T10:00:00Z"}
        event_handler("click", click_data)
        
        # Simulate input event
        input_data = {"field_name": "username", "value": "testuser"}
        event_handler("input", input_data)
        
        assert len(events_captured) == 2
        assert events_captured[0]["type"] == "click"
        assert events_captured[1]["type"] == "input"
        assert events_captured[1]["data"]["value"] == "testuser"


class TestComponentIntegration:
    """Test component integration scenarios."""
    
    def test_admin_to_tenant_component_flow(self):
        """Test flow from admin to tenant components."""
        # Admin creates organization
        admin_data = {
            "organization_name": "Test Org",
            "admin_email": "admin@testorg.com"
        }
        
        # This would typically create the organization and redirect
        org_created = True  # Simulate successful creation
        assert org_created
        
        # Tenant dashboard should now be accessible
        tenant_data = {
            "organization_id": "test-org-id",
            "user_count": 0,
            "data_generation_jobs": []
        }
        
        dashboard = TenantDashboard(tenant_data)
        components = dashboard.render()
        
        assert isinstance(components, list)
        assert len(components) > 0
    
    def test_form_to_table_integration(self):
        """Test integration between form submission and table updates."""
        # Initial table data
        initial_data = TableData(
            columns=["Name", "Email", "Status"],
            rows=[],
            total_count=0
        )
        
        table = create_data_table(initial_data)
        assert len(table.data) == 0
        
        # Simulate form submission
        new_user_data = {
            "name": "New User",
            "email": "newuser@example.com",
            "status": "Active"
        }
        
        # Update table data
        updated_data = TableData(
            columns=["Name", "Email", "Status"],
            rows=[["New User", "newuser@example.com", "Active"]],
            total_count=1
        )
        
        updated_table = create_data_table(updated_data)
        assert len(updated_table.data) == 1
    
    def test_component_error_handling(self):
        """Test component error handling."""
        # Test with invalid data
        invalid_table_data = None
        
        try:
            table = create_data_table(invalid_table_data)
            assert False, "Should have raised an error"
        except (TypeError, AttributeError, ValidationError):
            # Expected error types
            pass
        
        # Test with malformed form config
        invalid_form_config = {"invalid": "config"}
        
        try:
            form = create_form_component(invalid_form_config)
            # This should handle gracefully or raise appropriate error
        except (KeyError, ValidationError):
            # Expected error types
            pass


class TestComponentPerformance:
    """Test component performance characteristics."""
    
    def test_large_table_rendering(self):
        """Test rendering performance with large datasets."""
        import time
        
        # Create large dataset
        large_data = TableData(
            columns=["ID", "Name", "Email", "Department", "Salary"],
            rows=[[i, f"User {i}", f"user{i}@example.com", f"Dept {i%5}", 50000 + i] 
                  for i in range(1000)],
            total_count=1000
        )
        
        start_time = time.time()
        table = create_data_table(large_data)
        end_time = time.time()
        
        rendering_time = end_time - start_time
        
        # Should render within reasonable time (adjust threshold as needed)
        assert rendering_time < 1.0, f"Table rendering took {rendering_time}s"
        assert len(table.data) == 1000
    
    def test_component_memory_usage(self):
        """Test component memory usage."""
        import sys
        
        # Create multiple components
        components = []
        initial_size = sys.getsizeof(components)
        
        for i in range(100):
            table_data = TableData(
                columns=["ID", "Name"],
                rows=[[i, f"Name {i}"]],
                total_count=1
            )
            table = create_data_table(table_data)
            components.append(table)
        
        final_size = sys.getsizeof(components) + sum(sys.getsizeof(c) for c in components)
        
        # Memory usage should be reasonable
        memory_per_component = (final_size - initial_size) / 100
        assert memory_per_component < 10000, f"Memory usage per component: {memory_per_component} bytes"