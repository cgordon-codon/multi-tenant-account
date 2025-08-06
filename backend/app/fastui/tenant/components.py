"""
Tenant portal UI components for FastUI.

This module provides reusable UI components for the tenant portal,
including dashboards, user management, data generation interfaces, and settings.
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
    TenantDashboardStats, OrganizationUserSummary, DataGenerationJob,
    QualityMetrics, DataGenerationStatus, UserRole, GenerationProgress
)
from ..config import ui_settings, get_theme_config


class TenantComponents:
    """Factory class for tenant UI components."""
    
    @staticmethod
    def create_tenant_layout(
        content: List[AnyComponent],
        current_user: Dict[str, Any],
        active_nav: str = ""
    ) -> List[AnyComponent]:
        """Create standard tenant layout with navigation."""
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
                                            # Logo and organization
                                            Div(
                                                class_name="flex items-center space-x-4",
                                                components=[
                                                    Heading(
                                                        current_user.get('organization_name', 'Organization'),
                                                        level=2,
                                                        class_name="text-xl font-semibold text-gray-900"
                                                    ),
                                                    Badge(
                                                        ui_settings.app_name,
                                                        class_name="bg-blue-100 text-blue-800 text-xs"
                                                    )
                                                ]
                                            ),
                                            # User menu
                                            Div(
                                                class_name="flex items-center space-x-4",
                                                components=[
                                                    Paragraph(
                                                        f"Welcome, {current_user.get('first_name', '')} {current_user.get('last_name', '')}",
                                                        class_name="text-sm text-gray-700"
                                                    ),
                                                    Button(
                                                        "Settings",
                                                        on_click=GoToEvent(url="/settings"),
                                                        class_name="btn-sm btn-outline"
                                                    ),
                                                    Button(
                                                        "Logout",
                                                        on_click=GoToEvent(url="/api/auth/logout"),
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
                            TenantComponents._create_sidebar(active_nav, current_user),
                            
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
    def _create_sidebar(active_nav: str = "", current_user: Dict[str, Any] = None) -> AnyComponent:
        """Create tenant sidebar navigation."""
        nav_items = [
            {"label": "Dashboard", "url": "/dashboard", "icon": "📊", "key": "dashboard"},
            {"label": "Data Generation", "url": "/data-generation", "icon": "🔬", "key": "data-generation"},
            {"label": "Generation History", "url": "/data-generation/history", "icon": "📋", "key": "history"},
            {"label": "Quality Reports", "url": "/data-generation/quality", "icon": "📈", "key": "quality"},
            {"label": "Users", "url": "/users", "icon": "👥", "key": "users"},
            {"label": "API Usage", "url": "/api-usage", "icon": "🔗", "key": "api-usage"},
            {"label": "Settings", "url": "/settings", "icon": "⚙️", "key": "settings"}
        ]
        
        # Filter nav items based on user role if needed
        user_role = current_user.get('is_admin', False) if current_user else False
        if not user_role:
            # Regular users can't see all features
            nav_items = [item for item in nav_items if item["key"] not in ["users", "settings"]]
        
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
    def create_dashboard_stats(stats: TenantDashboardStats) -> List[AnyComponent]:
        """Create tenant dashboard statistics cards."""
        return [
            Heading("Organization Dashboard", level=1, class_name="mb-6"),
            Grid(
                columns=4,
                gap=6,
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Users", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                str(stats.total_users),
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                f"{stats.active_users} active",
                                class_name="text-sm text-gray-600 mt-1"
                            ),
                            Button(
                                "Manage",
                                on_click=GoToEvent(url="/users"),
                                class_name="mt-4 btn-primary btn-sm"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Data Generation", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                str(stats.data_generation_jobs),
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                "Total jobs",
                                class_name="text-sm text-gray-600 mt-1"
                            ),
                            Button(
                                "Generate",
                                on_click=GoToEvent(url="/data-generation"),
                                class_name="mt-4 btn-primary btn-sm"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Rows Generated", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                f"{stats.rows_generated_total:,}",
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                f"{stats.rows_generated_30d:,} this month",
                                class_name="text-sm text-gray-600 mt-1"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("API Usage", level=3, class_name="text-sm font-medium text-gray-500"),
                            Paragraph(
                                f"{stats.api_calls_30d:,}",
                                class_name="text-3xl font-bold text-gray-900 mt-2"
                            ),
                            Paragraph(
                                "Calls this month",
                                class_name="text-sm text-gray-600 mt-1"
                            ),
                            Button(
                                "Details",
                                on_click=GoToEvent(url="/api-usage"),
                                class_name="mt-4 btn-primary btn-sm"
                            )
                        ]
                    )
                ]
            ),
            
            # Recent activity section
            Grid(
                columns=2,
                gap=6,
                class_name="mt-8",
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Quick Actions", level=3, class_name="mb-4"),
                            Div(
                                class_name="space-y-3",
                                components=[
                                    Button(
                                        "🔬 Generate New Dataset",
                                        on_click=GoToEvent(url="/data-generation"),
                                        class_name="w-full btn-primary justify-start"
                                    ),
                                    Button(
                                        "👥 Add New User",
                                        on_click=GoToEvent(url="/users/create"),
                                        class_name="w-full btn-secondary justify-start"
                                    ),
                                    Button(
                                        "📊 View Quality Reports",
                                        on_click=GoToEvent(url="/data-generation/quality"),
                                        class_name="w-full btn-outline justify-start"
                                    ),
                                    Button(
                                        "📋 Generation History",
                                        on_click=GoToEvent(url="/data-generation/history"),
                                        class_name="w-full btn-outline justify-start"
                                    )
                                ]
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Storage & Limits", level=3, class_name="mb-4"),
                            Div(
                                class_name="space-y-4",
                                components=[
                                    Div(
                                        components=[
                                            Paragraph("Storage Used", class_name="text-sm text-gray-600"),
                                            Progress(
                                                value=min(stats.storage_used_mb / 1000, 100),  # Assume 1GB limit for visualization
                                                class_name="mt-1"
                                            ),
                                            Paragraph(f"{stats.storage_used_mb:.1f} MB", 
                                                    class_name="text-xs text-gray-500 mt-1")
                                        ]
                                    ),
                                    Paragraph(
                                        f"Last generation: {stats.last_generation_job.strftime('%Y-%m-%d %H:%M') if stats.last_generation_job else 'Never'}",
                                        class_name="text-sm text-gray-600"
                                    )
                                ]
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def create_users_table(
        users: List[OrganizationUserSummary],
        page: int = 1,
        total_pages: int = 1,
        current_user_id: str = ""
    ) -> List[AnyComponent]:
        """Create organization users table."""
        role_badges = {
            UserRole.ADMIN: {"text": "Admin", "class": "bg-red-100 text-red-800"},
            UserRole.USER: {"text": "User", "class": "bg-blue-100 text-blue-800"},
            UserRole.VIEWER: {"text": "Viewer", "class": "bg-gray-100 text-gray-800"}
        }
        
        table_data = []
        for user in users:
            is_current_user = str(user.id) == current_user_id
            role_info = role_badges.get(user.role, {"text": "Unknown", "class": "bg-gray-100 text-gray-800"})
            
            table_data.append({
                "Email": user.email + (" (You)" if is_current_user else ""),
                "Name": f"{user.first_name} {user.last_name}",
                "Role": Badge(role_info["text"], class_name=role_info["class"]),
                "Status": Badge("Active" if user.is_active else "Inactive",
                             class_name="bg-green-100 text-green-800" if user.is_active else "bg-red-100 text-red-800"),
                "Last Login": user.last_login_at.strftime("%Y-%m-%d %H:%M") if user.last_login_at else "Never",
                "Created": user.created_at.strftime("%Y-%m-%d") if user.created_at else "N/A",
                "Actions": Div(
                    class_name="flex space-x-2",
                    components=[
                        Button(
                            "Edit",
                            on_click=GoToEvent(url=f"/users/{user.id}/edit"),
                            class_name="btn-xs btn-primary",
                            disabled=is_current_user
                        ),
                        Button(
                            "Delete" if user.is_active else "Activate",
                            on_click=GoToEvent(url=f"/users/{user.id}/toggle"),
                            class_name="btn-xs btn-outline",
                            disabled=is_current_user
                        )
                    ]
                )
            })
        
        components = [
            Div(
                class_name="flex justify-between items-center mb-6",
                components=[
                    Heading("Organization Users", level=1),
                    Button(
                        "Add User",
                        on_click=GoToEvent(url="/users/create"),
                        class_name="btn-primary"
                    )
                ]
            ),
            
            Card(
                components=[
                    Table(
                        data=table_data,
                        columns=["Email", "Name", "Role", "Status", "Last Login", "Created", "Actions"]
                    )
                ]
            )
        ]
        
        if total_pages > 1:
            components.append(TenantComponents._create_pagination(page, total_pages, "/users"))
        
        return components
    
    @staticmethod
    def create_data_generation_form() -> List[AnyComponent]:
        """Create data generation form."""
        return [
            Heading("Generate Synthetic Data", level=1, class_name="mb-6"),
            
            Card(
                class_name="max-w-2xl",
                components=[
                    Heading("Dataset Configuration", level=2, class_name="mb-6"),
                    Form(
                        form_fields=[
                            Input(
                                name="dataset_name",
                                title="Dataset Name",
                                required=True,
                                placeholder="Enter dataset name"
                            ),
                            Input(
                                name="table_name",
                                title="Table Name",
                                required=True,
                                placeholder="Enter table name"
                            ),
                            Input(
                                name="num_rows",
                                title="Number of Rows",
                                input_type="number",
                                required=True,
                                placeholder="1000"
                            ),
                            Select(
                                name="output_format",
                                title="Output Format",
                                options=[
                                    {"label": "CSV", "value": "csv"},
                                    {"label": "JSON", "value": "json"},
                                    {"label": "Parquet", "value": "parquet"},
                                    {"label": "Excel", "value": "xlsx"}
                                ],
                                initial="csv"
                            ),
                            Textarea(
                                name="data_schema",
                                title="Data Schema (JSON)",
                                required=True,
                                placeholder='{"columns": [{"name": "id", "type": "integer"}, {"name": "name", "type": "string"}]}',
                                rows=10
                            ),
                            Checkbox(
                                name="include_metadata",
                                title="Include generation metadata",
                                initial=True
                            )
                        ],
                        submit_url="/api/data-generation/generate",
                        method="POST",
                        submit_trigger=PageEvent(name="generate-data"),
                        loading=True
                    )
                ]
            ),
            
            # Schema templates section
            Card(
                class_name="mt-8",
                components=[
                    Heading("Schema Templates", level=3, class_name="mb-4"),
                    Paragraph("Use predefined schemas to get started quickly:", class_name="text-gray-600 mb-4"),
                    Grid(
                        columns=3,
                        gap=4,
                        components=[
                            Button(
                                "👤 Customer Data",
                                on_click=PageEvent(name="load-template", data={"template": "customers"}),
                                class_name="btn-outline justify-start"
                            ),
                            Button(
                                "🛒 Sales Data",
                                on_click=PageEvent(name="load-template", data={"template": "sales"}),
                                class_name="btn-outline justify-start"
                            ),
                            Button(
                                "📦 Product Data",
                                on_click=PageEvent(name="load-template", data={"template": "products"}),
                                class_name="btn-outline justify-start"
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def create_generation_jobs_table(
        jobs: List[DataGenerationJob],
        page: int = 1,
        total_pages: int = 1
    ) -> List[AnyComponent]:
        """Create data generation jobs table."""
        status_badges = {
            DataGenerationStatus.PENDING: {"text": "Pending", "class": "bg-yellow-100 text-yellow-800"},
            DataGenerationStatus.RUNNING: {"text": "Running", "class": "bg-blue-100 text-blue-800"},
            DataGenerationStatus.COMPLETED: {"text": "Completed", "class": "bg-green-100 text-green-800"},
            DataGenerationStatus.FAILED: {"text": "Failed", "class": "bg-red-100 text-red-800"},
            DataGenerationStatus.CANCELLED: {"text": "Cancelled", "class": "bg-gray-100 text-gray-800"}
        }
        
        table_data = []
        for job in jobs:
            status_info = status_badges.get(job.status, {"text": "Unknown", "class": "bg-gray-100 text-gray-800"})
            
            # Progress indicator
            progress_component = Progress(value=job.progress_percent, class_name="w-20") if job.status == DataGenerationStatus.RUNNING else None
            
            table_data.append({
                "Dataset": job.dataset_name,
                "Table": job.table_name,
                "Rows": f"{job.num_rows:,}",
                "Status": Badge(status_info["text"], class_name=status_info["class"]),
                "Progress": progress_component or Paragraph(f"{job.progress_percent:.0f}%"),
                "Created": job.created_at.strftime("%Y-%m-%d %H:%M") if job.created_at else "N/A",
                "Duration": f"{job.generation_time_seconds:.1f}s" if job.generation_time_seconds else "N/A",
                "Quality": f"{job.quality_score:.2f}" if job.quality_score else "N/A",
                "Actions": Div(
                    class_name="flex space-x-2",
                    components=[
                        Button(
                            "View",
                            on_click=GoToEvent(url=f"/data-generation/jobs/{job.id}"),
                            class_name="btn-xs btn-outline"
                        ),
                        Button(
                            "Download",
                            on_click=GoToEvent(url=f"/data-generation/jobs/{job.id}/download"),
                            class_name="btn-xs btn-primary",
                            disabled=job.status != DataGenerationStatus.COMPLETED
                        )
                    ]
                )
            })
        
        components = [
            Div(
                class_name="flex justify-between items-center mb-6",
                components=[
                    Heading("Generation History", level=1),
                    Button(
                        "Generate New Data",
                        on_click=GoToEvent(url="/data-generation"),
                        class_name="btn-primary"
                    )
                ]
            ),
            
            Card(
                components=[
                    Table(
                        data=table_data,
                        columns=["Dataset", "Table", "Rows", "Status", "Progress", "Created", "Duration", "Quality", "Actions"]
                    )
                ]
            )
        ]
        
        if total_pages > 1:
            components.append(TenantComponents._create_pagination(page, total_pages, "/data-generation/history"))
        
        return components
    
    @staticmethod
    def create_quality_metrics_panel(metrics: QualityMetrics) -> List[AnyComponent]:
        """Create data quality metrics panel."""
        return [
            Heading("Data Quality Metrics", level=1, class_name="mb-6"),
            
            # Overall score
            Card(
                class_name="mb-6",
                components=[
                    Div(
                        class_name="text-center py-8",
                        components=[
                            Heading("Overall Quality Score", level=2, class_name="mb-4"),
                            Paragraph(
                                f"{metrics.overall_score:.1%}",
                                class_name="text-6xl font-bold text-blue-600"
                            ),
                            Progress(value=metrics.overall_score * 100, class_name="mt-4 max-w-md mx-auto")
                        ]
                    )
                ]
            ),
            
            # Detailed metrics
            Grid(
                columns=2,
                gap=6,
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Completeness", level=3, class_name="mb-2"),
                            Progress(value=metrics.completeness * 100, class_name="mb-2"),
                            Paragraph(f"{metrics.completeness:.1%}", class_name="text-2xl font-bold text-gray-900")
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Validity", level=3, class_name="mb-2"),
                            Progress(value=metrics.validity * 100, class_name="mb-2"),
                            Paragraph(f"{metrics.validity:.1%}", class_name="text-2xl font-bold text-gray-900")
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Consistency", level=3, class_name="mb-2"),
                            Progress(value=metrics.consistency * 100, class_name="mb-2"),
                            Paragraph(f"{metrics.consistency:.1%}", class_name="text-2xl font-bold text-gray-900")
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Uniqueness", level=3, class_name="mb-2"),
                            Progress(value=metrics.uniqueness * 100, class_name="mb-2"),
                            Paragraph(f"{metrics.uniqueness:.1%}", class_name="text-2xl font-bold text-gray-900")
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def create_generation_progress(progress: GenerationProgress) -> AnyComponent:
        """Create real-time generation progress component."""
        status_colors = {
            DataGenerationStatus.PENDING: "text-yellow-600",
            DataGenerationStatus.RUNNING: "text-blue-600",
            DataGenerationStatus.COMPLETED: "text-green-600",
            DataGenerationStatus.FAILED: "text-red-600",
            DataGenerationStatus.CANCELLED: "text-gray-600"
        }
        
        return Card(
            class_name="p-6",
            components=[
                Div(
                    class_name="flex items-center justify-between mb-4",
                    components=[
                        Heading("Generation Progress", level=3),
                        Paragraph(
                            progress.status.value.title(),
                            class_name=f"font-medium {status_colors.get(progress.status, 'text-gray-600')}"
                        )
                    ]
                ),
                Progress(value=progress.progress_percent, class_name="mb-4"),
                Div(
                    class_name="flex justify-between text-sm text-gray-600 mb-2",
                    components=[
                        Paragraph(f"Step: {progress.current_step}"),
                        Paragraph(f"{progress.progress_percent:.1f}%")
                    ]
                ),
                Div(
                    class_name="flex justify-between text-sm text-gray-600",
                    components=[
                        Paragraph(f"Rows: {progress.rows_completed:,} / {progress.rows_total:,}"),
                        Paragraph(
                            f"ETA: {progress.estimated_completion.strftime('%H:%M:%S')}" 
                            if progress.estimated_completion else "Calculating..."
                        )
                    ]
                ),
                
                # Error message if failed
                Div(
                    class_name="mt-4 p-3 bg-red-50 border border-red-200 rounded-md" if progress.error_message else "hidden",
                    components=[
                        Paragraph(progress.error_message or "", class_name="text-red-800 text-sm")
                    ]
                ) if progress.error_message else Div()
            ]
        )
    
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