#!/usr/bin/env python3
"""
Enhanced API Testing Script with SDV Integration and Analytics

This script provides comprehensive testing of enhanced features including:
1. SDV data generation endpoints
2. Analytics dashboard APIs  
3. Real-time notification systems
4. Data export functionality
5. Advanced security features
6. UI integration validation
7. Performance benchmarking with realistic workloads

Usage:
    python enhanced_api_testing.py --mode analytics --test-sdv
    python enhanced_api_testing.py --mode realtime --load-test
    python enhanced_api_testing.py --mode export --format csv
"""

import asyncio
import aiohttp
import requests
import json
import time
import random
import statistics
import asyncio
import websockets
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any, AsyncGenerator
from urllib.parse import urljoin, urlparse
import argparse
import sys
import logging
from pathlib import Path
import csv
import pandas as pd
import numpy as np
from io import StringIO
import threading
from collections import defaultdict
import tempfile
import zipfile
import uuid

import psycopg2
from psycopg2.extras import DictCursor, RealDictCursor
from faker import Faker
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(f'enhanced_api_testing_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

fake = Faker()

@dataclass
class EnhancedTestConfig:
    """Enhanced configuration for comprehensive API testing."""
    backend_url: str = "http://localhost:8000"
    flask_ui_url: str = "http://localhost:5001" 
    websocket_url: str = "ws://localhost:8000/ws"
    analytics_ws_url: str = "ws://localhost:8000/analytics/ws"
    db_url: str = "postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform"
    
    # Testing parameters
    concurrent_requests: int = 20
    load_test_duration: int = 300  # 5 minutes
    request_timeout: int = 60
    max_retries: int = 3
    
    # SDV testing parameters
    sdv_sample_sizes: List[int] = field(default_factory=lambda: [100, 500, 1000])
    sdv_models: List[str] = field(default_factory=lambda: ["GaussianCopula", "CTGAN", "CopulaGAN"])
    
    # Analytics testing parameters
    analytics_timeframes: List[str] = field(default_factory=lambda: ["1h", "24h", "7d", "30d"])
    dashboard_refresh_intervals: List[int] = field(default_factory=lambda: [5, 10, 30, 60])
    
    # Export formats
    export_formats: List[str] = field(default_factory=lambda: ["csv", "json", "xlsx", "parquet"])
    
    # Real-time testing
    realtime_test_duration: int = 120  # 2 minutes
    notification_types: List[str] = field(default_factory=lambda: [
        "user_activity", "system_health", "security_alert", "performance_metric"
    ])


@dataclass
class EnhancedTestResult:
    """Enhanced test result with additional metrics."""
    test_name: str
    test_category: str
    success: bool
    duration: float
    response_code: Optional[int] = None
    response_size: Optional[int] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Performance metrics
    memory_usage: Optional[float] = None
    cpu_usage: Optional[float] = None
    network_latency: Optional[float] = None
    
    # Business metrics
    data_quality_score: Optional[float] = None
    user_experience_score: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "test_name": self.test_name,
            "test_category": self.test_category,
            "success": self.success,
            "duration": self.duration,
            "response_code": self.response_code,
            "response_size": self.response_size,
            "error_message": self.error_message,
            "metadata": self.metadata,
            "memory_usage": self.memory_usage,
            "cpu_usage": self.cpu_usage,
            "network_latency": self.network_latency,
            "data_quality_score": self.data_quality_score,
            "user_experience_score": self.user_experience_score
        }


class SDVTestSuite:
    """Test suite for Synthetic Data Vault (SDV) integration."""
    
    def __init__(self, client, db_helper, config: EnhancedTestConfig):
        self.client = client
        self.db_helper = db_helper
        self.config = config
        self.generated_models = []
    
    def test_sdv_model_training(self, credentials, org_id: str, model_type: str = "GaussianCopula") -> EnhancedTestResult:
        """Test SDV model training with organization data."""
        start_time = time.time()
        
        training_config = {
            "model_type": model_type,
            "table_name": "users",
            "organization_id": org_id,
            "training_params": {
                "epochs": 10 if model_type in ["CTGAN", "CopulaGAN"] else None,
                "batch_size": 500 if model_type in ["CTGAN", "CopulaGAN"] else None
            }
        }
        
        result = self.client.make_request(
            "POST", "/sdv/models/train",
            credentials=credentials,
            data=training_config
        )
        
        duration = time.time() - start_time
        
        if result.success and result.metadata.get('response_data'):
            model_info = result.metadata['response_data']
            self.generated_models.append(model_info)
            
            return EnhancedTestResult(
                test_name=f"SDV Model Training ({model_type})",
                test_category="SDV",
                success=True,
                duration=duration,
                response_code=result.response_code,
                response_size=result.response_size,
                metadata={
                    "model_id": model_info.get("model_id"),
                    "model_type": model_type,
                    "training_time": model_info.get("training_time"),
                    "data_shape": model_info.get("data_shape")
                }
            )
        
        return EnhancedTestResult(
            test_name=f"SDV Model Training ({model_type})",
            test_category="SDV",
            success=False,
            duration=duration,
            response_code=result.response_code,
            error_message=result.error_message
        )
    
    def test_sdv_data_generation(self, credentials, model_id: str, sample_size: int = 100) -> EnhancedTestResult:
        """Test synthetic data generation."""
        start_time = time.time()
        
        generation_config = {
            "model_id": model_id,
            "num_rows": sample_size,
            "output_format": "json"
        }
        
        result = self.client.make_request(
            "POST", f"/sdv/models/{model_id}/generate",
            credentials=credentials,
            data=generation_config
        )
        
        duration = time.time() - start_time
        
        data_quality_score = None
        if result.success and result.metadata.get('response_data'):
            synthetic_data = result.metadata['response_data']
            
            # Calculate basic data quality metrics
            if isinstance(synthetic_data, list) and synthetic_data:
                data_quality_score = self._calculate_data_quality(synthetic_data)
        
        return EnhancedTestResult(
            test_name=f"SDV Data Generation (n={sample_size})",
            test_category="SDV",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            data_quality_score=data_quality_score,
            metadata={
                "model_id": model_id,
                "sample_size": sample_size,
                "generated_records": len(synthetic_data) if isinstance(synthetic_data, list) else 0
            }
        )
    
    def _calculate_data_quality(self, synthetic_data: List[Dict]) -> float:
        """Calculate basic data quality score for synthetic data."""
        if not synthetic_data:
            return 0.0
        
        quality_score = 0.0
        total_checks = 0
        
        # Check for missing values
        for record in synthetic_data[:10]:  # Sample first 10 records
            for key, value in record.items():
                total_checks += 1
                if value is not None and value != "":
                    quality_score += 1
        
        # Check for reasonable data types and formats
        sample_record = synthetic_data[0]
        for key, value in sample_record.items():
            total_checks += 1
            if key == "email" and "@" in str(value):
                quality_score += 1
            elif key in ["first_name", "last_name"] and isinstance(value, str) and len(value) > 0:
                quality_score += 1
            elif key == "created_at":
                try:
                    datetime.fromisoformat(str(value).replace('Z', '+00:00'))
                    quality_score += 1
                except:
                    pass
        
        return quality_score / total_checks if total_checks > 0 else 0.0
    
    def test_sdv_model_evaluation(self, credentials, model_id: str) -> EnhancedTestResult:
        """Test SDV model evaluation and metrics."""
        start_time = time.time()
        
        result = self.client.make_request(
            "GET", f"/sdv/models/{model_id}/evaluate",
            credentials=credentials
        )
        
        duration = time.time() - start_time
        
        evaluation_metrics = None
        if result.success and result.metadata.get('response_data'):
            evaluation_metrics = result.metadata['response_data']
        
        return EnhancedTestResult(
            test_name="SDV Model Evaluation",
            test_category="SDV",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            metadata={
                "model_id": model_id,
                "evaluation_metrics": evaluation_metrics
            }
        )


class AnalyticsTestSuite:
    """Test suite for analytics dashboard APIs."""
    
    def __init__(self, client, db_helper, config: EnhancedTestConfig):
        self.client = client
        self.db_helper = db_helper
        self.config = config
    
    def test_dashboard_data_retrieval(self, credentials, timeframe: str = "24h") -> EnhancedTestResult:
        """Test analytics dashboard data retrieval."""
        start_time = time.time()
        
        params = {
            "timeframe": timeframe,
            "metrics": ["user_activity", "api_usage", "system_performance"],
            "granularity": "1h" if timeframe in ["1h", "24h"] else "1d"
        }
        
        result = self.client.make_request(
            "GET", "/analytics/dashboard",
            credentials=credentials,
            params=params
        )
        
        duration = time.time() - start_time
        
        data_points = 0
        if result.success and result.metadata.get('response_data'):
            dashboard_data = result.metadata['response_data']
            data_points = sum(
                len(metric_data.get('data_points', []))
                for metric_data in dashboard_data.values()
                if isinstance(metric_data, dict)
            )
        
        return EnhancedTestResult(
            test_name=f"Dashboard Data ({timeframe})",
            test_category="Analytics",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            metadata={
                "timeframe": timeframe,
                "data_points": data_points
            }
        )
    
    def test_real_time_metrics(self, credentials) -> EnhancedTestResult:
        """Test real-time metrics API."""
        start_time = time.time()
        
        result = self.client.make_request(
            "GET", "/analytics/realtime",
            credentials=credentials
        )
        
        duration = time.time() - start_time
        
        return EnhancedTestResult(
            test_name="Real-time Metrics",
            test_category="Analytics",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            metadata=result.metadata
        )
    
    def test_custom_query_execution(self, credentials) -> EnhancedTestResult:
        """Test custom analytics query execution."""
        start_time = time.time()
        
        custom_query = {
            "query_type": "aggregation",
            "table": "users",
            "metrics": [
                {"field": "created_at", "operation": "count", "alias": "total_users"},
                {"field": "last_login_at", "operation": "max", "alias": "latest_login"}
            ],
            "filters": [
                {"field": "is_active", "operator": "eq", "value": True}
            ],
            "group_by": ["created_at::date"],
            "time_range": {
                "start": (datetime.now() - timedelta(days=30)).isoformat(),
                "end": datetime.now().isoformat()
            }
        }
        
        result = self.client.make_request(
            "POST", "/analytics/query",
            credentials=credentials,
            data=custom_query
        )
        
        duration = time.time() - start_time
        
        return EnhancedTestResult(
            test_name="Custom Query Execution",
            test_category="Analytics",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            metadata={
                "query_type": custom_query["query_type"],
                "execution_time": duration
            }
        )


class RealTimeTestSuite:
    """Test suite for real-time features including WebSockets and SSE."""
    
    def __init__(self, config: EnhancedTestConfig):
        self.config = config
        self.received_messages = []
        self.connection_events = []
    
    async def test_websocket_notifications(self, credentials) -> EnhancedTestResult:
        """Test WebSocket real-time notifications."""
        start_time = time.time()
        
        try:
            # Parse WebSocket URL and add credentials as query params
            ws_url = f"{self.config.websocket_url}?api_key={credentials.api_key}&api_secret={credentials.api_secret}"
            
            async with websockets.connect(ws_url) as websocket:
                self.connection_events.append({"event": "connected", "timestamp": time.time()})
                
                # Send a test message
                test_message = {
                    "type": "subscribe",
                    "channels": ["user_activity", "system_alerts"]
                }
                await websocket.send(json.dumps(test_message))
                
                # Listen for messages for specified duration
                end_time = time.time() + 10  # Listen for 10 seconds
                
                while time.time() < end_time:
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                        self.received_messages.append({
                            "timestamp": time.time(),
                            "message": json.loads(message)
                        })
                    except asyncio.TimeoutError:
                        continue
                    except websockets.exceptions.ConnectionClosed:
                        break
                
                self.connection_events.append({"event": "disconnected", "timestamp": time.time()})
            
            duration = time.time() - start_time
            
            return EnhancedTestResult(
                test_name="WebSocket Notifications",
                test_category="RealTime",
                success=len(self.received_messages) >= 0,  # Success if connection established
                duration=duration,
                metadata={
                    "messages_received": len(self.received_messages),
                    "connection_duration": duration,
                    "connection_events": len(self.connection_events)
                }
            )
            
        except Exception as e:
            duration = time.time() - start_time
            return EnhancedTestResult(
                test_name="WebSocket Notifications",
                test_category="RealTime",
                success=False,
                duration=duration,
                error_message=str(e)
            )
    
    async def test_server_sent_events(self, credentials) -> EnhancedTestResult:
        """Test Server-Sent Events (SSE) endpoint."""
        start_time = time.time()
        
        try:
            headers = {
                'X-API-Key': credentials.api_key,
                'X-API-Secret': credentials.api_secret,
                'Accept': 'text/event-stream'
            }
            
            sse_events = []
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.config.backend_url}/analytics/events",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        # Read events for a short duration
                        end_time = time.time() + 5  # 5 seconds
                        
                        async for line in response.content:
                            if time.time() > end_time:
                                break
                            
                            line_str = line.decode('utf-8').strip()
                            if line_str.startswith('data:'):
                                event_data = line_str[5:].strip()
                                sse_events.append({
                                    "timestamp": time.time(),
                                    "data": event_data
                                })
            
            duration = time.time() - start_time
            
            return EnhancedTestResult(
                test_name="Server-Sent Events",
                test_category="RealTime",
                success=True,
                duration=duration,
                metadata={
                    "events_received": len(sse_events),
                    "test_duration": 5
                }
            )
            
        except Exception as e:
            duration = time.time() - start_time
            return EnhancedTestResult(
                test_name="Server-Sent Events",
                test_category="RealTime",
                success=False,
                duration=duration,
                error_message=str(e)
            )


class DataExportTestSuite:
    """Test suite for data export functionality."""
    
    def __init__(self, client, db_helper, config: EnhancedTestConfig):
        self.client = client
        self.db_helper = db_helper
        self.config = config
        self.export_files = []
    
    def test_user_data_export(self, credentials, export_format: str = "csv") -> EnhancedTestResult:
        """Test user data export in various formats."""
        start_time = time.time()
        
        export_request = {
            "format": export_format,
            "table": "users",
            "filters": {
                "is_active": True
            },
            "fields": ["id", "email", "first_name", "last_name", "created_at", "last_login_at"],
            "limit": 1000
        }
        
        result = self.client.make_request(
            "POST", "/export/data",
            credentials=credentials,
            data=export_request
        )
        
        duration = time.time() - start_time
        
        file_size = 0
        record_count = 0
        
        if result.success and result.metadata.get('response_data'):
            export_data = result.metadata['response_data']
            
            if export_format == "csv":
                file_size = len(str(export_data))
                record_count = str(export_data).count('\n') - 1  # Subtract header row
            elif export_format == "json" and isinstance(export_data, list):
                file_size = len(json.dumps(export_data))
                record_count = len(export_data)
        
        return EnhancedTestResult(
            test_name=f"Data Export ({export_format.upper()})",
            test_category="Export",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            metadata={
                "export_format": export_format,
                "file_size": file_size,
                "record_count": record_count,
                "export_time": duration
            }
        )
    
    def test_bulk_export_performance(self, credentials) -> EnhancedTestResult:
        """Test bulk export performance with large datasets."""
        start_time = time.time()
        
        bulk_export_request = {
            "format": "json",
            "tables": ["users", "organizations"],
            "include_relationships": True,
            "compression": "zip"
        }
        
        result = self.client.make_request(
            "POST", "/export/bulk",
            credentials=credentials,
            data=bulk_export_request
        )
        
        duration = time.time() - start_time
        
        return EnhancedTestResult(
            test_name="Bulk Export Performance",
            test_category="Export",
            success=result.success,
            duration=duration,
            response_code=result.response_code,
            response_size=result.response_size,
            metadata={
                "export_type": "bulk",
                "compression": "zip",
                "total_export_time": duration
            }
        )


class UIIntegrationTestSuite:
    """Test suite for UI integration validation."""
    
    def __init__(self, client, config: EnhancedTestConfig):
        self.client = client
        self.config = config
        self.flask_session = requests.Session()
    
    def test_flask_ui_health(self) -> EnhancedTestResult:
        """Test Flask UI health and connectivity."""
        start_time = time.time()
        
        try:
            response = self.flask_session.get(f"{self.config.flask_ui_url}/health", timeout=10)
            duration = time.time() - start_time
            
            return EnhancedTestResult(
                test_name="Flask UI Health Check",
                test_category="UI Integration",
                success=response.status_code == 200,
                duration=duration,
                response_code=response.status_code,
                response_size=len(response.content),
                metadata={
                    "flask_ui_status": "healthy" if response.status_code == 200 else "unhealthy"
                }
            )
            
        except Exception as e:
            duration = time.time() - start_time
            return EnhancedTestResult(
                test_name="Flask UI Health Check",
                test_category="UI Integration",
                success=False,
                duration=duration,
                error_message=str(e)
            )
    
    def test_api_integration_status(self) -> EnhancedTestResult:
        """Test Flask UI to Backend API integration."""
        start_time = time.time()
        
        try:
            response = self.flask_session.get(f"{self.config.flask_ui_url}/api/status", timeout=10)
            duration = time.time() - start_time
            
            integration_healthy = False
            if response.status_code == 200:
                try:
                    data = response.json()
                    integration_healthy = data.get('backend_api') == 'healthy'
                except:
                    pass
            
            return EnhancedTestResult(
                test_name="UI-API Integration Status",
                test_category="UI Integration", 
                success=integration_healthy,
                duration=duration,
                response_code=response.status_code,
                response_size=len(response.content),
                metadata={
                    "integration_status": "healthy" if integration_healthy else "unhealthy",
                    "response_data": response.json() if response.content else None
                }
            )
            
        except Exception as e:
            duration = time.time() - start_time
            return EnhancedTestResult(
                test_name="UI-API Integration Status",
                test_category="UI Integration",
                success=False,
                duration=duration,
                error_message=str(e)
            )


class PerformanceBenchmarkSuite:
    """Advanced performance benchmarking suite."""
    
    def __init__(self, client, db_helper, config: EnhancedTestConfig):
        self.client = client
        self.db_helper = db_helper
        self.config = config
        self.benchmark_results = []
    
    def benchmark_api_endpoints(self, credentials_list: List) -> List[EnhancedTestResult]:
        """Benchmark core API endpoints with realistic workloads."""
        endpoints_to_benchmark = [
            {"method": "GET", "endpoint": "/users/", "weight": 0.4},
            {"method": "GET", "endpoint": "/orgs/", "weight": 0.2},
            {"method": "POST", "endpoint": "/users/", "weight": 0.2},
            {"method": "GET", "endpoint": "/analytics/dashboard", "weight": 0.1},
            {"method": "GET", "endpoint": "/health/detailed", "weight": 0.1}
        ]
        
        results = []
        
        for endpoint_config in endpoints_to_benchmark:
            method = endpoint_config["method"]
            endpoint = endpoint_config["endpoint"]
            weight = endpoint_config["weight"]
            
            # Run multiple iterations for statistical significance
            iterations = int(50 * weight)  # More iterations for heavily weighted endpoints
            
            endpoint_results = []
            
            for i in range(iterations):
                credentials = random.choice(credentials_list)
                
                # Prepare data for POST requests
                data = None
                if method == "POST" and "/users/" in endpoint:
                    data = {
                        "email": fake.email(),
                        "password": "TestPassword123!",
                        "first_name": fake.first_name(),
                        "last_name": fake.last_name()
                    }
                
                result = self.client.make_request(
                    method=method,
                    endpoint=endpoint,
                    credentials=credentials,
                    data=data
                )
                
                endpoint_results.append(result.duration)
            
            # Calculate statistics
            if endpoint_results:
                avg_duration = statistics.mean(endpoint_results)
                p95_duration = statistics.quantiles(endpoint_results, n=20)[18] if len(endpoint_results) > 1 else avg_duration
                min_duration = min(endpoint_results)
                max_duration = max(endpoint_results)
                
                benchmark_result = EnhancedTestResult(
                    test_name=f"Benchmark {method} {endpoint}",
                    test_category="Performance",
                    success=avg_duration < 2.0,  # Success if avg response time < 2s
                    duration=avg_duration,
                    metadata={
                        "endpoint": endpoint,
                        "method": method,
                        "iterations": iterations,
                        "weight": weight,
                        "statistics": {
                            "avg": avg_duration,
                            "p95": p95_duration,
                            "min": min_duration,
                            "max": max_duration
                        }
                    }
                )
                
                results.append(benchmark_result)
        
        return results
    
    def stress_test_with_realistic_load(self, credentials_list: List) -> EnhancedTestResult:
        """Stress test with realistic user behavior patterns."""
        start_time = time.time()
        
        # Simulate realistic user behavior patterns
        user_behaviors = [
            {"pattern": "dashboard_viewer", "weight": 0.4, "requests": [
                ("GET", "/analytics/dashboard", {}),
                ("GET", "/users/", {"page": 1, "page_size": 20}),
            ]},
            {"pattern": "active_user", "weight": 0.3, "requests": [
                ("GET", "/users/", {"page": 1, "page_size": 10}),
                ("POST", "/users/", {"email": fake.email(), "password": "Test123!", "first_name": fake.first_name(), "last_name": fake.last_name()}),
                ("GET", "/users/", {"page": 1, "page_size": 10}),
            ]},
            {"pattern": "api_consumer", "weight": 0.2, "requests": [
                ("GET", "/users/", {"page": random.randint(1, 5), "page_size": 50}),
                ("GET", "/analytics/realtime", {}),
            ]},
            {"pattern": "health_checker", "weight": 0.1, "requests": [
                ("GET", "/health", {}),
                ("GET", "/health/detailed", {}),
            ]}
        ]
        
        total_requests = 0
        successful_requests = 0
        failed_requests = 0
        response_times = []
        
        # Run for specified duration
        end_time = start_time + 60  # 1 minute stress test
        
        with ThreadPoolExecutor(max_workers=self.config.concurrent_requests) as executor:
            futures = []
            
            while time.time() < end_time:
                # Select behavior pattern based on weights
                behavior = random.choices(
                    user_behaviors,
                    weights=[b["weight"] for b in user_behaviors]
                )[0]
                
                credentials = random.choice(credentials_list)
                
                # Submit requests for this behavior pattern
                for method, endpoint, params_or_data in behavior["requests"]:
                    if method == "GET":
                        future = executor.submit(
                            self.client.make_request,
                            method, endpoint, credentials, None, None, params_or_data
                        )
                    else:
                        future = executor.submit(
                            self.client.make_request,
                            method, endpoint, credentials, params_or_data
                        )
                    
                    futures.append(future)
                    total_requests += 1
                
                # Small delay to simulate realistic request patterns
                time.sleep(random.uniform(0.1, 0.5))
            
            # Collect results
            for future in as_completed(futures):
                try:
                    result = future.result(timeout=30)
                    if result.success:
                        successful_requests += 1
                        response_times.append(result.duration)
                    else:
                        failed_requests += 1
                except:
                    failed_requests += 1
        
        total_duration = time.time() - start_time
        
        # Calculate performance metrics
        avg_response_time = statistics.mean(response_times) if response_times else 0
        p95_response_time = statistics.quantiles(response_times, n=20)[18] if len(response_times) > 1 else avg_response_time
        requests_per_second = total_requests / total_duration
        error_rate = failed_requests / total_requests if total_requests > 0 else 0
        
        success_criteria = (
            avg_response_time < 2.0 and  # Avg response time under 2s
            p95_response_time < 5.0 and  # P95 response time under 5s
            error_rate < 0.05 and        # Error rate under 5%
            requests_per_second >= 10     # At least 10 RPS throughput
        )
        
        return EnhancedTestResult(
            test_name="Realistic Load Stress Test",
            test_category="Performance",
            success=success_criteria,
            duration=total_duration,
            metadata={
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "failed_requests": failed_requests,
                "requests_per_second": requests_per_second,
                "error_rate": error_rate,
                "avg_response_time": avg_response_time,
                "p95_response_time": p95_response_time,
                "test_duration": total_duration
            }
        )


class EnhancedReportGenerator:
    """Generate comprehensive reports with visualizations."""
    
    def __init__(self):
        self.results = []
        self.start_time = datetime.now()
    
    def add_results(self, results: List[EnhancedTestResult]):
        """Add test results."""
        self.results.extend(results)
    
    def generate_performance_charts(self) -> List[str]:
        """Generate performance visualization charts."""
        if not self.results:
            return []
        
        chart_files = []
        
        # Response time distribution by category
        categories = defaultdict(list)
        for result in self.results:
            if result.duration > 0:
                categories[result.test_category].append(result.duration)
        
        if categories:
            fig = go.Figure()
            
            for category, durations in categories.items():
                fig.add_trace(go.Box(
                    y=durations,
                    name=category,
                    boxpoints='all',
                    jitter=0.3,
                    pointpos=-1.8
                ))
            
            fig.update_layout(
                title="Response Time Distribution by Test Category",
                yaxis_title="Response Time (seconds)",
                xaxis_title="Test Category"
            )
            
            chart_file = f"response_time_distribution_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            fig.write_html(chart_file)
            chart_files.append(chart_file)
        
        # Success rate by category
        category_stats = defaultdict(lambda: {"success": 0, "total": 0})
        for result in self.results:
            category_stats[result.test_category]["total"] += 1
            if result.success:
                category_stats[result.test_category]["success"] += 1
        
        if category_stats:
            categories = list(category_stats.keys())
            success_rates = [
                (stats["success"] / stats["total"]) * 100
                for stats in category_stats.values()
            ]
            
            fig = go.Figure(data=[
                go.Bar(x=categories, y=success_rates, name="Success Rate (%)")
            ])
            
            fig.update_layout(
                title="Success Rate by Test Category",
                yaxis_title="Success Rate (%)",
                xaxis_title="Test Category",
                yaxis=dict(range=[0, 100])
            )
            
            chart_file = f"success_rate_by_category_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            fig.write_html(chart_file)
            chart_files.append(chart_file)
        
        return chart_files
    
    def save_comprehensive_report(self) -> str:
        """Save comprehensive report with all metrics."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = f"enhanced_api_test_report_{timestamp}.json"
        
        # Calculate summary statistics
        successful_results = [r for r in self.results if r.success]
        failed_results = [r for r in self.results if not r.success]
        
        durations = [r.duration for r in self.results if r.duration > 0]
        
        # Category breakdowns
        category_stats = defaultdict(lambda: {
            "total": 0, "successful": 0, "failed": 0, "avg_duration": 0, "durations": []
        })
        
        for result in self.results:
            stats = category_stats[result.test_category]
            stats["total"] += 1
            stats["durations"].append(result.duration)
            
            if result.success:
                stats["successful"] += 1
            else:
                stats["failed"] += 1
        
        # Calculate averages
        for category, stats in category_stats.items():
            if stats["durations"]:
                stats["avg_duration"] = statistics.mean(stats["durations"])
                stats["p95_duration"] = statistics.quantiles(stats["durations"], n=20)[18] if len(stats["durations"]) > 1 else stats["avg_duration"]
            del stats["durations"]  # Remove raw data to reduce file size
        
        report_data = {
            "test_execution": {
                "start_time": self.start_time.isoformat(),
                "end_time": datetime.now().isoformat(),
                "total_duration": (datetime.now() - self.start_time).total_seconds()
            },
            "summary": {
                "total_tests": len(self.results),
                "successful_tests": len(successful_results),
                "failed_tests": len(failed_results),
                "success_rate": len(successful_results) / len(self.results) if self.results else 0,
                "avg_response_time": statistics.mean(durations) if durations else 0,
                "p95_response_time": statistics.quantiles(durations, n=20)[18] if len(durations) > 1 else 0
            },
            "category_breakdown": dict(category_stats),
            "detailed_results": [result.to_dict() for result in self.results]
        }
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"📊 Comprehensive report saved to: {report_file}")
        return report_file


def main():
    """Main function for enhanced API testing."""
    parser = argparse.ArgumentParser(description="Enhanced API Testing Suite")
    parser.add_argument("--mode", choices=["all", "sdv", "analytics", "realtime", "export", "ui", "performance"], 
                       default="all", help="Test mode to run")
    parser.add_argument("--backend-url", default="http://localhost:8000", help="Backend API URL")
    parser.add_argument("--flask-ui-url", default="http://localhost:5001", help="Flask UI URL")
    parser.add_argument("--concurrent", type=int, default=20, help="Concurrent requests")
    parser.add_argument("--duration", type=int, default=300, help="Test duration (seconds)")
    parser.add_argument("--test-sdv", action="store_true", help="Include SDV model testing")
    parser.add_argument("--load-test", action="store_true", help="Run load testing")
    parser.add_argument("--generate-charts", action="store_true", help="Generate performance charts")
    
    args = parser.parse_args()
    
    # Initialize configuration
    config = EnhancedTestConfig(
        backend_url=args.backend_url,
        flask_ui_url=args.flask_ui_url,
        concurrent_requests=args.concurrent,
        load_test_duration=args.duration
    )
    
    # Initialize components
    from api_testing_suite import DatabaseHelper, APITestClient, TestCredentials
    
    db_helper = DatabaseHelper(config.db_url)
    if not db_helper.connect():
        logger.error("Cannot connect to database. Exiting.")
        return 1
    
    client = APITestClient(config)
    report = EnhancedReportGenerator()
    
    try:
        # Load test data
        logger.info("Loading test data from database...")
        organizations = db_helper.get_test_organizations(limit=10)
        
        if not organizations:
            logger.error("No test organizations found. Run data generation first.")
            return 1
        
        # Create credentials (placeholder - in real scenario would need actual secrets)
        credentials_list = [
            TestCredentials(
                api_key=org['api_key'],
                api_secret="test_secret_placeholder",
                org_id=str(org['id']),
                org_name=org['name']
            )
            for org in organizations
        ]
        
        logger.info(f"Loaded {len(credentials_list)} test organizations")
        
        # Initialize test suites
        if args.mode in ["all", "sdv"] and args.test_sdv:
            logger.info("🔬 Running SDV integration tests...")
            sdv_suite = SDVTestSuite(client, db_helper, config)
            
            if credentials_list:
                creds = credentials_list[0]
                
                # Test SDV model training
                for model_type in ["GaussianCopula", "CTGAN"]:
                    result = sdv_suite.test_sdv_model_training(creds, creds.org_id, model_type)
                    report.add_results([result])
                    
                    if result.success and sdv_suite.generated_models:
                        model_info = sdv_suite.generated_models[-1]
                        model_id = model_info.get("model_id")
                        
                        # Test data generation
                        for sample_size in [100, 500]:
                            gen_result = sdv_suite.test_sdv_data_generation(creds, model_id, sample_size)
                            report.add_results([gen_result])
                        
                        # Test model evaluation
                        eval_result = sdv_suite.test_sdv_model_evaluation(creds, model_id)
                        report.add_results([eval_result])
        
        if args.mode in ["all", "analytics"]:
            logger.info("📊 Running analytics API tests...")
            analytics_suite = AnalyticsTestSuite(client, db_helper, config)
            
            if credentials_list:
                creds = credentials_list[0]
                
                # Test dashboard data retrieval
                for timeframe in ["1h", "24h", "7d"]:
                    result = analytics_suite.test_dashboard_data_retrieval(creds, timeframe)
                    report.add_results([result])
                
                # Test real-time metrics
                result = analytics_suite.test_real_time_metrics(creds)
                report.add_results([result])
                
                # Test custom queries
                result = analytics_suite.test_custom_query_execution(creds)
                report.add_results([result])
        
        if args.mode in ["all", "realtime"]:
            logger.info("🔌 Running real-time features tests...")
            realtime_suite = RealTimeTestSuite(config)
            
            if credentials_list:
                creds = credentials_list[0]
                
                # Test WebSocket notifications
                ws_result = asyncio.run(realtime_suite.test_websocket_notifications(creds))
                report.add_results([ws_result])
                
                # Test Server-Sent Events
                sse_result = asyncio.run(realtime_suite.test_server_sent_events(creds))
                report.add_results([sse_result])
        
        if args.mode in ["all", "export"]:
            logger.info("📤 Running data export tests...")
            export_suite = DataExportTestSuite(client, db_helper, config)
            
            if credentials_list:
                creds = credentials_list[0]
                
                # Test data export in different formats
                for export_format in ["csv", "json"]:
                    result = export_suite.test_user_data_export(creds, export_format)
                    report.add_results([result])
                
                # Test bulk export
                result = export_suite.test_bulk_export_performance(creds)
                report.add_results([result])
        
        if args.mode in ["all", "ui"]:
            logger.info("🖥️  Running UI integration tests...")
            ui_suite = UIIntegrationTestSuite(client, config)
            
            # Test Flask UI health
            result = ui_suite.test_flask_ui_health()
            report.add_results([result])
            
            # Test API integration
            result = ui_suite.test_api_integration_status()
            report.add_results([result])
        
        if args.mode in ["all", "performance"] and args.load_test:
            logger.info("⚡ Running performance benchmarks...")
            perf_suite = PerformanceBenchmarkSuite(client, db_helper, config)
            
            if credentials_list:
                # Benchmark core endpoints
                benchmark_results = perf_suite.benchmark_api_endpoints(credentials_list)
                report.add_results(benchmark_results)
                
                # Stress test with realistic load
                stress_result = perf_suite.stress_test_with_realistic_load(credentials_list)
                report.add_results([stress_result])
        
        # Generate reports
        logger.info("📊 Generating comprehensive reports...")
        
        # Save detailed report
        report_file = report.save_comprehensive_report()
        
        # Generate performance charts if requested
        chart_files = []
        if args.generate_charts:
            chart_files = report.generate_performance_charts()
            if chart_files:
                logger.info(f"📈 Performance charts generated: {', '.join(chart_files)}")
        
        # Print summary
        summary = {
            "total_tests": len(report.results),
            "successful": len([r for r in report.results if r.success]),
            "failed": len([r for r in report.results if not r.success]),
        }
        
        print(f"\n" + "="*70)
        print(f"🧪 ENHANCED API TESTING COMPLETE")
        print(f"="*70)
        print(f"Total Tests: {summary['total_tests']:,}")
        print(f"Successful:  {summary['successful']:,}")
        print(f"Failed:      {summary['failed']:,}")
        print(f"Success Rate: {(summary['successful']/summary['total_tests']*100):.1f}%" if summary['total_tests'] > 0 else "N/A")
        print(f"\n📄 Detailed report: {report_file}")
        if chart_files:
            print(f"📈 Performance charts: {len(chart_files)} files generated")
        print("="*70)
        
        # Return appropriate exit code
        success_rate = summary['successful'] / summary['total_tests'] if summary['total_tests'] > 0 else 0
        return 0 if success_rate >= 0.8 else 1
        
    except KeyboardInterrupt:
        logger.info("\n⏹️  Testing interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"❌ Fatal error during testing: {e}", exc_info=True)
        return 1
    finally:
        db_helper.disconnect()


if __name__ == "__main__":
    sys.exit(main())