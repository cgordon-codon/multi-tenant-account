"""
Main FastUI application entry point.

This module creates the FastUI application and sets up all routes,
middleware, and integrations with the existing FastAPI backend.
"""

from fastapi import FastAPI, Request, Response, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastui import FastUI, AnyComponent, prebuilt_html
from fastui.components import (
    Page, Heading, Paragraph, Link, Button, Div,
    Modal, Toast, Table, Form, Input, Select,
    Navbar, Sidebar, Footer, Card, Grid
)
from fastui.events import GoToEvent, BackEvent, PageEvent
from typing import List, Optional, Dict, Any, Union
import logging
from uuid import UUID
from datetime import datetime

# Import existing backend dependencies
from ..core import get_db, settings
from ..auth import get_current_admin_user, get_authenticated_organization
from ..models import Organization, User, AdminUser
from ..schemas import OrgOut, UserOut, AdminUserOut

# Import FastUI modules
from .config import ui_settings, get_navigation_menu, get_theme_config
from .auth import UIAuthManager, get_current_ui_user, auth_router
from .security import UISecurityMiddleware, validate_csrf_token
from .admin import admin_router
from .tenant import tenant_router
from .data_generation import data_gen_router, websocket_router
from .shared import SharedComponents

logger = logging.getLogger(__name__)

# Create FastUI application
app = FastAPI(
    title=ui_settings.app_name,
    description=ui_settings.app_description,
    version=ui_settings.app_version,
    docs_url=None,  # Disable docs for UI app
    redoc_url=None
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure based on your needs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add UI security middleware
app.add_middleware(UISecurityMiddleware)

# Initialize auth manager
auth_manager = UIAuthManager()

# Include routers
app.include_router(auth_router, prefix="")
app.include_router(admin_router, prefix="")  
app.include_router(tenant_router, prefix="")
app.include_router(data_gen_router, prefix="")
app.include_router(websocket_router, prefix="")


@app.get("/api/", response_model=FastUI, response_model_exclude_none=True)
async def homepage() -> List[AnyComponent]:
    """Homepage with login/dashboard redirect."""
    return [
        Page(
            components=[
                Div(
                    components=[
                        Card(
                            class_name="max-w-md mx-auto mt-8",
                            components=[
                                Heading("Welcome to Multi-Tenant SaaS Platform", level=1),
                                Paragraph("Modern data generation and management platform."),
                                Div(
                                    class_name="flex gap-4 mt-6",
                                    components=[
                                        Button(
                                            "Admin Portal",
                                            on_click=GoToEvent(url="/admin/login"),
                                            class_name="btn-primary"
                                        ),
                                        Button(
                                            "Tenant Portal", 
                                            on_click=GoToEvent(url="/login"),
                                            class_name="btn-secondary"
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


@app.get("/api/login", response_model=FastUI, response_model_exclude_none=True)
async def login_page(request: Request) -> List[AnyComponent]:
    """Tenant login page."""
    return [
        Page(
            components=[
                Div(
                    class_name="min-h-screen flex items-center justify-center bg-gray-50",
                    components=[
                        Card(
                            class_name="max-w-md w-full",
                            components=[
                                Heading("Sign In", level=2, class_name="text-center mb-6"),
                                Form(
                                    form_fields=[
                                        Input(
                                            name="email",
                                            title="Email",
                                            input_type="email",
                                            required=True,
                                            placeholder="Enter your email"
                                        ),
                                        Input(
                                            name="password",
                                            title="Password",
                                            input_type="password",
                                            required=True,
                                            placeholder="Enter your password"
                                        ),
                                        Input(
                                            name="organization_key",
                                            title="Organization Key",
                                            required=True,
                                            placeholder="Enter organization key"
                                        )
                                    ],
                                    submit_url="/api/auth/login",
                                    method="POST",
                                    submit_trigger=PageEvent(name="submit-login"),
                                    loading=True
                                ),
                                Div(
                                    class_name="mt-4 text-center",
                                    components=[
                                        Link(
                                            components=[Paragraph("Need an account? Contact your administrator")],
                                            on_click=GoToEvent(url="#"),
                                            class_name="text-blue-600 hover:text-blue-800"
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


@app.get("/api/admin/login", response_model=FastUI, response_model_exclude_none=True)
async def admin_login_page() -> List[AnyComponent]:
    """Admin login page."""
    return [
        Page(
            components=[
                Div(
                    class_name="min-h-screen flex items-center justify-center bg-gray-50",
                    components=[
                        Card(
                            class_name="max-w-md w-full",
                            components=[
                                Heading("Admin Sign In", level=2, class_name="text-center mb-6"),
                                Form(
                                    form_fields=[
                                        Input(
                                            name="username",
                                            title="Username",
                                            required=True,
                                            placeholder="Enter admin username"
                                        ),
                                        Input(
                                            name="password",
                                            title="Password",
                                            input_type="password",
                                            required=True,
                                            placeholder="Enter admin password"
                                        )
                                    ],
                                    submit_url="/api/auth/admin/login",
                                    method="POST",
                                    submit_trigger=PageEvent(name="submit-admin-login"),
                                    loading=True
                                )
                            ]
                        )
                    ]
                )
            ]
        )
    ]


@app.get("/api/dashboard", response_model=FastUI, response_model_exclude_none=True)
async def tenant_dashboard(
    current_user: dict = Depends(get_current_ui_user)
) -> List[AnyComponent]:
    """Tenant dashboard."""
    return [
        Page(
            components=[
                Navbar(
                    title=ui_settings.app_name,
                    start_links=[
                        Link(
                            components=[Paragraph("Dashboard")],
                            on_click=GoToEvent(url="/dashboard")
                        )
                    ],
                    end_links=[
                        Link(
                            components=[Paragraph(f"Welcome, {current_user.get('email', 'User')}")],
                            on_click=GoToEvent(url="/settings/profile")
                        ),
                        Link(
                            components=[Paragraph("Logout")],
                            on_click=GoToEvent(url="/api/auth/logout")
                        )
                    ]
                ),
                Div(
                    class_name="container mx-auto px-4 py-8",
                    components=[
                        Grid(
                            columns=3,
                            gap=6,
                            components=[
                                Card(
                                    components=[
                                        Heading("Quick Actions", level=3),
                                        Div(
                                            class_name="space-y-2 mt-4",
                                            components=[
                                                Button(
                                                    "Generate Data",
                                                    on_click=GoToEvent(url="/data-generation/create"),
                                                    class_name="w-full btn-primary"
                                                ),
                                                Button(
                                                    "View Users",
                                                    on_click=GoToEvent(url="/users"),
                                                    class_name="w-full btn-secondary"
                                                ),
                                                Button(
                                                    "Settings",
                                                    on_click=GoToEvent(url="/settings"),
                                                    class_name="w-full btn-outline"
                                                )
                                            ]
                                        )
                                    ]
                                ),
                                Card(
                                    components=[
                                        Heading("Recent Activity", level=3),
                                        Paragraph("No recent activity to display.", class_name="text-gray-500 mt-4")
                                    ]
                                ),
                                Card(
                                    components=[
                                        Heading("Statistics", level=3),
                                        Div(
                                            class_name="mt-4 space-y-2",
                                            components=[
                                                Paragraph("Total Users: 0"),
                                                Paragraph("Data Generated: 0 rows"),
                                                Paragraph("API Calls: 0")
                                            ]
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


@app.get("/api/admin", response_model=FastUI, response_model_exclude_none=True)
async def admin_dashboard(
    current_admin: AdminUser = Depends(get_current_admin_user)
) -> List[AnyComponent]:
    """Admin dashboard."""
    return [
        Page(
            components=[
                Navbar(
                    title=f"{ui_settings.app_name} - Admin",
                    start_links=[
                        Link(
                            components=[Paragraph("Admin Dashboard")],
                            on_click=GoToEvent(url="/admin")
                        )
                    ],
                    end_links=[
                        Link(
                            components=[Paragraph(f"Admin: {current_admin.username}")],
                            on_click=GoToEvent(url="/admin/profile")
                        ),
                        Link(
                            components=[Paragraph("Logout")],
                            on_click=GoToEvent(url="/api/auth/admin/logout")
                        )
                    ]
                ),
                Div(
                    class_name="container mx-auto px-4 py-8",
                    components=[
                        Heading("System Overview", level=1, class_name="mb-8"),
                        Grid(
                            columns=4,
                            gap=6,
                            components=[
                                Card(
                                    components=[
                                        Heading("Organizations", level=3),
                                        Paragraph("0", class_name="text-3xl font-bold text-blue-600 mt-2"),
                                        Button(
                                            "Manage",
                                            on_click=GoToEvent(url="/admin/organizations"),
                                            class_name="mt-4 btn-primary btn-sm"
                                        )
                                    ]
                                ),
                                Card(
                                    components=[
                                        Heading("Total Users", level=3),
                                        Paragraph("0", class_name="text-3xl font-bold text-green-600 mt-2"),
                                        Button(
                                            "View Users",
                                            on_click=GoToEvent(url="/admin/users"),
                                            class_name="mt-4 btn-primary btn-sm"
                                        )
                                    ]
                                ),
                                Card(
                                    components=[
                                        Heading("System Health", level=3),
                                        Paragraph("Healthy", class_name="text-3xl font-bold text-green-600 mt-2"),
                                        Button(
                                            "Details",
                                            on_click=GoToEvent(url="/admin/system/health"),
                                            class_name="mt-4 btn-primary btn-sm"
                                        )
                                    ]
                                ),
                                Card(
                                    components=[
                                        Heading("Security", level=3),
                                        Paragraph("Active", class_name="text-3xl font-bold text-blue-600 mt-2"),
                                        Button(
                                            "Monitor",
                                            on_click=GoToEvent(url="/admin/system/security"),
                                            class_name="mt-4 btn-primary btn-sm"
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


# Serve the FastUI React app
@app.get("/{path:path}")
async def html_landing() -> HTMLResponse:
    """Serve the FastUI React app."""
    return HTMLResponse(prebuilt_html(title=ui_settings.app_name))


# Root redirect to UI
@app.get("/")
async def root_redirect():
    """Redirect root to UI homepage."""
    return RedirectResponse(url="/api/")


# Health check for UI
@app.get("/api/health")
async def ui_health_check():
    """UI health check endpoint."""
    return {
        "status": "healthy",
        "service": "fastui-frontend",
        "version": ui_settings.app_version,
        "timestamp": datetime.utcnow().isoformat()
    }