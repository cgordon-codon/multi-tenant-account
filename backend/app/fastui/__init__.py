"""
FastUI frontend module for multi-tenant SaaS platform.

This module provides a modern, reactive web interface built with FastUI,
featuring:
- Admin portal for system administration
- Tenant portal for organization users
- Real-time data generation interface
- Integrated authentication with existing FastAPI backend
- Modern responsive UI components
"""

__version__ = "1.0.0"
__author__ = "Multi-Tenant SaaS Platform"

from .main import app as fastui_app
from .config import UISettings

__all__ = ["fastui_app", "UISettings"]