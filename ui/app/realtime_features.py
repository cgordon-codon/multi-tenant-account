"""
Real-time Features for Multi-Tenant SaaS Platform
WebSocket and Server-Sent Events (SSE) implementation for live updates
"""

import json
import time
import threading
from datetime import datetime
from typing import Dict, List, Any, Optional
from collections import defaultdict

from flask import Flask, request, Response, session, current_app
from flask_socketio import SocketIO, emit, join_room, leave_room, disconnect
import redis

# Global registry for SSE connections
sse_clients = defaultdict(list)
active_connections = {}

class RealTimeManager:
    """Manages real-time connections and message broadcasting"""
    
    def __init__(self, app: Flask = None, redis_client=None):
        self.app = app
        self.redis_client = redis_client
        self.socketio = None
        self.background_thread = None
        self.thread_stop_event = threading.Event()
        
        if app:
            self.init_app(app)
    
    def init_app(self, app: Flask):
        """Initialize the real-time manager with Flask app"""
        self.app = app
        
        # Initialize SocketIO
        self.socketio = SocketIO(
            app, 
            cors_allowed_origins="*",
            async_mode='threading',
            engineio_logger=False,
            socketio_logger=False
        )
        
        # Register event handlers
        self._register_socketio_events()
        
        # Start background thread for periodic updates
        if not self.background_thread:
            self.background_thread = threading.Thread(
                target=self._background_updates,
                daemon=True
            )
            self.background_thread.start()
    
    def _register_socketio_events(self):
        """Register WebSocket event handlers"""
        
        @self.socketio.on('connect')
        def handle_connect(auth=None):
            """Handle client connection"""
            client_id = request.sid
            
            # Verify authentication
            if not session.get('api_key') and not session.get('admin_logged_in'):
                current_app.logger.warning(f"Unauthorized WebSocket connection attempt: {client_id}")
                disconnect()
                return False
            
            # Get user context
            user_context = {
                'client_id': client_id,
                'api_key': session.get('api_key'),
                'admin': session.get('admin_logged_in', False),
                'organization_id': session.get('organization_id'),
                'connected_at': datetime.utcnow().isoformat()
            }
            
            active_connections[client_id] = user_context
            
            # Join appropriate rooms
            if user_context['admin']:
                join_room('admin')
            if user_context['organization_id']:
                join_room(f"org_{user_context['organization_id']}")
            
            current_app.logger.info(f"WebSocket client connected: {client_id}")
            
            # Send welcome message
            emit('connection_established', {
                'status': 'connected',
                'client_id': client_id,
                'server_time': datetime.utcnow().isoformat()
            })
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """Handle client disconnection"""
            client_id = request.sid
            
            if client_id in active_connections:
                user_context = active_connections[client_id]
                
                # Leave rooms
                if user_context['admin']:
                    leave_room('admin')
                if user_context['organization_id']:
                    leave_room(f"org_{user_context['organization_id']}")
                
                del active_connections[client_id]
                current_app.logger.info(f"WebSocket client disconnected: {client_id}")
        
        @self.socketio.on('subscribe')
        def handle_subscribe(data):
            """Handle subscription to specific data streams"""
            client_id = request.sid
            if client_id not in active_connections:
                disconnect()
                return
            
            subscription_type = data.get('type')
            subscription_id = data.get('id')
            
            if subscription_type == 'sdv_job' and subscription_id:
                join_room(f"job_{subscription_id}")
                emit('subscribed', {'type': subscription_type, 'id': subscription_id})
            elif subscription_type == 'dashboard':
                join_room('dashboard_updates')
                emit('subscribed', {'type': subscription_type})
            elif subscription_type == 'notifications':
                join_room(f"notifications_{active_connections[client_id]['api_key']}")
                emit('subscribed', {'type': subscription_type})
        
        @self.socketio.on('unsubscribe')
        def handle_unsubscribe(data):
            """Handle unsubscription from data streams"""
            subscription_type = data.get('type')
            subscription_id = data.get('id')
            
            if subscription_type == 'sdv_job' and subscription_id:
                leave_room(f"job_{subscription_id}")
                emit('unsubscribed', {'type': subscription_type, 'id': subscription_id})
            elif subscription_type == 'dashboard':
                leave_room('dashboard_updates')
                emit('unsubscribed', {'type': subscription_type})
    
    def broadcast_sdv_progress(self, job_id: str, progress_data: Dict[str, Any]):
        """Broadcast SDV job progress to subscribers"""
        if self.socketio:
            self.socketio.emit('sdv_progress', {
                'job_id': job_id,
                'progress': progress_data,
                'timestamp': datetime.utcnow().isoformat()
            }, room=f"job_{job_id}")
    
    def broadcast_dashboard_update(self, data: Dict[str, Any], organization_id: str = None):
        """Broadcast dashboard updates"""
        if self.socketio:
            room = f"org_{organization_id}" if organization_id else 'dashboard_updates'
            self.socketio.emit('dashboard_update', {
                'data': data,
                'timestamp': datetime.utcnow().isoformat()
            }, room=room)
    
    def send_notification(self, user_key: str, notification: Dict[str, Any]):
        """Send real-time notification to specific user"""
        if self.socketio:
            self.socketio.emit('notification', {
                'notification': notification,
                'timestamp': datetime.utcnow().isoformat()
            }, room=f"notifications_{user_key}")
    
    def broadcast_system_alert(self, alert: Dict[str, Any], admin_only: bool = False):
        """Broadcast system-wide alerts"""
        if self.socketio:
            room = 'admin' if admin_only else None
            self.socketio.emit('system_alert', {
                'alert': alert,
                'timestamp': datetime.utcnow().isoformat()
            }, room=room)
    
    def _background_updates(self):
        """Background thread for periodic updates"""
        while not self.thread_stop_event.is_set():
            try:
                # Send periodic system status updates
                if len(active_connections) > 0:
                    system_status = {
                        'active_connections': len(active_connections),
                        'server_time': datetime.utcnow().isoformat(),
                        'system_load': 0.45,  # Mock system load
                        'memory_usage': 67.2   # Mock memory usage
                    }
                    
                    self.broadcast_dashboard_update({
                        'type': 'system_status',
                        'data': system_status
                    })
                
                # Wait before next update
                self.thread_stop_event.wait(30)  # Update every 30 seconds
                
            except Exception as e:
                current_app.logger.error(f"Background update error: {e}")
                self.thread_stop_event.wait(60)  # Wait longer on error

# Server-Sent Events (SSE) Implementation
def create_sse_stream(user_key: str, stream_type: str = 'general'):
    """Create SSE stream for a user"""
    
    def event_stream():
        """Generate SSE events"""
        client_id = f"{user_key}_{stream_type}_{int(time.time())}"
        sse_clients[user_key].append(client_id)
        
        try:
            # Send initial connection event
            yield f"data: {json.dumps({'type': 'connected', 'client_id': client_id, 'timestamp': datetime.utcnow().isoformat()})}\n\n"
            
            # Keep connection alive and send periodic updates
            last_heartbeat = time.time()
            
            while True:
                current_time = time.time()
                
                # Send heartbeat every 30 seconds
                if current_time - last_heartbeat >= 30:
                    heartbeat_data = {
                        'type': 'heartbeat',
                        'timestamp': datetime.utcnow().isoformat(),
                        'server_time': int(current_time)
                    }
                    yield f"data: {json.dumps(heartbeat_data)}\n\n"
                    last_heartbeat = current_time
                
                # Check for messages (in production, use Redis pub/sub or message queue)
                if stream_type == 'dashboard':
                    # Send mock dashboard updates
                    dashboard_data = {
                        'type': 'dashboard_update',
                        'data': {
                            'active_users': len(active_connections),
                            'api_calls_minute': 45,
                            'system_load': round(time.time() % 100 / 100, 2)
                        },
                        'timestamp': datetime.utcnow().isoformat()
                    }
                    yield f"data: {json.dumps(dashboard_data)}\n\n"
                
                time.sleep(10)  # Check for updates every 10 seconds
                
        except GeneratorExit:
            # Client disconnected
            if client_id in sse_clients[user_key]:
                sse_clients[user_key].remove(client_id)
        except Exception as e:
            current_app.logger.error(f"SSE stream error: {e}")
            if client_id in sse_clients[user_key]:
                sse_clients[user_key].remove(client_id)
    
    return Response(
        event_stream(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Cache-Control'
        }
    )

# Helper functions for SSE broadcasting
def broadcast_sse_message(user_key: str, message: Dict[str, Any]):
    """Broadcast message to all SSE clients for a user"""
    # In production, this would use Redis pub/sub or similar
    # For now, store in memory for next SSE poll
    pass

def broadcast_sse_to_all(message: Dict[str, Any]):
    """Broadcast message to all SSE clients"""
    # In production, this would use Redis pub/sub or similar
    pass

# Initialize global real-time manager
realtime_manager = None

def init_realtime_features(app: Flask, redis_client=None):
    """Initialize real-time features with Flask app"""
    global realtime_manager
    
    realtime_manager = RealTimeManager(app, redis_client)
    
    # Add SSE routes
    @app.route('/api/stream/dashboard')
    def dashboard_stream():
        """SSE stream for dashboard updates"""
        if not session.get('api_key') and not session.get('admin_logged_in'):
            return Response('Unauthorized', status=401)
        
        user_key = session.get('api_key', 'admin')
        return create_sse_stream(user_key, 'dashboard')
    
    @app.route('/api/stream/notifications')
    def notifications_stream():
        """SSE stream for notifications"""
        if not session.get('api_key'):
            return Response('Unauthorized', status=401)
        
        user_key = session.get('api_key')
        return create_sse_stream(user_key, 'notifications')
    
    @app.route('/api/stream/jobs/<job_id>')
    def job_progress_stream(job_id):
        """SSE stream for specific job progress"""
        if not session.get('api_key'):
            return Response('Unauthorized', status=401)
        
        user_key = session.get('api_key')
        return create_sse_stream(user_key, f'job_{job_id}')
    
    return realtime_manager

# Background job simulator for testing
class BackgroundJobSimulator:
    """Simulates background jobs with real-time updates"""
    
    def __init__(self, realtime_manager: RealTimeManager):
        self.realtime_manager = realtime_manager
        self.active_jobs = {}
    
    def start_job_simulation(self, job_id: str, total_steps: int = 10):
        """Start simulating a background job with progress updates"""
        if job_id in self.active_jobs:
            return
        
        def simulate_job():
            try:
                self.active_jobs[job_id] = {'status': 'running', 'progress': 0}
                
                for step in range(1, total_steps + 1):
                    if job_id not in self.active_jobs:
                        break  # Job was cancelled
                    
                    progress = (step / total_steps) * 100
                    progress_data = {
                        'status': 'running',
                        'progress': progress,
                        'step': step,
                        'total_steps': total_steps,
                        'message': f'Processing step {step} of {total_steps}'
                    }
                    
                    self.active_jobs[job_id] = progress_data
                    
                    # Broadcast progress update
                    if self.realtime_manager:
                        self.realtime_manager.broadcast_sdv_progress(job_id, progress_data)
                    
                    time.sleep(2)  # Simulate work
                
                # Job completed
                if job_id in self.active_jobs:
                    completion_data = {
                        'status': 'completed',
                        'progress': 100,
                        'message': 'Job completed successfully'
                    }
                    self.active_jobs[job_id] = completion_data
                    
                    if self.realtime_manager:
                        self.realtime_manager.broadcast_sdv_progress(job_id, completion_data)
                    
                    # Clean up after 5 minutes
                    threading.Timer(300, lambda: self.active_jobs.pop(job_id, None)).start()
                    
            except Exception as e:
                # Job failed
                error_data = {
                    'status': 'failed',
                    'progress': 0,
                    'error': str(e)
                }
                self.active_jobs[job_id] = error_data
                
                if self.realtime_manager:
                    self.realtime_manager.broadcast_sdv_progress(job_id, error_data)
        
        # Start job in background thread
        job_thread = threading.Thread(target=simulate_job, daemon=True)
        job_thread.start()
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a job"""
        return self.active_jobs.get(job_id)
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a running job"""
        if job_id in self.active_jobs:
            del self.active_jobs[job_id]
            return True
        return False

# Global job simulator instance
job_simulator = None

def get_job_simulator():
    """Get the global job simulator instance"""
    global job_simulator, realtime_manager
    
    if not job_simulator and realtime_manager:
        job_simulator = BackgroundJobSimulator(realtime_manager)
    
    return job_simulator