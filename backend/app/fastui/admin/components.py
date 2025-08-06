"""
Admin portal UI components for FastUI.

This module provides reusable UI components for the admin portal,
including dashboards, tables, forms, and charts.
"""

from typing import List, Dict, Any, Optional, Union
from datetime import datetime
from uuid import UUID
from fastui import AnyComponent
from fastui.components import (
    Page, Heading, Paragraph, Div, Card, Grid, Table, Button, Link,
    Form, Input, Select, Textarea, Checkbox, Modal, Toast, Badge,
    Chart, Progress, Spinner, Tabs, Tab, Details, Summary
)
from fastui.events import GoToEvent, BackEvent, PageEvent
from .models import (
    AdminDashboardStats, OrganizationSummary, UserSummary, AdminUserSummary,
    SystemHealthInfo, SecurityMetrics, RLSStatusInfo, SystemAlert,
    SystemStatus, OrganizationStatus
)
from ..config import ui_settings, get_theme_config


class AdminComponents:
    """Factory class for admin UI components."""
    
    @staticmethod
    def create_admin_layout(
        content: List[AnyComponent],
        current_admin: Dict[str, Any],
        active_nav: str = ""
    ) -> List[AnyComponent]:
        """Create standard admin layout with navigation."""
        return [
            Page(
                components=[
                    # Header/Navbar
                    Div(
                        class_name="bg-white shadow-sm border-b border-gray-200",
                        components=[
                            Div(
                                class_name="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8",
                                components=[
                                    Div(
                                        class_name="flex justify-between items-center py-4",
                                        components=[
                                            # Logo and title
                                            Div(
                                                class_name="flex items-center space-x-4",
                                                components=[
                                                    Heading(
                                                        f"{ui_settings.app_name} - Admin",
                                                        level=2,
                                                        class_name="text-xl font-semibold text-gray-900"
                                                    )
                                                ]
                                            ),
                                            # User menu
                                            Div(
                                                class_name="flex items-center space-x-4",
                                                components=[
                                                    Paragraph(
                                                        f"Welcome, {current_admin.get('username', 'Admin')}",
                                                        class_name="text-sm text-gray-700"
                                                    ),
                                                    Button(
                                                        "Profile",
                                                        on_click=GoToEvent(url="/admin/profile"),
                                                        class_name="btn-sm btn-outline"
                                                    ),
                                                    Button(
                                                        "Logout",
                                                        on_click=GoToEvent(url="/api/auth/admin/logout"),
                                                        class_name="btn-sm btn-outline"
                                                    )
                                                ]
                                            )
                                        ]
                                    )
                                ]
                            )
                        ]
                    ),
                    
                    # Main content area with sidebar
                    Div(
                        class_name="flex min-h-screen bg-gray-50",
                        components=[
                            # Sidebar navigation
                            AdminComponents._create_sidebar(active_nav),
                            
                            # Main content
                            Div(
                                class_name="flex-1 flex flex-col overflow-hidden",
                                components=[
                                    Div(
                                        class_name="flex-1 overflow-auto",
                                        components=[
                                            Div(
                                                class_name="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8",
                                                components=content
                                            )
                                        ]
                                    )
                                ]
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def _create_sidebar(active_nav: str = "") -> AnyComponent:
        """Create admin sidebar navigation."""
        nav_items = [
            {"label": "Dashboard", "url": "/admin", "icon": "📊", "key": "dashboard"},
            {"label": "Organizations", "url": "/admin/organizations", "icon": "🏢", "key": "organizations"},
            {"label": "Users", "url": "/admin/users", "icon": "👥", "key": "users"},
            {"label": "Admin Users", "url": "/admin/admin-users", "icon": "👑", "key": "admin-users"},
            {"label": "System Health", "url": "/admin/system/health", "icon": "💚", "key": "health"},
            {"label": "Security", "url": "/admin/system/security", "icon": "🔒", "key": "security"},
            {"label": "RLS Status", "url": "/admin/system/rls", "icon": "🛡️", "key": "rls"},
            {"label": "Audit Logs", "url": "/admin/audit", "icon": "📋", "key": "audit"}
        ]
        
        nav_components = []
        for item in nav_items:
            is_active = active_nav == item["key"]
            nav_components.append(
                Link(
                    components=[
                        Div(
                            class_name=f"flex items-center space-x-3 px-4 py-2 text-sm rounded-md {'bg-blue-100 text-blue-700' if is_active else 'text-gray-700 hover:bg-gray-100'}",
                            components=[
                                Paragraph(item["icon"], class_name="text-lg"),
                                Paragraph(item["label"])
                            ]
                        )
                    ],
                    on_click=GoToEvent(url=item["url"])
                )
            )
        
        return Div(
            class_name="w-64 bg-white shadow-sm border-r border-gray-200",
            components=[
                Div(
                    class_name="p-4",
                    components=[
                        Heading("Navigation", level=3, class_name="text-sm font-medium text-gray-500 uppercase mb-4"),
                        Div(
                            class_name="space-y-1",
                            components=nav_components
                        )
                    ]
                )
            ]
        )
    
    @staticmethod
    def create_dashboard_stats(stats: AdminDashboardStats) -> List[AnyComponent]:
        """Create dashboard statistics cards."""
        status_colors = {
            SystemStatus.HEALTHY: "text-green-600",
            SystemStatus.WARNING: "text-yellow-600", 
            SystemStatus.CRITICAL: "text-red-600",
            SystemStatus.MAINTENANCE: "text-blue-600"
        }
        
        return [
            Heading("System Overview", level=1, class_name="mb-6"),
            Grid(
                columns=4,
                gap=6,
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Organizations", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                str(stats.total_organizations),
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                f"{stats.active_organizations} active",
                                class_name="text-sm text-gray-600 mt-1"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Total Users", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                str(stats.total_users),
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                f"{stats.active_sessions} active sessions",
                                class_name="text-sm text-gray-600 mt-1"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("System Status", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                stats.system_status.value.title(),
                                class_name=f"text-3xl font-bold mt-2 {status_colors.get(stats.system_status, 'text-gray-900')}"
                            ),
                            Paragraph(
                                f"{stats.uptime_percentage:.1f}% uptime",
                                class_name="text-sm text-gray-600 mt-1"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("API Requests", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                f"{stats.api_requests_24h:,}",
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                "Last 24 hours",
                                class_name="text-sm text-gray-600 mt-1"
                            )
                        ]
                    )
                ]
            ),
            
            # Additional metrics row
            Grid(
                columns=3,
                gap=6,
                class_name="mt-6",
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Data Generated", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                f"{stats.data_generated_24h:,} rows",
                                class_name="text-2xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph("Last 24 hours", class_name="text-sm text-gray-600 mt-1")
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Storage Used", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                f"{stats.storage_used_mb:.1f} MB",
                                class_name="text-2xl font-bold text-gray-900 mt-2"
                            ),
                            Progress(value=min(stats.storage_used_mb / 1000, 100), class_name="mt-2")
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Admin Users", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                str(stats.total_admin_users),
                                class_name="text-2xl font-bold text-gray-900 mt-2"
                            ),
                            Button(
                                "Manage",
                                on_click=GoToEvent(url="/admin/admin-users"),
                                class_name="btn-sm btn-primary mt-2"
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def create_organizations_table(
        organizations: List[OrganizationSummary],
        page: int = 1,
        total_pages: int = 1
    ) -> List[AnyComponent]:
        """Create organizations table."""
        status_badges = {
            OrganizationStatus.ACTIVE: {"text": "Active", "class": "bg-green-100 text-green-800"},
            OrganizationStatus.INACTIVE: {"text": "Inactive", "class": "bg-gray-100 text-gray-800"},
            OrganizationStatus.SUSPENDED: {"text": "Suspended", "class": "bg-red-100 text-red-800"},
            OrganizationStatus.PENDING: {"text": "Pending", "class": "bg-yellow-100 text-yellow-800"}
        }
        
        table_data = []
        for org in organizations:
            status_info = status_badges.get(org.status, {"text": "Unknown", "class": "bg-gray-100 text-gray-800"})
            table_data.append({
                "Name": org.name,
                "Domain": org.domain or "N/A",
                "Status": Badge(status_info["text"], class_name=status_info["class"]),
                "Users": str(org.user_count),
                "Created": org.created_at.strftime("%Y-%m-%d") if org.created_at else "N/A",
                "Last Activity": org.last_activity.strftime("%Y-%m-%d %H:%M") if org.last_activity else "Never",
                "Actions": Div(
                    class_name="flex space-x-2",
                    components=[
                        Button(
                            "View",
                            on_click=GoToEvent(url=f"/admin/organizations/{org.id}"),
                            class_name="btn-xs btn-outline"
                        ),
                        Button(
                            "Edit",
                            on_click=GoToEvent(url=f"/admin/organizations/{org.id}/edit"),
                            class_name="btn-xs btn-primary"
                        )
                    ]
                )
            })
        
        components = [
            Div(
                class_name="flex justify-between items-center mb-6",
                components=[
                    Heading("Organizations", level=1),
                    Button(
                        "Create Organization",
                        on_click=GoToEvent(url="/admin/organizations/create"),
                        class_name="btn-primary"
                    )
                ]
            ),
            
            Card(
                components=[
                    Table(
                        data=table_data,
                        columns=["Name", "Domain", "Status", "Users", "Created", "Last Activity", "Actions"]
                    )
                ]
            )
        ]
        
        # Add pagination if needed
        if total_pages > 1:
            components.append(AdminComponents._create_pagination(page, total_pages, "/admin/organizations"))
        
        return components
    
    @staticmethod
    def create_users_table(
        users: List[UserSummary],
        page: int = 1,
        total_pages: int = 1
    ) -> List[AnyComponent]:
        """Create users table."""
        table_data = []
        for user in users:
            table_data.append({
                "Email": user.email,
                "Name": f"{user.first_name} {user.last_name}",
                "Organization": user.organization_name,
                "Status": Badge("Active" if user.is_active else "Inactive", 
                             class_name="bg-green-100 text-green-800" if user.is_active else "bg-red-100 text-red-800"),
                "Admin": "Yes" if user.is_admin else "No",
                "Last Login": user.last_login_at.strftime("%Y-%m-%d %H:%M") if user.last_login_at else "Never",
                "Created": user.created_at.strftime("%Y-%m-%d") if user.created_at else "N/A",
                "Actions": Div(
                    class_name="flex space-x-2",
                    components=[
                        Button(
                            "View",
                            on_click=GoToEvent(url=f"/admin/users/{user.id}"),
                            class_name="btn-xs btn-outline"
                        ),
                        Button(
                            "Edit",
                            on_click=GoToEvent(url=f"/admin/users/{user.id}/edit"),
                            class_name="btn-xs btn-primary"
                        )
                    ]
                )
            })
        
        components = [
            Heading("Organization Users", level=1, class_name="mb-6"),
            Card(
                components=[
                    Table(
                        data=table_data,
                        columns=["Email", "Name", "Organization", "Status", "Admin", "Last Login", "Created", "Actions"]
                    )
                ]
            )
        ]
        
        if total_pages > 1:
            components.append(AdminComponents._create_pagination(page, total_pages, "/admin/users"))
        
        return components
    
    @staticmethod
    def create_admin_users_table(
        admin_users: List[AdminUserSummary],
        page: int = 1,
        total_pages: int = 1,
        current_admin_id: str = ""
    ) -> List[AnyComponent]:
        """Create admin users table."""
        table_data = []
        for admin in admin_users:
            is_current_user = str(admin.id) == current_admin_id
            table_data.append({
                "Username": admin.username + (" (You)" if is_current_user else ""),
                "Email": admin.email,
                "Name": f"{admin.first_name} {admin.last_name}",
                "Status": Badge("Active" if admin.is_active else "Inactive",
                             class_name="bg-green-100 text-green-800" if admin.is_active else "bg-red-100 text-red-800"),
                "Super Admin": Badge("Yes" if admin.is_super_admin else "No",
                                   class_name="bg-blue-100 text-blue-800" if admin.is_super_admin else "bg-gray-100 text-gray-800"),
                "Last Login": admin.last_login_at.strftime("%Y-%m-%d %H:%M") if admin.last_login_at else "Never",
                "Created": admin.created_at.strftime("%Y-%m-%d") if admin.created_at else "N/A",
                "Actions": Div(
                    class_name="flex space-x-2",
                    components=[
                        Button(
                            "View",
                            on_click=GoToEvent(url=f"/admin/admin-users/{admin.id}"),
                            class_name="btn-xs btn-outline"
                        ),
                        Button(
                            "Edit",
                            on_click=GoToEvent(url=f"/admin/admin-users/{admin.id}/edit"),
                            class_name="btn-xs btn-primary",
                            disabled=is_current_user  # Can't edit yourself
                        )
                    ]
                )
            })
        
        components = [
            Div(
                class_name="flex justify-between items-center mb-6",
                components=[
                    Heading("Admin Users", level=1),
                    Button(
                        "Create Admin User",
                        on_click=GoToEvent(url="/admin/admin-users/create"),
                        class_name="btn-primary"
                    )
                ]
            ),
            
            Card(
                components=[
                    Table(
                        data=table_data,
                        columns=["Username", "Email", "Name", "Status", "Super Admin", "Last Login", "Created", "Actions"]
                    )
                ]
            )
        ]
        
        if total_pages > 1:
            components.append(AdminComponents._create_pagination(page, total_pages, "/admin/admin-users"))
        
        return components
    
    @staticmethod
    def create_system_health_panel(health_info: SystemHealthInfo) -> List[AnyComponent]:
        """Create system health monitoring panel."""
        status_colors = {
            "healthy": "text-green-600",
            "warning": "text-yellow-600",
            "critical": "text-red-600",
            "unknown": "text-gray-600"
        }
        
        return [
            Heading("System Health Monitor", level=1, class_name="mb-6"),
            
            Grid(
                columns=2,
                gap=6,
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Overall Status", level=3, class_name="mb-4"),
                            Paragraph(
                                health_info.status.value.title(),
                                class_name=f"text-2xl font-bold {status_colors.get(health_info.status.value, 'text-gray-600')}"
                            ),
                            Div(
                                class_name="mt-4 space-y-2",
                                components=[
                                    Div(
                                        class_name="flex justify-between",
                                        components=[
                                            Paragraph("Database:"),
                                            Paragraph(health_info.database_status, 
                                                    class_name=status_colors.get(health_info.database_status.lower(), "text-gray-600"))
                                        ]
                                    ),
                                    Div(
                                        class_name="flex justify-between",
                                        components=[
                                            Paragraph("Redis:"),
                                            Paragraph(health_info.redis_status,
                                                    class_name=status_colors.get(health_info.redis_status.lower(), "text-gray-600"))
                                        ]
                                    ),
                                    Div(
                                        class_name="flex justify-between",
                                        components=[
                                            Paragraph("RLS:"),
                                            Paragraph("Enabled" if health_info.rls_enabled else "Disabled",
                                                    class_name="text-green-600" if health_info.rls_enabled else "text-yellow-600")
                                        ]
                                    )
                                ]
                            )
                        ]
                    ),
                    
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Performance Metrics", level=3, class_name="mb-4"),
                            Div(
                                class_name="space-y-3",
                                components=[
                                    Div(
                                        components=[
                                            Paragraph("Memory Usage", class_name="text-sm text-gray-600"),
                                            Progress(
                                                value=min(health_info.memory_usage_mb / 1024, 100),  # Assume 1GB max for visualization
                                                class_name="mt-1"
                                            ),
                                            Paragraph(f"{health_info.memory_usage_mb:.1f} MB", 
                                                    class_name="text-xs text-gray-500 mt-1")
                                        ]
                                    ),
                                    Div(
                                        components=[
                                            Paragraph("CPU Usage", class_name="text-sm text-gray-600"),
                                            Progress(value=health_info.cpu_usage_percent, class_name="mt-1"),
                                            Paragraph(f"{health_info.cpu_usage_percent:.1f}%", 
                                                    class_name="text-xs text-gray-500 mt-1")
                                        ]
                                    ),
                                    Div(
                                        components=[
                                            Paragraph("Disk Usage", class_name="text-sm text-gray-600"),
                                            Progress(value=health_info.disk_usage_percent, class_name="mt-1"),
                                            Paragraph(f"{health_info.disk_usage_percent:.1f}%", 
                                                    class_name="text-xs text-gray-500 mt-1")
                                        ]
                                    )
                                ]
                            )
                        ]
                    )
                ]
            ),
            
            # Additional metrics
            Grid(
                columns=3,
                gap=6,
                class_name="mt-6",
                components=[
                    Card(
                        class_name="p-6 text-center",
                        components=[
                            Paragraph(f"{health_info.uptime_seconds // 3600}h {(health_info.uptime_seconds % 3600) // 60}m",
                                    class_name="text-2xl font-bold text-gray-900"),
                            Paragraph("Uptime", class_name="text-sm text-gray-600 mt-1")
                        ]
                    ),
                    Card(
                        class_name="p-6 text-center",
                        components=[
                            Paragraph(str(health_info.active_connections),
                                    class_name="text-2xl font-bold text-gray-900"),
                            Paragraph("Active Connections", class_name="text-sm text-gray-600 mt-1")
                        ]
                    ),
                    Card(
                        class_name="p-6 text-center",
                        components=[
                            Paragraph(f"{health_info.error_rate_1h:.2f}%",
                                    class_name="text-2xl font-bold text-gray-900"),
                            Paragraph("Error Rate (1h)", class_name="text-sm text-gray-600 mt-1")
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def _create_pagination(page: int, total_pages: int, base_url: str) -> AnyComponent:
        """Create pagination component."""
        pagination_items = []
        
        # Previous button
        if page > 1:
            pagination_items.append(
                Button(
                    "Previous",
                    on_click=GoToEvent(url=f"{base_url}?page={page-1}"),
                    class_name="btn-sm btn-outline"
                )
            )
        
        # Page numbers (show up to 5 pages around current)
        start_page = max(1, page - 2)
        end_page = min(total_pages, page + 2)
        
        for p in range(start_page, end_page + 1):
            pagination_items.append(
                Button(
                    str(p),
                    on_click=GoToEvent(url=f"{base_url}?page={p}"),
                    class_name=f"btn-sm {'btn-primary' if p == page else 'btn-outline'}"
                )
            )
        
        # Next button
        if page < total_pages:
            pagination_items.append(
                Button(
                    "Next",
                    on_click=GoToEvent(url=f"{base_url}?page={page+1}"),
                    class_name="btn-sm btn-outline"
                )
            )
        
        return Div(
            class_name="flex justify-center space-x-2 mt-6",
            components=pagination_items
        )