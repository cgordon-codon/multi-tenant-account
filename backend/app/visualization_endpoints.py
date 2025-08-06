from fastapi import APIRouter, HTTPException
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from faker import Faker

visualization_bp = APIRouter()
fake = Faker()

def generate_mock_data():
    """Generate comprehensive mock data for visualizations."""
    current_date = datetime.now()
    months = [(current_date - timedelta(days=30*i)).strftime('%b') for i in range(12)][::-1]
    
    data = {
        'organization_growth': {
            'months': months,
            'newOrgs': np.random.randint(10, 100, 12).tolist(),
            'totalOrgs': np.cumsum(np.random.randint(10, 100, 12)).tolist()
        },
        'user_activity': {
            'activityData': [
                {'x': fake.city(), 'y': fake.random_int(min=1, max=12), 'v': fake.random_int(min=10, max=100)}
                for _ in range(50)
            ]
        },
        'geographic_distribution': {
            'locations': [
                {'x': float(fake.longitude()), 'y': float(fake.latitude()), 'r': fake.random_int(min=5, max=50)}
                for _ in range(30)
            ]
        },
        'performance_metrics': {
            'metrics': [
                fake.random_int(min=50, max=100),  # API Response Time
                fake.random_int(min=50, max=100),  # Data Generation
                fake.random_int(min=50, max=100),  # Synthesis Speed
                fake.random_int(min=50, max=100),  # Query Performance
                fake.random_int(min=50, max=100)   # Resource Utilization
            ]
        },
        'multitenant_usage': {
            'organizations': [fake.company() for _ in range(10)],
            'apiCalls': np.random.randint(100, 1000, 10).tolist(),
            'generationVolume': np.random.randint(50, 500, 10).tolist()
        },
        'sdv_data_comparison': {
            'originalData': [
                fake.random_int(min=70, max=100),  # Statistical Similarity
                fake.random_int(min=70, max=100),  # Privacy Preservation
                fake.random_int(min=70, max=100),  # Distribution Accuracy
                fake.random_int(min=70, max=100)   # Correlation Preservation
            ],
            'syntheticData': [
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90)
            ]
        },
        'privacy_preservation': {
            'privacyMetrics': [
                fake.random_int(min=50, max=100),  # K-Anonymity
                fake.random_int(min=50, max=100),  # Differential Privacy
                fake.random_int(min=50, max=100),  # Data Utility
                fake.random_int(min=50, max=100),  # Information Loss
                fake.random_int(min=50, max=100)   # Re-identification Risk
            ]
        },
        'correlation_matrix': {
            'correlationData': [
                {'x': i, 'y': j, 'v': np.random.uniform(-1, 1)}
                for i in range(5) for j in range(5)
            ]
        },
        'data_quality_scorecard': {
            'originalDataQuality': [
                fake.random_int(min=70, max=100),  # Completeness
                fake.random_int(min=70, max=100),  # Consistency
                fake.random_int(min=70, max=100),  # Accuracy
                fake.random_int(min=70, max=100),  # Timeliness
                fake.random_int(min=70, max=100)   # Uniqueness
            ],
            'syntheticDataQuality': [
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90),
                fake.random_int(min=60, max=90)
            ]
        }
    }
    return data

@visualization_bp.get("/analytics/dashboard")
async def get_dashboard_analytics():
    """Retrieve comprehensive analytics dashboard data."""
    mock_data = generate_mock_data()
    return {
        "org_growth": mock_data['organization_growth'],
        "user_activity": mock_data['user_activity'],
        "geographic_distribution": mock_data['geographic_distribution'],
        "performance_metrics": mock_data['performance_metrics'],
        "multitenant_usage": mock_data['multitenant_usage']
    }

@visualization_bp.get("/sdv/data_quality")
async def get_sdv_data_quality():
    """Retrieve Synthetic Data Validation quality metrics."""
    mock_data = generate_mock_data()
    return {
        "data_comparison": mock_data['sdv_data_comparison'],
        "privacy_preservation": mock_data['privacy_preservation'],
        "correlation_matrix": mock_data['correlation_matrix'],
        "data_quality_scorecard": mock_data['data_quality_scorecard']
    }

@visualization_bp.get("/performance/real_time")
async def get_real_time_performance():
    """Retrieve real-time system performance metrics."""
    # This could be expanded to use WebSocket or Server-Sent Events for live updates
    return {
        "api_requests_per_minute": fake.random_int(min=10, max=200),
        "current_active_synthesizers": fake.random_int(min=1, max=10),
        "system_load_percentage": fake.random_int(min=10, max=90),
        "data_generation_progress": fake.random_int(min=0, max=100)
    }