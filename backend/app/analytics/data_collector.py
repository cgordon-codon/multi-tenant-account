from typing import Dict, Any
import time
from datetime import datetime, timedelta
import redis
import psycopg2
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

Base = declarative_base()

class AnalyticsEvent(Base):
    """
    Model to track analytics events across the platform
    """
    __tablename__ = 'analytics_events'

    id = Column(Integer, primary_key=True)
    organization_id = Column(String, index=True)
    event_type = Column(String, index=True)
    event_details = Column(String)
    quality_score = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)

class DataCollector:
    """
    Comprehensive data collection engine for multi-tenant analytics
    
    Key Responsibilities:
    - Collect usage metrics
    - Track data generation events
    - Monitor system performance
    - Store analytics events
    """
    
    def __init__(self, postgres_uri: str, redis_uri: str):
        """
        Initialize data collection with database connections
        
        Args:
            postgres_uri (str): PostgreSQL database connection string
            redis_uri (str): Redis connection string
        """
        # PostgreSQL Engine
        self.pg_engine = create_engine(postgres_uri)
        Base.metadata.create_all(self.pg_engine)
        self.SessionLocal = sessionmaker(bind=self.pg_engine)
        
        # Redis Connection for real-time caching
        self.redis_client = redis.from_url(redis_uri)
    
    def log_event(self, 
                  organization_id: str, 
                  event_type: str, 
                  event_details: str = '', 
                  quality_score: float = None) -> None:
        """
        Log an analytics event to the database
        
        Args:
            organization_id (str): Tenant organization ID
            event_type (str): Type of event (e.g., 'data_generation', 'api_call')
            event_details (str, optional): Additional event context
            quality_score (float, optional): Quality metric for the event
        """
        session = self.SessionLocal()
        try:
            event = AnalyticsEvent(
                organization_id=organization_id,
                event_type=event_type,
                event_details=event_details,
                quality_score=quality_score
            )
            session.add(event)
            session.commit()
            
            # Cache recent events in Redis for real-time dashboards
            redis_key = f"org:{organization_id}:events:{event_type}"
            self.redis_client.lpush(redis_key, str(event))
            self.redis_client.ltrim(redis_key, 0, 99)  # Keep last 100 events
        except Exception as e:
            session.rollback()
            print(f"Error logging event: {e}")
        finally:
            session.close()
    
    def get_organization_metrics(self, organization_id: str, days: int = 30) -> Dict[str, Any]:
        """
        Retrieve comprehensive analytics for an organization
        
        Args:
            organization_id (str): Tenant organization ID
            days (int, optional): Number of days to retrieve metrics for
        
        Returns:
            Dict containing aggregated metrics
        """
        session = self.SessionLocal()
        try:
            # Time window for metrics
            time_window = datetime.utcnow() - timedelta(days=days)
            
            # Aggregate metrics
            metrics = {
                'total_events': session.query(AnalyticsEvent)
                    .filter(AnalyticsEvent.organization_id == organization_id, 
                            AnalyticsEvent.timestamp >= time_window)
                    .count(),
                'avg_quality_score': session.query(AnalyticsEvent)
                    .filter(AnalyticsEvent.organization_id == organization_id, 
                            AnalyticsEvent.timestamp >= time_window)
                    .filter(AnalyticsEvent.quality_score is not None)
                    .value(func.avg(AnalyticsEvent.quality_score)),
                # Add more aggregations as needed
            }
            
            return metrics
        except Exception as e:
            print(f"Error retrieving organization metrics: {e}")
            return {}
        finally:
            session.close()