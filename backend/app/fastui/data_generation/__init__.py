"""
Data generation module for FastUI application.

This module provides real-time data generation interfaces including:
- Interactive data generation forms
- Real-time progress tracking via WebSockets
- Quality assessment and reporting
- Integration with enhanced SDV data generator
"""

from .routes import data_gen_router
from .websockets import websocket_router
from .components import DataGenerationComponents
from .models import *

__all__ = ["data_gen_router", "websocket_router", "DataGenerationComponents"]