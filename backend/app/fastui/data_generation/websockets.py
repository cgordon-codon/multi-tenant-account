"""
WebSocket handlers for real-time data generation progress.

This module provides WebSocket endpoints for real-time communication
during data generation jobs, including progress updates and status changes.
"""

import asyncio
import json
import logging
from typing import Dict, Set, Optional, Any
from datetime import datetime
from uuid import UUID
from fastapi import WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.routing import APIRouter
from sqlalchemy.orm import Session
import jwt

from ...core import get_db, settings
from ...models import User, Organization
from .models import WebSocketMessage, GenerationProgress, GenerationResult

logger = logging.getLogger(__name__)

# WebSocket router
websocket_router = APIRouter()

# Connection manager for WebSocket connections
class ConnectionManager:
    """Manages WebSocket connections for real-time updates."""
    
    def __init__(self):
        # Active connections by session ID
        self.active_connections: Dict[str, WebSocket] = {}
        
        # Job subscriptions: job_id -> set of session_ids
        self.job_subscriptions: Dict[str, Set[str]] = {}
        
        # User sessions: session_id -> user_info
        self.user_sessions: Dict[str, Dict[str, Any]] = {}
        
        # Heartbeat tracking
        self.last_heartbeat: Dict[str, datetime] = {}
    
    async def connect(self, websocket: WebSocket, session_id: str, user_info: Dict[str, Any]):
        """Accept WebSocket connection and register session."""
        await websocket.accept()
        self.active_connections[session_id] = websocket
        self.user_sessions[session_id] = user_info
        self.last_heartbeat[session_id] = datetime.utcnow()
        
        logger.info(f"WebSocket connected: session={session_id}, user={user_info.get('email', 'unknown')}")
        
        # Send welcome message
        await self.send_message(session_id, {
            "type": "connected",
            "data": {"message": "Connected successfully", "session_id": session_id},
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def disconnect(self, session_id: str):
        """Disconnect WebSocket and cleanup."""
        if session_id in self.active_connections:
            del self.active_connections[session_id]
        
        if session_id in self.user_sessions:
            del self.user_sessions[session_id]
        
        if session_id in self.last_heartbeat:
            del self.last_heartbeat[session_id]
        
        # Remove from job subscriptions
        for job_id, subscribers in self.job_subscriptions.items():
            subscribers.discard(session_id)
        
        # Clean up empty job subscriptions
        self.job_subscriptions = {
            job_id: subscribers for job_id, subscribers in self.job_subscriptions.items()
            if subscribers
        }
        
        logger.info(f"WebSocket disconnected: session={session_id}")
    
    async def send_message(self, session_id: str, message: Dict[str, Any]):
        """Send message to specific session."""
        if session_id in self.active_connections:
            try:
                websocket = self.active_connections[session_id]
                await websocket.send_text(json.dumps(message, default=str))
            except Exception as e:
                logger.error(f"Error sending message to {session_id}: {e}")
                self.disconnect(session_id)
    
    async def broadcast_to_job_subscribers(self, job_id: str, message: Dict[str, Any]):
        """Broadcast message to all subscribers of a job."""
        if job_id in self.job_subscriptions:
            subscribers = self.job_subscriptions[job_id].copy()
            for session_id in subscribers:
                await self.send_message(session_id, message)
    
    def subscribe_to_job(self, session_id: str, job_id: str):
        """Subscribe session to job updates."""
        if job_id not in self.job_subscriptions:
            self.job_subscriptions[job_id] = set()
        
        self.job_subscriptions[job_id].add(session_id)
        logger.info(f"Session {session_id} subscribed to job {job_id}")
    
    def unsubscribe_from_job(self, session_id: str, job_id: str):
        """Unsubscribe session from job updates."""
        if job_id in self.job_subscriptions:
            self.job_subscriptions[job_id].discard(session_id)
            
            # Clean up empty subscriptions
            if not self.job_subscriptions[job_id]:
                del self.job_subscriptions[job_id]
        
        logger.info(f"Session {session_id} unsubscribed from job {job_id}")
    
    def get_job_subscriber_count(self, job_id: str) -> int:
        """Get number of subscribers for a job."""
        return len(self.job_subscriptions.get(job_id, set()))
    
    def get_active_session_count(self) -> int:
        """Get total number of active sessions."""
        return len(self.active_connections)
    
    async def cleanup_stale_connections(self):
        """Clean up stale connections (heartbeat-based)."""
        current_time = datetime.utcnow()
        stale_sessions = []
        
        for session_id, last_heartbeat in self.last_heartbeat.items():
            if (current_time - last_heartbeat).total_seconds() > 300:  # 5 minutes
                stale_sessions.append(session_id)
        
        for session_id in stale_sessions:
            logger.info(f"Cleaning up stale WebSocket session: {session_id}")
            self.disconnect(session_id)


# Global connection manager
manager = ConnectionManager()


def authenticate_websocket_token(token: str) -> Optional[Dict[str, Any]]:
    """Authenticate WebSocket connection using JWT token."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        
        # Extract user information from token
        if "user_id" in payload and "organization_id" in payload:
            return {
                "user_id": payload["user_id"],
                "organization_id": payload["organization_id"],
                "email": payload.get("email"),
                "is_admin": payload.get("is_admin", False),
                "token_type": payload.get("token_type", "user")
            }
        elif "admin_user_id" in payload:
            return {
                "admin_user_id": payload["admin_user_id"],
                "username": payload.get("username"),
                "email": payload.get("email"),
                "is_super_admin": payload.get("is_super_admin", False),
                "token_type": "admin"
            }
        
        return None
        
    except jwt.ExpiredSignatureError:
        logger.warning("Expired JWT token in WebSocket connection")
        return None
    except jwt.InvalidTokenError:
        logger.warning("Invalid JWT token in WebSocket connection")
        return None
    except Exception as e:
        logger.error(f"Error authenticating WebSocket token: {e}")
        return None


@websocket_router.websocket("/ws/data-generation/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = None
):
    """WebSocket endpoint for real-time data generation updates."""
    
    # Authenticate connection
    if not token:
        await websocket.close(code=4001, reason="Authentication token required")
        return
    
    user_info = authenticate_websocket_token(token)
    if not user_info:
        await websocket.close(code=4001, reason="Invalid authentication token")
        return
    
    # Connect and handle messages
    await manager.connect(websocket, session_id, user_info)
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message = json.loads(data)
            
            await handle_websocket_message(session_id, message, user_info)
            
    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected: {session_id}")
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON received from WebSocket client: {session_id}")
        await manager.send_message(session_id, {
            "type": "error",
            "data": {"message": "Invalid JSON format"},
            "timestamp": datetime.utcnow().isoformat()
        })
    except Exception as e:
        logger.error(f"WebSocket error for session {session_id}: {e}")
        await manager.send_message(session_id, {
            "type": "error", 
            "data": {"message": "Internal server error"},
            "timestamp": datetime.utcnow().isoformat()
        })
    finally:
        manager.disconnect(session_id)


async def handle_websocket_message(session_id: str, message: Dict[str, Any], user_info: Dict[str, Any]):
    """Handle incoming WebSocket message from client."""
    try:
        message_type = message.get("type")
        data = message.get("data", {})
        
        if message_type == "subscribe":
            # Subscribe to job updates
            job_id = data.get("job_id")
            if job_id:
                manager.subscribe_to_job(session_id, job_id)
                await manager.send_message(session_id, {
                    "type": "subscribed",
                    "data": {"job_id": job_id, "message": f"Subscribed to job {job_id}"},
                    "timestamp": datetime.utcnow().isoformat()
                })
        
        elif message_type == "unsubscribe":
            # Unsubscribe from job updates
            job_id = data.get("job_id")
            if job_id:
                manager.unsubscribe_from_job(session_id, job_id)
                await manager.send_message(session_id, {
                    "type": "unsubscribed",
                    "data": {"job_id": job_id, "message": f"Unsubscribed from job {job_id}"},
                    "timestamp": datetime.utcnow().isoformat()
                })
        
        elif message_type == "ping":
            # Heartbeat ping
            manager.last_heartbeat[session_id] = datetime.utcnow()
            await manager.send_message(session_id, {
                "type": "pong",
                "data": {"timestamp": datetime.utcnow().isoformat()},
                "timestamp": datetime.utcnow().isoformat()
            })
        
        elif message_type == "get_status":
            # Get current job status
            job_id = data.get("job_id")
            if job_id:
                # In real implementation, query job status from database
                await manager.send_message(session_id, {
                    "type": "status",
                    "data": {
                        "job_id": job_id,
                        "status": "running",  # Mock status
                        "message": "Job status retrieved"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                })
        
        else:
            logger.warning(f"Unknown WebSocket message type: {message_type}")
            await manager.send_message(session_id, {
                "type": "error",
                "data": {"message": f"Unknown message type: {message_type}"},
                "timestamp": datetime.utcnow().isoformat()
            })
            
    except Exception as e:
        logger.error(f"Error handling WebSocket message: {e}")
        await manager.send_message(session_id, {
            "type": "error",
            "data": {"message": "Error processing message"},
            "timestamp": datetime.utcnow().isoformat()
        })


# Public API for sending updates to WebSocket clients

async def send_progress_update(job_id: UUID, progress: GenerationProgress):
    """Send progress update to all subscribers of a job."""
    message = {
        "type": "progress",
        "job_id": str(job_id),
        "data": progress.dict(),
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await manager.broadcast_to_job_subscribers(str(job_id), message)
    logger.debug(f"Sent progress update for job {job_id} to {manager.get_job_subscriber_count(str(job_id))} subscribers")


async def send_completion_notification(job_id: UUID, result: GenerationResult):
    """Send completion notification to all subscribers of a job."""
    message = {
        "type": "complete",
        "job_id": str(job_id),
        "data": result.dict(),
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await manager.broadcast_to_job_subscribers(str(job_id), message)
    logger.info(f"Sent completion notification for job {job_id}")


async def send_error_notification(job_id: UUID, error_message: str, error_details: Optional[Dict[str, Any]] = None):
    """Send error notification to all subscribers of a job."""
    message = {
        "type": "error",
        "job_id": str(job_id),
        "data": {
            "message": error_message,
            "details": error_details or {}
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await manager.broadcast_to_job_subscribers(str(job_id), message)
    logger.error(f"Sent error notification for job {job_id}: {error_message}")


async def send_system_notification(message: str, notification_type: str = "info", target_sessions: Optional[Set[str]] = None):
    """Send system-wide notification."""
    notification = {
        "type": "system_notification",
        "data": {
            "message": message,
            "notification_type": notification_type
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    
    if target_sessions:
        # Send to specific sessions
        for session_id in target_sessions:
            await manager.send_message(session_id, notification)
    else:
        # Broadcast to all active connections
        for session_id in list(manager.active_connections.keys()):
            await manager.send_message(session_id, notification)
    
    logger.info(f"Sent system notification: {message}")


# Background task for connection cleanup
async def cleanup_connections_task():
    """Background task to clean up stale WebSocket connections."""
    while True:
        try:
            await manager.cleanup_stale_connections()
            await asyncio.sleep(300)  # Run every 5 minutes
        except Exception as e:
            logger.error(f"Error in connection cleanup task: {e}")
            await asyncio.sleep(60)  # Retry in 1 minute on error


# WebSocket statistics and monitoring
def get_websocket_stats() -> Dict[str, Any]:
    """Get WebSocket connection statistics."""
    return {
        "active_connections": manager.get_active_session_count(),
        "job_subscriptions": len(manager.job_subscriptions),
        "total_subscribers": sum(len(subscribers) for subscribers in manager.job_subscriptions.values()),
        "connection_by_type": {
            "user": len([s for s in manager.user_sessions.values() if s.get("token_type") == "user"]),
            "admin": len([s for s in manager.user_sessions.values() if s.get("token_type") == "admin"])
        }
    }


# Initialize cleanup task when module is imported
async def start_cleanup_task():
    """Start the connection cleanup background task."""
    asyncio.create_task(cleanup_connections_task())