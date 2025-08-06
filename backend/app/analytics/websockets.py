import asyncio
import json
from typing import Dict, Any
import websockets
import redis.asyncio as aioredis
from .data_collector import DataCollector
from .aggregator import AnalyticsAggregator

class AnalyticsWebSocketServer:
    """
    Real-time WebSocket server for live analytics streaming
    
    Capabilities:
    - Live event streaming
    - Organization-specific metrics
    - Performance monitoring
    """
    
    def __init__(self, 
                 redis_uri: str, 
                 data_collector: DataCollector, 
                 analytics_aggregator: AnalyticsAggregator):
        """
        Initialize WebSocket server with data sources
        
        Args:
            redis_uri (str): Redis connection URI
            data_collector (DataCollector): Data collection engine
            analytics_aggregator (AnalyticsAggregator): Analytics aggregation engine
        """
        self.redis_client = aioredis.from_url(redis_uri)
        self.data_collector = data_collector
        self.analytics_aggregator = analytics_aggregator
        self.active_connections: Dict[str, websockets.WebSocketServerProtocol] = {}
    
    async def register_connection(self, websocket: websockets.WebSocketServerProtocol, organization_id: str):
        """
        Register a new WebSocket connection for an organization
        
        Args:
            websocket (WebSocketServerProtocol): Active WebSocket connection
            organization_id (str): Tenant organization ID
        """
        self.active_connections[organization_id] = websocket
    
    async def unregister_connection(self, organization_id: str):
        """
        Remove a WebSocket connection for an organization
        
        Args:
            organization_id (str): Tenant organization ID
        """
        if organization_id in self.active_connections:
            del self.active_connections[organization_id]
    
    async def stream_live_events(self, organization_id: str):
        """
        Stream live events for a specific organization
        
        Args:
            organization_id (str): Tenant organization ID
        """
        redis_key = f"org:{organization_id}:events:*"
        
        while True:
            try:
                # Subscribe to Redis pub/sub for real-time events
                async with self.redis_client.pubsub() as pubsub:
                    await pubsub.subscribe(redis_key)
                    
                    async for message in pubsub.listen():
                        if message['type'] == 'message':
                            event_data = json.loads(message['data'])
                            
                            # Send event to active WebSocket connection
                            if organization_id in self.active_connections:
                                await self.active_connections[organization_id].send(
                                    json.dumps(event_data)
                                )
            except Exception as e:
                print(f"Error streaming events: {e}")
                await asyncio.sleep(5)  # Retry after a short delay
    
    async def periodic_metrics_update(self, organization_id: str, interval: int = 60):
        """
        Periodically send aggregated metrics
        
        Args:
            organization_id (str): Tenant organization ID
            interval (int, optional): Update interval in seconds
        """
        while True:
            try:
                # Retrieve current metrics
                metrics = self.analytics_aggregator.time_series_analysis(
                    organization_id, 
                    days=1  # Last 24 hours
                )
                
                # Send metrics to WebSocket
                if organization_id in self.active_connections:
                    await self.active_connections[organization_id].send(
                        json.dumps({
                            'type': 'metrics_update',
                            'data': metrics.to_dict(orient='records')
                        })
                    )
                
                await asyncio.sleep(interval)
            
            except Exception as e:
                print(f"Error sending periodic metrics: {e}")
                await asyncio.sleep(interval)
    
    async def handle_websocket(self, websocket: websockets.WebSocketServerProtocol, path: str):
        """
        Main WebSocket connection handler
        
        Args:
            websocket (WebSocketServerProtocol): Active WebSocket connection
            path (str): Connection path
        """
        try:
            # Extract organization ID from connection path
            organization_id = path.split('/')[-1]
            
            # Register connection
            await self.register_connection(websocket, organization_id)
            
            # Start live event streaming
            event_stream_task = asyncio.create_task(
                self.stream_live_events(organization_id)
            )
            
            # Start periodic metrics updates
            metrics_update_task = asyncio.create_task(
                self.periodic_metrics_update(organization_id)
            )
            
            # Wait for WebSocket connection to close
            await websocket.wait_closed()
        
        except Exception as e:
            print(f"WebSocket error: {e}")
        
        finally:
            # Cleanup tasks and connections
            await self.unregister_connection(organization_id)
            event_stream_task.cancel()
            metrics_update_task.cancel()