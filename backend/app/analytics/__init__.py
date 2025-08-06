"""
Analytics Module for Multi-Tenant SaaS Platform

This module provides comprehensive analytics capabilities, including:
- Data collection and aggregation
- Performance tracking
- Usage metrics
- Quality assessment
"""

from .data_collector import DataCollector
from .aggregator import AnalyticsAggregator
from .models import AnalyticsModel

__all__ = [
    'DataCollector',
    'AnalyticsAggregator',
    'AnalyticsModel'
]