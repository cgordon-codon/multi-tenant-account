"""
FastUI application configuration and settings.

This module contains all configuration settings for the FastUI frontend,
including theme settings, feature flags, and integration configurations.
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseSettings, Field
from enum import Enum


class ThemeMode(str, Enum):
    """Available theme modes."""
    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"


class UISettings(BaseSettings):
    """FastUI application settings."""
    
    # Application Info
    app_name: str = Field(default="Multi-Tenant SaaS Platform", description="Application name")
    app_version: str = Field(default="1.0.0", description="Application version")
    app_description: str = Field(
        default="Modern FastUI frontend for multi-tenant SaaS platform with advanced data generation",
        description="Application description"
    )
    
    # Theme and UI
    default_theme: ThemeMode = Field(default=ThemeMode.AUTO, description="Default theme mode")
    primary_color: str = Field(default="#3B82F6", description="Primary brand color")
    secondary_color: str = Field(default="#64748B", description="Secondary color")
    success_color: str = Field(default="#10B981", description="Success color")
    warning_color: str = Field(default="#F59E0B", description="Warning color")
    error_color: str = Field(default="#EF4444", description="Error color")
    
    # Layout
    sidebar_width: int = Field(default=280, description="Sidebar width in pixels")
    header_height: int = Field(default=64, description="Header height in pixels")
    mobile_breakpoint: int = Field(default=768, description="Mobile breakpoint in pixels")
    
    # Features
    enable_real_time_updates: bool = Field(default=True, description="Enable WebSocket real-time updates")
    enable_dark_mode: bool = Field(default=True, description="Enable dark mode toggle")
    enable_notifications: bool = Field(default=True, description="Enable in-app notifications")
    enable_data_export: bool = Field(default=True, description="Enable data export features")
    enable_advanced_charts: bool = Field(default=True, description="Enable advanced chart components")
    
    # Data Generation UI
    max_generation_size: int = Field(default=100000, description="Maximum rows for data generation")
    default_generation_size: int = Field(default=1000, description="Default rows for data generation")
    progress_update_interval: int = Field(default=1000, description="Progress update interval in ms")
    
    # Pagination
    default_page_size: int = Field(default=20, description="Default page size for lists")
    max_page_size: int = Field(default=100, description="Maximum page size for lists")
    
    # Authentication UI
    login_session_timeout: int = Field(default=28800, description="Login session timeout in seconds (8 hours)")
    remember_me_duration: int = Field(default=604800, description="Remember me duration in seconds (7 days)")
    
    # API Integration
    api_base_url: str = Field(default="", description="Base URL for API calls (empty for same-origin)")
    websocket_url: str = Field(default="", description="WebSocket URL (empty for same-origin)")
    request_timeout: int = Field(default=30, description="Request timeout in seconds")
    
    # Admin Portal
    admin_items_per_page: int = Field(default=25, description="Items per page in admin views")
    admin_enable_bulk_actions: bool = Field(default=True, description="Enable bulk actions in admin")
    admin_enable_export: bool = Field(default=True, description="Enable data export in admin")
    
    # Security
    enable_csrf_protection: bool = Field(default=True, description="Enable CSRF protection")
    secure_cookies: bool = Field(default=True, description="Use secure cookies in production")
    
    # Performance
    enable_component_lazy_loading: bool = Field(default=True, description="Enable lazy loading for components")
    enable_route_prefetching: bool = Field(default=True, description="Enable route prefetching")
    debounce_search_ms: int = Field(default=300, description="Search input debounce in milliseconds")
    
    # Logging and Analytics
    enable_frontend_logging: bool = Field(default=True, description="Enable frontend error logging")
    log_level: str = Field(default="INFO", description="Frontend log level")
    
    class Config:
        env_prefix = "FASTUI_"
        case_sensitive = False


# Theme configuration
THEME_CONFIG = {
    "light": {
        "background": "#FFFFFF",
        "surface": "#F8FAFC",
        "border": "#E2E8F0",
        "text": {
            "primary": "#1E293B",
            "secondary": "#64748B",
            "muted": "#94A3B8"
        }
    },
    "dark": {
        "background": "#0F172A",
        "surface": "#1E293B",
        "border": "#334155",
        "text": {
            "primary": "#F1F5F9",
            "secondary": "#CBD5E1",
            "muted": "#64748B"
        }
    }
}

# Component size variants
SIZE_VARIANTS = {
    "xs": {"padding": "0.25rem 0.5rem", "font_size": "0.75rem"},
    "sm": {"padding": "0.375rem 0.75rem", "font_size": "0.875rem"},
    "md": {"padding": "0.5rem 1rem", "font_size": "1rem"},
    "lg": {"padding": "0.75rem 1.5rem", "font_size": "1.125rem"},
    "xl": {"padding": "1rem 2rem", "font_size": "1.25rem"}
}

# Animation configurations
ANIMATION_CONFIG = {
    "duration": {
        "fast": "150ms",
        "normal": "300ms",
        "slow": "500ms"
    },
    "easing": {
        "ease_in": "cubic-bezier(0.4, 0, 1, 1)",
        "ease_out": "cubic-bezier(0, 0, 0.2, 1)",
        "ease_in_out": "cubic-bezier(0.4, 0, 0.2, 1)"
    }
}

# Chart color palettes
CHART_COLORS = {
    "primary": ["#3B82F6", "#8B5CF6", "#06B6D4", "#10B981", "#F59E0B", "#EF4444"],
    "pastel": ["#93C5FD", "#C4B5FD", "#67E8F9", "#6EE7B7", "#FDE047", "#FCA5A5"],
    "gradient": ["#4F46E5", "#7C3AED", "#DB2777", "#DC2626", "#EA580C", "#D97706"]
}

# Navigation menu configurations
ADMIN_NAVIGATION = [
    {
        "label": "Dashboard",
        "path": "/admin",
        "icon": "dashboard",
        "children": []
    },
    {
        "label": "Organizations",
        "path": "/admin/organizations",
        "icon": "business",
        "children": [
            {"label": "All Organizations", "path": "/admin/organizations"},
            {"label": "Create Organization", "path": "/admin/organizations/create"}
        ]
    },
    {
        "label": "Users",
        "path": "/admin/users",
        "icon": "people",
        "children": [
            {"label": "Admin Users", "path": "/admin/users/admins"},
            {"label": "Organization Users", "path": "/admin/users/org-users"}
        ]
    },
    {
        "label": "System",
        "path": "/admin/system",
        "icon": "settings",
        "children": [
            {"label": "Health Monitor", "path": "/admin/system/health"},
            {"label": "Security", "path": "/admin/system/security"},
            {"label": "RLS Status", "path": "/admin/system/rls"}
        ]
    }
]

TENANT_NAVIGATION = [
    {
        "label": "Dashboard",
        "path": "/dashboard",
        "icon": "dashboard",
        "children": []
    },
    {
        "label": "Data Generation",
        "path": "/data-generation",
        "icon": "auto_awesome",
        "children": [
            {"label": "Generate Data", "path": "/data-generation/create"},
            {"label": "View History", "path": "/data-generation/history"},
            {"label": "Quality Reports", "path": "/data-generation/quality"}
        ]
    },
    {
        "label": "Users",
        "path": "/users",
        "icon": "group",
        "children": [
            {"label": "All Users", "path": "/users"},
            {"label": "Add User", "path": "/users/create"}
        ]
    },
    {
        "label": "Settings",
        "path": "/settings",
        "icon": "settings",
        "children": [
            {"label": "Profile", "path": "/settings/profile"},
            {"label": "API Keys", "path": "/settings/api-keys"},
            {"label": "Preferences", "path": "/settings/preferences"}
        ]
    }
]

# Default settings instance
ui_settings = UISettings()


def get_theme_config(theme: str = "light") -> Dict[str, Any]:
    """Get theme configuration."""
    return THEME_CONFIG.get(theme, THEME_CONFIG["light"])


def get_navigation_menu(portal_type: str) -> List[Dict[str, Any]]:
    """Get navigation menu for portal type."""
    if portal_type == "admin":
        return ADMIN_NAVIGATION
    elif portal_type == "tenant":
        return TENANT_NAVIGATION
    else:
        return []