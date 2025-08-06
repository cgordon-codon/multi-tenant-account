from typing import Dict, List, Any
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from .data_collector import AnalyticsEvent

class AnalyticsAggregator:
    """
    Advanced data aggregation and analysis engine
    
    Key Capabilities:
    - Time-series analysis
    - Performance benchmarking
    - Trend detection
    - Comparative analytics
    """
    
    def __init__(self, postgres_uri: str):
        """
        Initialize aggregator with database connection
        
        Args:
            postgres_uri (str): PostgreSQL database connection string
        """
        self.engine = create_engine(postgres_uri)
        self.SessionLocal = sessionmaker(bind=self.engine)
    
    def time_series_analysis(self, 
                              organization_id: str, 
                              event_type: str = None, 
                              days: int = 30) -> pd.DataFrame:
        """
        Generate time-series analytics for an organization
        
        Args:
            organization_id (str): Tenant organization ID
            event_type (str, optional): Specific event type to analyze
            days (int, optional): Number of days to analyze
        
        Returns:
            Pandas DataFrame with time-series data
        """
        session = self.SessionLocal()
        try:
            query = session.query(
                func.date_trunc('day', AnalyticsEvent.timestamp).label('day'),
                func.count(AnalyticsEvent.id).label('event_count'),
                func.avg(AnalyticsEvent.quality_score).label('avg_quality')
            ).filter(
                AnalyticsEvent.organization_id == organization_id
            )
            
            if event_type:
                query = query.filter(AnalyticsEvent.event_type == event_type)
            
            results = query.group_by('day').order_by('day').all()
            
            # Convert to pandas DataFrame
            df = pd.DataFrame(results, columns=['day', 'event_count', 'avg_quality'])
            return df
        
        finally:
            session.close()
    
    def comparative_analysis(self, 
                              organization_ids: List[str], 
                              event_type: str = None) -> Dict[str, Any]:
        """
        Perform comparative analytics across organizations
        
        Args:
            organization_ids (List[str]): List of organization IDs to compare
            event_type (str, optional): Specific event type to compare
        
        Returns:
            Dictionary of comparative metrics
        """
        session = self.SessionLocal()
        try:
            comparative_metrics = {}
            
            for org_id in organization_ids:
                query = session.query(
                    func.count(AnalyticsEvent.id).label('total_events'),
                    func.avg(AnalyticsEvent.quality_score).label('avg_quality')
                ).filter(AnalyticsEvent.organization_id == org_id)
                
                if event_type:
                    query = query.filter(AnalyticsEvent.event_type == event_type)
                
                result = query.one()
                
                comparative_metrics[org_id] = {
                    'total_events': result.total_events,
                    'avg_quality': result.avg_quality
                }
            
            return comparative_metrics
        
        finally:
            session.close()
    
    def anomaly_detection(self, 
                           organization_id: str, 
                           event_type: str = None, 
                           days: int = 30) -> Dict[str, Any]:
        """
        Detect anomalies in organization's analytics data
        
        Args:
            organization_id (str): Tenant organization ID
            event_type (str, optional): Specific event type to analyze
            days (int, optional): Number of days to analyze
        
        Returns:
            Dictionary of detected anomalies
        """
        ts_data = self.time_series_analysis(organization_id, event_type, days)
        
        # Calculate moving average and standard deviation
        ts_data['moving_avg'] = ts_data['event_count'].rolling(window=7).mean()
        ts_data['moving_std'] = ts_data['event_count'].rolling(window=7).std()
        
        # Identify anomalies (events beyond 2 standard deviations)
        ts_data['anomaly'] = np.abs(ts_data['event_count'] - ts_data['moving_avg']) > (2 * ts_data['moving_std'])
        
        anomalies = ts_data[ts_data['anomaly']]
        
        return {
            'anomalies': anomalies.to_dict(orient='records'),
            'total_anomalies': len(anomalies)
        }