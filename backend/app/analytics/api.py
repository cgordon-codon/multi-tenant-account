from fastapi import APIRouter, Depends, HTTPException
from typing import List, Dict, Any
from .data_collector import DataCollector
from .aggregator import AnalyticsAggregator
from .models import AnalyticsModel

analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])

def get_data_collector():
    """Dependency to get DataCollector instance"""
    # In a real implementation, use proper dependency injection
    return DataCollector(
        postgres_uri=config.POSTGRES_URI, 
        redis_uri=config.REDIS_URI
    )

def get_analytics_aggregator():
    """Dependency to get AnalyticsAggregator instance"""
    # In a real implementation, use proper dependency injection
    return AnalyticsAggregator(postgres_uri=config.POSTGRES_URI)

@analytics_router.get("/organization/{organization_id}/overview")
async def get_organization_overview(
    organization_id: str,
    data_collector: DataCollector = Depends(get_data_collector),
    analytics_aggregator: AnalyticsAggregator = Depends(get_analytics_aggregator)
) -> AnalyticsModel:
    """
    Get comprehensive analytics overview for an organization
    
    Args:
        organization_id (str): Tenant organization ID
    
    Returns:
        AnalyticsModel with comprehensive metrics
    """
    try:
        # Create analytics model from aggregator
        analytics_model = AnalyticsModel.from_aggregator(
            analytics_aggregator, 
            organization_id
        )
        return analytics_model
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analytics retrieval error: {e}")

@analytics_router.get("/organization/{organization_id}/time-series")
async def get_time_series_analytics(
    organization_id: str,
    event_type: str = None,
    days: int = 30,
    analytics_aggregator: AnalyticsAggregator = Depends(get_analytics_aggregator)
) -> List[Dict[str, Any]]:
    """
    Retrieve time-series analytics for an organization
    
    Args:
        organization_id (str): Tenant organization ID
        event_type (str, optional): Specific event type to analyze
        days (int, optional): Number of days to retrieve
    
    Returns:
        List of time-series data points
    """
    try:
        time_series_data = analytics_aggregator.time_series_analysis(
            organization_id, 
            event_type, 
            days
        )
        return time_series_data.to_dict(orient='records')
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Time-series retrieval error: {e}")

@analytics_router.get("/comparative")
async def get_comparative_analytics(
    organization_ids: List[str],
    event_type: str = None,
    analytics_aggregator: AnalyticsAggregator = Depends(get_analytics_aggregator)
) -> Dict[str, Any]:
    """
    Perform comparative analytics across organizations
    
    Args:
        organization_ids (List[str]): List of organization IDs to compare
        event_type (str, optional): Specific event type to compare
    
    Returns:
        Comparative analytics dictionary
    """
    try:
        comparative_metrics = analytics_aggregator.comparative_analysis(
            organization_ids, 
            event_type
        )
        return comparative_metrics
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparative analytics error: {e}")

@analytics_router.get("/organization/{organization_id}/anomalies")
async def get_anomalies(
    organization_id: str,
    event_type: str = None,
    days: int = 30,
    analytics_aggregator: AnalyticsAggregator = Depends(get_analytics_aggregator)
) -> Dict[str, Any]:
    """
    Detect and retrieve anomalies in organization's analytics data
    
    Args:
        organization_id (str): Tenant organization ID
        event_type (str, optional): Specific event type to analyze
        days (int, optional): Number of days to analyze
    
    Returns:
        Dictionary of detected anomalies
    """
    try:
        anomalies = analytics_aggregator.anomaly_detection(
            organization_id, 
            event_type, 
            days
        )
        return anomalies
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Anomaly detection error: {e}")

# Ensure the router is added to the main FastAPI application in the app initialization