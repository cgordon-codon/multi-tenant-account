"""
Admin portal module for FastUI application.

This module provides comprehensive admin functionality including:
- System dashboard and overview
- Organization management
- User administration
- System monitoring and health checks
- Security management
"""

from .routes import admin_router
from .components import AdminComponents
from .models import *

__all__ = ["admin_router", "AdminComponents"]