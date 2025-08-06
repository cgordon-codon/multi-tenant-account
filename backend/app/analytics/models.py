from dataclasses import dataclass
from typing import Dict, List, Optional
from datetime import datetime

@dataclass
class AnalyticsModel:
    """
    Comprehensive analytics data model for multi-tenant platform
    
    Provides structured representation of various analytics metrics
    """
    
    organization_id: str
    total_events: int
    avg_quality_score: float
    event_types: Dict[str, int]
    time_series: List[Dict[str, Any]]
    anomalies: Optional[List[Dict[str, Any]]] = None
    last_updated: datetime = datetime.utcnow()
    
    @classmethod
    def from_aggregator(cls, aggregator, organization_id: str):
        """
        Factory method to create AnalyticsModel from AnalyticsAggregator
        
        Args:
            aggregator (AnalyticsAggregator): Analytics aggregation engine
            organization_id (str): Tenant organization ID
        
        Returns:
            AnalyticsModel instance
        """
        # Time series analysis
        time_series_data = aggregator.time_series_analysis(organization_id)
        
        # Anomaly detection
        anomalies = aggregator.anomaly_detection(organization_id)
        
        # Event type breakdown
        event_types = {}  # You would implement this in the actual aggregator
        
        return cls(
            organization_id=organization_id,
            total_events=time_series_data['event_count'].sum(),
            avg_quality_score=time_series_data['avg_quality'].mean(),
            event_types=event_types,
            time_series=time_series_data.to_dict(orient='records'),
            anomalies=anomalies.get('anomalies', [])
        )