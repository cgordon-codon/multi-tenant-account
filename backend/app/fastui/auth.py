"""
Authentication bridge and session management for FastUI.

This module provides authentication integration between FastUI frontend
and the existing FastAPI backend authentication system.
"""

import jwt
import secrets
from typing import Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from uuid import UUID
from fastapi import Request, Response, HTTPException, Depends, Cookie, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session
import logging

from ..core import get_db, settings
from ..auth import (
    get_current_admin_user as backend_get_current_admin_user,
    authenticate_admin_user,
    create_admin_token,
    authenticate_user_with_lockout,
    create_user_token,
    get_authenticated_organization as backend_get_authenticated_organization
)
from ..models import AdminUser, User, Organization
from ..crud import authenticate_organization
from .config import ui_settings

logger = logging.getLogger(__name__)

# Security bearer for token authentication
security = HTTPBearer(auto_error=False)


class UIAuthManager:
    """Manages UI authentication and session state."""
    
    def __init__(self):
        self.session_store: Dict[str, Dict[str, Any]] = {}
        self.csrf_tokens: Dict[str, str] = {}
    
    def create_session(self, user_data: Dict[str, Any], session_type: str = "user") -> str:
        """Create a new UI session."""
        session_id = secrets.token_urlsafe(32)
        self.session_store[session_id] = {
            "user_data": user_data,
            "session_type": session_type,
            "created_at": datetime.utcnow(),
            "last_accessed": datetime.utcnow(),
            "csrf_token": secrets.token_urlsafe(32)
        }
        return session_id
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session data by session ID."""
        if session_id not in self.session_store:
            return None
        
        session = self.session_store[session_id]
        # Check session timeout (8 hours for admin, 24 hours for users)
        timeout_hours = 8 if session["session_type"] == "admin" else 24
        timeout_delta = timedelta(hours=timeout_hours)
        
        if datetime.utcnow() - session["last_accessed"] > timeout_delta:
            self.destroy_session(session_id)
            return None
        
        # Update last accessed time
        session["last_accessed"] = datetime.utcnow()
        return session
    
    def destroy_session(self, session_id: str) -> None:
        """Destroy a session."""
        if session_id in self.session_store:
            del self.session_store[session_id]
        if session_id in self.csrf_tokens:
            del self.csrf_tokens[session_id]
    
    def validate_csrf_token(self, session_id: str, token: str) -> bool:
        """Validate CSRF token for session."""
        session = self.session_store.get(session_id)
        if not session:
            return False
        return session.get("csrf_token") == token


# Global auth manager instance
auth_manager = UIAuthManager()


async def get_current_ui_user(
    request: Request,
    session_id: Optional[str] = Cookie(None, alias="fastui_session"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get current UI user from session."""
    if not session_id:
        raise HTTPException(status_code=401, detail="No session found")
    
    session = auth_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    if session["session_type"] != "user":
        raise HTTPException(status_code=403, detail="User session required")
    
    return session["user_data"]


async def get_current_ui_admin(
    request: Request,
    session_id: Optional[str] = Cookie(None, alias="fastui_session"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get current UI admin from session."""
    if not session_id:
        raise HTTPException(status_code=401, detail="No admin session found")
    
    session = auth_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired admin session")
    
    if session["session_type"] != "admin":
        raise HTTPException(status_code=403, detail="Admin session required")
    
    return session["user_data"]


async def get_current_ui_user_optional(
    request: Request,
    session_id: Optional[str] = Cookie(None, alias="fastui_session")
) -> Optional[Dict[str, Any]]:
    """Get current UI user from session (optional, returns None if not authenticated)."""
    if not session_id:
        return None
    
    session = auth_manager.get_session(session_id)
    if not session or session["session_type"] != "user":
        return None
    
    return session["user_data"]


# Authentication route handlers for FastUI

from fastapi import APIRouter
from pydantic import BaseModel
from fastui import FastUI, AnyComponent
from fastui.components import Page, Heading, Paragraph, Toast
from fastui.events import GoToEvent

auth_router = APIRouter(prefix="/api/auth")


class TenantLoginRequest(BaseModel):
    email: str
    password: str
    organization_key: str


class AdminLoginRequest(BaseModel):
    username: str
    password: str


@auth_router.post("/login")
async def ui_tenant_login(
    request: Request,
    response: Response,
    login_data: TenantLoginRequest,
    db: Session = Depends(get_db)
):
    """Handle tenant login for UI."""
    try:
        # First authenticate the organization using the organization key as API key
        # This assumes organization_key is the API key for simplicity
        # In a real implementation, you'd have a mapping or different approach
        org = authenticate_organization(
            db=db,
            api_key=login_data.organization_key,
            api_secret=""  # For login, we just need to find the org
        )
        
        if not org:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid organization key"}
            )
        
        # Authenticate user with lockout protection
        user, error_message = authenticate_user_with_lockout(
            db=db,
            organization=org,
            email=login_data.email,
            password=login_data.password
        )
        
        if not user:
            return JSONResponse(
                status_code=401,
                content={"detail": error_message or "Invalid credentials"}
            )
        
        # Create UI session
        user_data = {
            "id": str(user.id),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "organization_id": str(user.organization_id),
            "organization_name": org.name,
            "is_admin": user.is_admin
        }
        
        session_id = auth_manager.create_session(user_data, "user")
        
        # Set secure session cookie
        response.set_cookie(
            key="fastui_session",
            value=session_id,
            max_age=ui_settings.login_session_timeout,
            httponly=True,
            secure=ui_settings.secure_cookies,
            samesite="lax"
        )
        
        logger.info(f"UI user login successful: {user.email} (org: {org.name})")
        
        return {"redirect_url": "/dashboard", "success": True}
        
    except Exception as e:
        logger.error(f"UI tenant login error: {e}")
        return JSONResponse(
            status_code=500,
            content={"detail": "Login failed. Please try again."}
        )


@auth_router.post("/admin/login")
async def ui_admin_login(
    request: Request,
    response: Response,
    login_data: AdminLoginRequest,
    db: Session = Depends(get_db)
):
    """Handle admin login for UI."""
    try:
        # Authenticate admin user
        admin_user, error_message = authenticate_admin_user(
            db=db,
            username=login_data.username,
            password=login_data.password
        )
        
        if not admin_user:
            return JSONResponse(
                status_code=401,
                content={"detail": error_message or "Invalid credentials"}
            )
        
        # Create UI session
        admin_data = {
            "id": str(admin_user.id),
            "username": admin_user.username,
            "email": admin_user.email,
            "first_name": admin_user.first_name,
            "last_name": admin_user.last_name,
            "is_super_admin": admin_user.is_super_admin
        }
        
        session_id = auth_manager.create_session(admin_data, "admin")
        
        # Set secure session cookie
        response.set_cookie(
            key="fastui_session",
            value=session_id,
            max_age=ui_settings.login_session_timeout,
            httponly=True,
            secure=ui_settings.secure_cookies,
            samesite="lax"
        )
        
        logger.info(f"UI admin login successful: {admin_user.username}")
        
        return {"redirect_url": "/admin", "success": True}
        
    except Exception as e:
        logger.error(f"UI admin login error: {e}")
        return JSONResponse(
            status_code=500,
            content={"detail": "Login failed. Please try again."}
        )


@auth_router.post("/logout")
async def ui_logout(
    request: Request,
    response: Response,
    session_id: Optional[str] = Cookie(None, alias="fastui_session")
):
    """Handle user logout."""
    if session_id:
        auth_manager.destroy_session(session_id)
    
    response.delete_cookie(key="fastui_session")
    return {"redirect_url": "/", "success": True}


@auth_router.post("/admin/logout")
async def ui_admin_logout(
    request: Request,
    response: Response,
    session_id: Optional[str] = Cookie(None, alias="fastui_session")
):
    """Handle admin logout."""
    if session_id:
        auth_manager.destroy_session(session_id)
    
    response.delete_cookie(key="fastui_session")
    return {"redirect_url": "/", "success": True}


@auth_router.get("/me")
async def get_current_user_info(
    current_user: Dict[str, Any] = Depends(get_current_ui_user)
):
    """Get current user information."""
    return current_user


@auth_router.get("/admin/me")
async def get_current_admin_info(
    current_admin: Dict[str, Any] = Depends(get_current_ui_admin)
):
    """Get current admin information."""
    return current_admin


@auth_router.get("/csrf-token")
async def get_csrf_token(
    session_id: Optional[str] = Cookie(None, alias="fastui_session")
):
    """Get CSRF token for current session."""
    if not session_id:
        raise HTTPException(status_code=401, detail="No session found")
    
    session = auth_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    return {"csrf_token": session.get("csrf_token")}


# Middleware for auth state management
class UIAuthMiddleware:
    """Middleware to handle UI authentication state."""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            request = Request(scope, receive)
            
            # Add auth state to request
            session_id = request.cookies.get("fastui_session")
            if session_id:
                session = auth_manager.get_session(session_id)
                if session:
                    request.state.user_authenticated = True
                    request.state.user_data = session["user_data"]
                    request.state.session_type = session["session_type"]
                else:
                    request.state.user_authenticated = False
            else:
                request.state.user_authenticated = False
        
        await self.app(scope, receive, send)