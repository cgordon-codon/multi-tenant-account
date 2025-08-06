"""
Comprehensive Data Validation and Pipeline Integrity Testing Framework

This package provides comprehensive testing for the multi-tenant SaaS platform,
validating the entire data pipeline from generation through APIs to UI visualization.

Test Modules:
- test_database_integrity.py: Database validation, RLS compliance, multi-tenant isolation
- test_api_validation.py: API endpoint testing with auth, performance, isolation
- test_sdv_pipeline.py: SDV pipeline validation with data quality metrics
- test_ui_integration.py: UI integration testing with real-time features
- test_load_testing.py: Load testing and scalability validation
- test_framework_runner.py: Main test runner with comprehensive reporting

Usage:
    # Run all validation tests
    python -m tests.validation.test_framework_runner
    
    # Run specific test suites
    python -m tests.validation.test_framework_runner --suites database_integrity api_validation
    
    # Run in CI mode
    python -m tests.validation.test_framework_runner --ci
    
    # Run individual test modules
    pytest tests/validation/test_database_integrity.py -v
    pytest tests/validation/test_api_validation.py -m api
    pytest tests/validation/test_sdv_pipeline.py -m sdv
    pytest tests/validation/test_ui_integration.py --run-browser
    pytest tests/validation/test_load_testing.py -m performance
"""

__version__ = "1.0.0"
__author__ = "Multi-Tenant SaaS Validation Framework"

# Test suite metadata
TEST_SUITES = {
    "database_integrity": {
        "description": "Database integrity validation with RLS compliance",
        "critical": True,
        "estimated_duration": "15-30 minutes",
        "markers": ["database", "integration", "rls"]
    },
    "api_validation": {
        "description": "API endpoint testing with authentication and isolation",
        "critical": True, 
        "estimated_duration": "20-40 minutes",
        "markers": ["api", "integration", "auth", "performance"]
    },
    "sdv_pipeline": {
        "description": "SDV pipeline validation with data quality metrics",
        "critical": False,
        "estimated_duration": "30-60 minutes",
        "markers": ["sdv", "integration"]
    },
    "ui_integration": {
        "description": "UI integration testing with real-time features",
        "critical": False,
        "estimated_duration": "20-40 minutes",
        "markers": ["browser", "ui", "integration"]
    },
    "load_testing": {
        "description": "Load testing and scalability validation",
        "critical": False,
        "estimated_duration": "30-60 minutes",
        "markers": ["performance", "load", "slow"]
    }
}

# Quality thresholds
QUALITY_THRESHOLDS = {
    "min_test_coverage": 80,
    "min_success_rate": 85,
    "max_avg_response_time": 2.0,
    "min_data_quality_score": 85,
    "max_test_duration": 7200  # 2 hours
}

# Performance benchmarks
PERFORMANCE_BENCHMARKS = {
    "database_operations": {
        "max_query_time": 0.1,  # 100ms
        "max_transaction_time": 1.0,  # 1 second
        "concurrent_connections": 100
    },
    "api_endpoints": {
        "max_response_time": 1.0,  # 1 second
        "min_success_rate": 0.95,
        "max_p95_response_time": 2.0
    },
    "ui_interactions": {
        "max_page_load_time": 3.0,  # 3 seconds
        "max_interaction_time": 0.5,  # 500ms
        "min_accessibility_score": 0.9
    },
    "load_testing": {
        "max_concurrent_users": 500,
        "min_requests_per_second": 100,
        "max_error_rate": 0.05  # 5%
    }
}


def get_test_suite_info(suite_name: str = None):
    """Get information about test suites."""
    if suite_name:
        return TEST_SUITES.get(suite_name)
    return TEST_SUITES


def get_quality_thresholds():
    """Get quality thresholds for validation."""
    return QUALITY_THRESHOLDS


def get_performance_benchmarks():
    """Get performance benchmarks for validation."""
    return PERFORMANCE_BENCHMARKS