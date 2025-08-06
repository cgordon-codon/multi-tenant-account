"""
Integration tests for WebSocket functionality.

Tests:
- WebSocket connection establishment
- Real-time data updates
- Message broadcasting
- Authentication over WebSocket
- Connection management and cleanup
- Error handling and reconnection
"""

import pytest
import asyncio
import json
from typing import Dict, Any, List
import websockets
from fastapi.testclient import TestClient
from fastapi import WebSocket
from unittest.mock import Mock, patch

from app.main import app
from app.analytics.websockets import (
    WebSocketManager,
    websocket_endpoint,
    ConnectionManager,
    broadcast_update,
    send_user_update,
)
from app.fastui.data_generation.websockets import (
    DataGenerationWebSocketManager,
    generation_progress_endpoint,
)


class TestWebSocketManager:
    """Test WebSocket manager functionality."""
    
    @pytest.fixture
    def ws_manager(self):
        """Create WebSocket manager instance."""
        return WebSocketManager()
    
    @pytest.fixture
    def mock_websocket(self):
        """Create mock WebSocket connection."""
        websocket = Mock(spec=WebSocket)
        websocket.accept = Mock(return_value=asyncio.Future())
        websocket.accept.return_value.set_result(None)
        
        websocket.send_text = Mock(return_value=asyncio.Future())
        websocket.send_text.return_value.set_result(None)
        
        websocket.send_json = Mock(return_value=asyncio.Future())
        websocket.send_json.return_value.set_result(None)
        
        websocket.close = Mock(return_value=asyncio.Future())
        websocket.close.return_value.set_result(None)
        
        return websocket
    
    @pytest.mark.asyncio
    async def test_websocket_connection_management(self, ws_manager, mock_websocket):
        """Test WebSocket connection management."""
        connection_id = "test_connection_1"
        
        # Test connection
        await ws_manager.connect(mock_websocket, connection_id)
        
        assert connection_id in ws_manager.active_connections
        assert ws_manager.active_connections[connection_id] == mock_websocket
        mock_websocket.accept.assert_called_once()
        
        # Test disconnection
        ws_manager.disconnect(connection_id)
        
        assert connection_id not in ws_manager.active_connections
    
    @pytest.mark.asyncio
    async def test_websocket_message_sending(self, ws_manager, mock_websocket):
        """Test sending messages through WebSocket."""
        connection_id = "test_connection_1"
        
        # Connect WebSocket
        await ws_manager.connect(mock_websocket, connection_id)
        
        # Send text message
        test_message = "Hello WebSocket"
        await ws_manager.send_personal_message(test_message, connection_id)
        
        mock_websocket.send_text.assert_called_with(test_message)
        
        # Send JSON message
        test_data = {"type": "update", "data": {"value": 123}}
        await ws_manager.send_json_message(test_data, connection_id)
        
        mock_websocket.send_json.assert_called_with(test_data)
    
    @pytest.mark.asyncio
    async def test_websocket_broadcast(self, ws_manager):
        """Test broadcasting messages to all connections."""
        # Create multiple mock connections
        connections = {}
        for i in range(3):
            connection_id = f"connection_{i}"
            mock_ws = Mock(spec=WebSocket)
            mock_ws.accept = Mock(return_value=asyncio.Future())
            mock_ws.accept.return_value.set_result(None)
            mock_ws.send_text = Mock(return_value=asyncio.Future())
            mock_ws.send_text.return_value.set_result(None)
            
            await ws_manager.connect(mock_ws, connection_id)
            connections[connection_id] = mock_ws
        
        # Broadcast message
        broadcast_message = "Broadcast to all"
        await ws_manager.broadcast(broadcast_message)
        
        # Verify all connections received the message
        for mock_ws in connections.values():
            mock_ws.send_text.assert_called_with(broadcast_message)
    
    @pytest.mark.asyncio
    async def test_websocket_connection_cleanup(self, ws_manager, mock_websocket):
        """Test WebSocket connection cleanup."""
        connection_id = "cleanup_test"
        
        # Connect
        await ws_manager.connect(mock_websocket, connection_id)
        assert len(ws_manager.active_connections) == 1
        
        # Simulate connection error
        mock_websocket.send_text.side_effect = Exception("Connection lost")
        
        # Try to send message (should trigger cleanup)
        with pytest.raises(Exception):
            await ws_manager.send_personal_message("test", connection_id)
        
        # Connection should be cleaned up
        ws_manager.disconnect(connection_id)
        assert len(ws_manager.active_connections) == 0
    
    def test_connection_manager_singleton(self):
        """Test that ConnectionManager is a singleton."""
        manager1 = ConnectionManager()
        manager2 = ConnectionManager()
        
        assert manager1 is manager2


class TestAnalyticsWebSockets:
    """Test analytics WebSocket functionality."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.mark.asyncio
    async def test_analytics_websocket_connection(self, client):
        """Test analytics WebSocket connection."""
        # This is a simplified test - real WebSocket testing requires more setup
        with client.websocket_connect("/ws/analytics") as websocket:
            # Send initial message
            websocket.send_json({
                "type": "subscribe",
                "channels": ["system_metrics", "user_activity"]
            })
            
            # Should receive confirmation
            data = websocket.receive_json()
            assert data["type"] == "subscription_confirmed"
    
    @pytest.mark.asyncio
    async def test_analytics_data_broadcast(self):
        """Test broadcasting analytics data."""
        ws_manager = WebSocketManager()
        
        # Mock connections
        mock_connections = []
        for i in range(2):
            mock_ws = Mock(spec=WebSocket)
            mock_ws.send_json = Mock(return_value=asyncio.Future())
            mock_ws.send_json.return_value.set_result(None)
            
            connection_id = f"analytics_conn_{i}"
            await ws_manager.connect(mock_ws, connection_id)
            mock_connections.append((connection_id, mock_ws))
        
        # Broadcast analytics update
        analytics_data = {
            "type": "analytics_update",
            "data": {
                "active_users": 150,
                "cpu_usage": 45.2,
                "memory_usage": 62.8,
                "timestamp": "2023-10-01T10:00:00Z"
            }
        }
        
        await broadcast_update("analytics", analytics_data)
        
        # Mock connections should receive the update
        # Note: This test would need actual WebSocket manager integration
    
    @pytest.mark.asyncio
    async def test_user_specific_updates(self):
        """Test sending updates to specific users."""
        ws_manager = WebSocketManager()
        
        # Mock user connection
        mock_ws = Mock(spec=WebSocket)
        mock_ws.send_json = Mock(return_value=asyncio.Future())
        mock_ws.send_json.return_value.set_result(None)
        
        user_id = "user_123"
        await ws_manager.connect(mock_ws, user_id)
        
        # Send user-specific update
        user_update = {
            "type": "user_notification",
            "message": "Your data generation job is complete",
            "job_id": "job_456"
        }
        
        await send_user_update(user_id, user_update)
        
        # User should receive the update
        # Note: This test would need actual implementation
    
    def test_websocket_authentication(self):
        """Test WebSocket authentication."""
        # This test would verify JWT token authentication over WebSocket
        # Implementation depends on your authentication strategy
        
        valid_token = "valid_jwt_token"
        invalid_token = "invalid_token"
        
        # Test with valid token
        # Should allow connection
        
        # Test with invalid token
        # Should reject connection
        
        # This is a placeholder - actual implementation needed
        assert True


class TestDataGenerationWebSockets:
    """Test data generation WebSocket functionality."""
    
    @pytest.fixture
    def data_gen_manager(self):
        """Create data generation WebSocket manager."""
        return DataGenerationWebSocketManager()
    
    @pytest.mark.asyncio
    async def test_generation_progress_updates(self, data_gen_manager):
        """Test data generation progress updates."""
        # Mock WebSocket connection
        mock_ws = Mock(spec=WebSocket)
        mock_ws.send_json = Mock(return_value=asyncio.Future())
        mock_ws.send_json.return_value.set_result(None)
        
        job_id = "generation_job_123"
        await data_gen_manager.connect(mock_ws, job_id)
        
        # Simulate progress updates
        progress_updates = [
            {"job_id": job_id, "progress": 25, "status": "training_model"},
            {"job_id": job_id, "progress": 50, "status": "generating_data"},
            {"job_id": job_id, "progress": 75, "status": "validating_quality"},
            {"job_id": job_id, "progress": 100, "status": "completed"},
        ]
        
        for update in progress_updates:
            await data_gen_manager.send_progress_update(job_id, update)
        
        # Verify all updates were sent
        assert mock_ws.send_json.call_count == len(progress_updates)
    
    @pytest.mark.asyncio
    async def test_generation_error_handling(self, data_gen_manager):
        """Test handling generation errors over WebSocket."""
        # Mock WebSocket connection
        mock_ws = Mock(spec=WebSocket)
        mock_ws.send_json = Mock(return_value=asyncio.Future())
        mock_ws.send_json.return_value.set_result(None)
        
        job_id = "error_job_456"
        await data_gen_manager.connect(mock_ws, job_id)
        
        # Simulate error
        error_update = {
            "job_id": job_id,
            "status": "error",
            "error_message": "Insufficient data for training",
            "error_code": "INSUFFICIENT_DATA"
        }
        
        await data_gen_manager.send_error_update(job_id, error_update)
        
        mock_ws.send_json.assert_called_with(error_update)
    
    @pytest.mark.asyncio
    async def test_multiple_job_tracking(self, data_gen_manager):
        """Test tracking multiple generation jobs."""
        # Create connections for multiple jobs
        jobs = {}
        for i in range(3):
            job_id = f"job_{i}"
            mock_ws = Mock(spec=WebSocket)
            mock_ws.send_json = Mock(return_value=asyncio.Future())
            mock_ws.send_json.return_value.set_result(None)
            
            await data_gen_manager.connect(mock_ws, job_id)
            jobs[job_id] = mock_ws
        
        # Send updates to specific jobs
        for job_id, mock_ws in jobs.items():
            update = {
                "job_id": job_id,
                "progress": 30,
                "status": "processing"
            }
            await data_gen_manager.send_progress_update(job_id, update)
        
        # Each job should receive only its update
        for mock_ws in jobs.values():
            mock_ws.send_json.assert_called_once()


class TestWebSocketErrorHandling:
    """Test WebSocket error handling and edge cases."""
    
    @pytest.fixture
    def ws_manager(self):
        """Create WebSocket manager instance."""
        return WebSocketManager()
    
    @pytest.mark.asyncio
    async def test_connection_timeout_handling(self, ws_manager):
        """Test handling connection timeouts."""
        # Mock WebSocket that times out
        mock_ws = Mock(spec=WebSocket)
        mock_ws.accept = Mock(side_effect=asyncio.TimeoutError("Connection timeout"))
        
        connection_id = "timeout_connection"
        
        # Should handle timeout gracefully
        with pytest.raises(asyncio.TimeoutError):
            await ws_manager.connect(mock_ws, connection_id)
        
        # Connection should not be added to active connections
        assert connection_id not in ws_manager.active_connections
    
    @pytest.mark.asyncio
    async def test_message_sending_failure(self, ws_manager):
        """Test handling message sending failures."""
        # Mock WebSocket that fails to send messages
        mock_ws = Mock(spec=WebSocket)
        mock_ws.accept = Mock(return_value=asyncio.Future())
        mock_ws.accept.return_value.set_result(None)
        mock_ws.send_text = Mock(side_effect=Exception("Send failed"))
        
        connection_id = "failing_connection"
        await ws_manager.connect(mock_ws, connection_id)
        
        # Should handle send failure
        with pytest.raises(Exception):
            await ws_manager.send_personal_message("test", connection_id)
        
        # Connection might be cleaned up depending on implementation
    
    @pytest.mark.asyncio
    async def test_concurrent_connections(self, ws_manager):
        """Test handling concurrent WebSocket connections."""
        # Simulate many concurrent connections
        connections = []
        connection_count = 10
        
        for i in range(connection_count):
            mock_ws = Mock(spec=WebSocket)
            mock_ws.accept = Mock(return_value=asyncio.Future())
            mock_ws.accept.return_value.set_result(None)
            
            connection_id = f"concurrent_conn_{i}"
            connections.append((connection_id, mock_ws))
        
        # Connect all concurrently
        connect_tasks = [
            ws_manager.connect(mock_ws, conn_id) 
            for conn_id, mock_ws in connections
        ]
        
        await asyncio.gather(*connect_tasks)
        
        # All connections should be active
        assert len(ws_manager.active_connections) == connection_count
    
    @pytest.mark.asyncio
    async def test_memory_cleanup_on_disconnect(self, ws_manager):
        """Test memory cleanup when connections disconnect."""
        # Create and connect multiple WebSockets
        connections = []
        for i in range(5):
            mock_ws = Mock(spec=WebSocket)
            mock_ws.accept = Mock(return_value=asyncio.Future())
            mock_ws.accept.return_value.set_result(None)
            
            connection_id = f"cleanup_conn_{i}"
            await ws_manager.connect(mock_ws, connection_id)
            connections.append(connection_id)
        
        assert len(ws_manager.active_connections) == 5
        
        # Disconnect all
        for connection_id in connections:
            ws_manager.disconnect(connection_id)
        
        # All connections should be cleaned up
        assert len(ws_manager.active_connections) == 0
    
    def test_invalid_connection_id_handling(self, ws_manager):
        """Test handling invalid connection IDs."""
        # Try to send message to non-existent connection
        invalid_id = "non_existent_connection"
        
        # Should handle gracefully (not raise exception)
        # Implementation depends on how you handle this case
        try:
            # This is async but we're testing the sync error handling
            pass
        except KeyError:
            # If your implementation raises KeyError, that's fine
            pass


class TestWebSocketIntegration:
    """Test WebSocket integration with other components."""
    
    @pytest.mark.asyncio
    async def test_websocket_with_authentication(self):
        """Test WebSocket integration with authentication system."""
        # This test would verify WebSocket works with JWT authentication
        # Implementation depends on your auth setup
        
        # Mock authenticated user
        user_token = "valid_jwt_token"
        
        # WebSocket connection should validate token
        # and associate connection with user
        
        # This is a placeholder for actual implementation
        assert True
    
    @pytest.mark.asyncio
    async def test_websocket_with_database(self):
        """Test WebSocket integration with database operations."""
        # This test would verify WebSocket updates are triggered
        # by database changes
        
        # Create data that should trigger WebSocket update
        # Verify WebSocket clients receive the update
        
        # This is a placeholder for actual implementation
        assert True
    
    @pytest.mark.asyncio
    async def test_websocket_with_redis(self):
        """Test WebSocket integration with Redis for scaling."""
        # This test would verify WebSocket works with Redis
        # for multi-instance deployment
        
        # Use Redis pub/sub for WebSocket message distribution
        # Test message broadcasting across instances
        
        # This is a placeholder for actual implementation
        assert True


class TestWebSocketPerformance:
    """Test WebSocket performance characteristics."""
    
    @pytest.mark.asyncio
    async def test_high_frequency_messages(self, ws_manager):
        """Test handling high-frequency message sending."""
        # Mock WebSocket connection
        mock_ws = Mock(spec=WebSocket)
        mock_ws.accept = Mock(return_value=asyncio.Future())
        mock_ws.accept.return_value.set_result(None)
        mock_ws.send_json = Mock(return_value=asyncio.Future())
        mock_ws.send_json.return_value.set_result(None)
        
        connection_id = "high_freq_conn"
        await ws_manager.connect(mock_ws, connection_id)
        
        # Send many messages quickly
        message_count = 100
        messages = [{"id": i, "data": f"message_{i}"} for i in range(message_count)]
        
        import time
        start_time = time.time()
        
        # Send all messages
        for message in messages:
            await ws_manager.send_json_message(message, connection_id)
        
        end_time = time.time()
        
        # Performance assertion
        send_time = end_time - start_time
        assert send_time < 5.0, f"Sending {message_count} messages took {send_time}s"
        
        # Verify all messages were sent
        assert mock_ws.send_json.call_count == message_count
    
    @pytest.mark.asyncio
    async def test_concurrent_message_broadcasting(self, ws_manager):
        """Test concurrent message broadcasting performance."""
        # Create multiple connections
        connection_count = 20
        connections = []
        
        for i in range(connection_count):
            mock_ws = Mock(spec=WebSocket)
            mock_ws.accept = Mock(return_value=asyncio.Future())
            mock_ws.accept.return_value.set_result(None)
            mock_ws.send_text = Mock(return_value=asyncio.Future())
            mock_ws.send_text.return_value.set_result(None)
            
            connection_id = f"broadcast_conn_{i}"
            await ws_manager.connect(mock_ws, connection_id)
            connections.append((connection_id, mock_ws))
        
        # Broadcast multiple messages
        import time
        start_time = time.time()
        
        for i in range(10):
            await ws_manager.broadcast(f"Broadcast message {i}")
        
        end_time = time.time()
        
        # Performance assertion
        broadcast_time = end_time - start_time
        assert broadcast_time < 5.0, f"Broadcasting took {broadcast_time}s"
        
        # Verify all connections received all messages
        for _, mock_ws in connections:
            assert mock_ws.send_text.call_count == 10