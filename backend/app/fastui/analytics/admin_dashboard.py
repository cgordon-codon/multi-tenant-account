from typing import Dict, List, Any
from fastui import FastUI, AnyComponent
from fastui import components as c
from fastui.components.charts import ChartJSComponent

class AdminAnalyticsDashboard:
    """
    Comprehensive admin analytics dashboard for multi-tenant platform
    
    Provides visualization and insights for system-wide metrics
    """
    
    @staticmethod
    def render_system_overview(analytics_data: Dict[str, Any]) -> List[AnyComponent]:
        """
        Render system-wide overview components
        
        Args:
            analytics_data (Dict): Comprehensive system analytics data
        
        Returns:
            List of FastUI components for dashboard
        """
        return [
            c.PageSection(title="System Overview", components=[
                c.Grid(columns=3, components=[
                    # Total Organizations Card
                    c.Card(
                        title="Total Organizations",
                        content=str(analytics_data.get('total_organizations', 0))
                    ),
                    # Active Users Card
                    c.Card(
                        title="Active Users",
                        content=str(analytics_data.get('active_users', 0))
                    ),
                    # Total Data Generation Events Card
                    c.Card(
                        title="Total Generation Events",
                        content=str(analytics_data.get('total_events', 0))
                    )
                ])
            ]),
            
            c.PageSection(title="Performance Metrics", components=[
                # Time Series Chart for System-wide Events
                ChartJSComponent(
                    type='line',
                    data={
                        'labels': [event['day'] for event in analytics_data.get('time_series', [])],
                        'datasets': [{
                            'label': 'Daily Events',
                            'data': [event['event_count'] for event in analytics_data.get('time_series', [])],
                            'borderColor': 'rgb(75, 192, 192)',
                            'tension': 0.1
                        }]
                    },
                    options={
                        'responsive': True,
                        'title': {
                            'display': True,
                            'text': 'System-wide Event Trends'
                        }
                    }
                )
            ]),
            
            c.PageSection(title="Quality Metrics", components=[
                # Quality Score Distribution
                ChartJSComponent(
                    type='bar',
                    data={
                        'labels': ['Low', 'Medium', 'High'],
                        'datasets': [{
                            'label': 'Quality Score Distribution',
                            'data': [
                                analytics_data.get('quality_scores', {}).get('low', 0),
                                analytics_data.get('quality_scores', {}).get('medium', 0),
                                analytics_data.get('quality_scores', {}).get('high', 0)
                            ],
                            'backgroundColor': [
                                'rgba(255, 99, 132, 0.5)',
                                'rgba(255, 206, 86, 0.5)',
                                'rgba(75, 192, 192, 0.5)'
                            ]
                        }]
                    },
                    options={
                        'responsive': True,
                        'title': {
                            'display': True,
                            'text': 'Data Quality Score Distribution'
                        }
                    }
                )
            ]),
            
            c.PageSection(title="Anomaly Detection", components=[
                # Anomalies Table
                c.Table(
                    columns=[
                        {'header': 'Date', 'key': 'date'},
                        {'header': 'Event Count', 'key': 'event_count'},
                        {'header': 'Deviation', 'key': 'deviation'}
                    ],
                    data=[
                        {
                            'date': anomaly['day'],
                            'event_count': anomaly['event_count'],
                            'deviation': f"{anomaly['deviation']:.2f}"
                        } 
                        for anomaly in analytics_data.get('anomalies', [])
                    ]
                )
            ])
        ]
    
    @staticmethod
    def render_organization_comparison(comparative_data: Dict[str, Any]) -> List[AnyComponent]:
        """
        Render organization comparative analytics
        
        Args:
            comparative_data (Dict): Comparative analytics across organizations
        
        Returns:
            List of FastUI components for dashboard
        """
        return [
            c.PageSection(title="Organization Comparison", components=[
                # Comparative Bar Chart
                ChartJSComponent(
                    type='bar',
                    data={
                        'labels': list(comparative_data.keys()),
                        'datasets': [
                            {
                                'label': 'Total Events',
                                'data': [org['total_events'] for org in comparative_data.values()],
                                'backgroundColor': 'rgba(54, 162, 235, 0.5)'
                            },
                            {
                                'label': 'Avg Quality Score',
                                'data': [org['avg_quality'] for org in comparative_data.values()],
                                'backgroundColor': 'rgba(255, 206, 86, 0.5)'
                            }
                        ]
                    },
                    options={
                        'responsive': True,
                        'title': {
                            'display': True,
                            'text': 'Organization Performance Comparison'
                        }
                    }
                )
            ])
        ]