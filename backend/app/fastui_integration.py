"""
FastUI Integration module for the main FastAPI application.

This module provides integration between the existing FastAPI backend
and the new FastUI frontend application.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import logging

from .fastui.main import app as fastui_app
from .fastui.data_generation.websockets import start_cleanup_task

logger = logging.getLogger(__name__)


def integrate_fastui_with_main_app(main_app: FastAPI) -> None:
    """
    Integrate FastUI application with the main FastAPI application.
    
    This function mounts the FastUI app and sets up necessary configurations.
    """
    try:
        # Mount the FastUI application
        main_app.mount("/ui", fastui_app, name="fastui")
        
        # Add CORS middleware for UI if not already present
        # (This should be coordinated with existing CORS settings)
        
        # Start background tasks
        import asyncio
        asyncio.create_task(start_cleanup_task())
        
        logger.info("FastUI application integrated successfully")
        
    except Exception as e:
        logger.error(f"Failed to integrate FastUI application: {e}")
        raise


def setup_ui_routes_in_main_app(main_app: FastAPI) -> None:
    """
    Add UI-specific routes to the main application.
    
    This provides direct access to UI endpoints from the main app.
    """
    
    @main_app.get("/")
    async def ui_redirect():
        """Redirect root to UI."""
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/ui/")
    
    @main_app.get("/dashboard")
    async def dashboard_redirect():
        """Redirect dashboard to UI dashboard."""
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/ui/api/dashboard")
    
    @main_app.get("/admin")
    async def admin_redirect():
        """Redirect admin to UI admin."""
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/ui/api/admin")


def get_ui_health_status() -> dict:
    """Get FastUI application health status."""
    try:
        from .fastui.data_generation.websockets import get_websocket_stats
        
        return {
            "status": "healthy",
            "ui_app": "running",
            "websockets": get_websocket_stats(),
            "features": {
                "admin_portal": True,
                "tenant_portal": True,
                "data_generation": True,
                "real_time_updates": True,
                "authentication": True,
                "security": True
            }
        }
    except Exception as e:
        logger.error(f"UI health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }


# Example usage in main.py:
"""
from app.fastui_integration import integrate_fastui_with_main_app, setup_ui_routes_in_main_app

# After creating your main FastAPI app:
app = FastAPI(...)

# Add your existing middleware and routes...

# Integrate FastUI
integrate_fastui_with_main_app(app)
setup_ui_routes_in_main_app(app)

# Add UI health check to existing health endpoint
@app.get("/health/ui")
async def ui_health():
    from app.fastui_integration import get_ui_health_status
    return get_ui_health_status()
"""