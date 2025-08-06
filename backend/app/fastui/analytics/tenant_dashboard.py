from typing import Dict, List, Any
from fastui import FastUI, AnyComponent
from fastui import components as c
from fastui.components.charts import ChartJSComponent

class TenantAnalyticsDashboard:
    """
    Comprehensive tenant analytics dashboard
    
    Provides insights specific to an organization's data generation
    """
    
    @staticmethod
    def render_overview(organization_analytics: Dict[str, Any]) -> List[AnyComponent]:
        """
        Render organization-specific overview dashboard
        
        Args:
            organization_analytics (Dict): Comprehensive organization analytics
        
        Returns:
            List of FastUI components for dashboard
        """
        return [
            c.PageSection(title="Data Generation Overview", components=[
                c.Grid(columns=3, components=[
                    # Total Generation Events Card
                    c.Card(
                        title="Total Generation Events",
                        content=str(organization_analytics.get('total_events', 0))
                    ),
                    # Average Quality Score Card
                    c.Card(
                        title="Avg Quality Score",
                        content=f"{organization_analytics.get('avg_quality_score', 0):.2f}"
                    ),
                    # API Usage Card
                    c.Card(
                        title="API Calls",
                        content=str(organization_analytics.get('api_calls', 0))
                    )
                ])
            ]),
            
            c.PageSection(title="Generation Trends", components=[
                # Time Series Chart for Generation Events
                ChartJSComponent(
                    type='line',
                    data={
                        'labels': [event['day'] for event in organization_analytics.get('time_series', [])],
                        'datasets': [{
                            'label': 'Daily Generation Events',
                            'data': [event['event_count'] for event in organization_analytics.get('time_series', [])],
                            'borderColor': 'rgb(75, 192, 192)',
                            'tension': 0.1
                        }]
                    },
                    options={
                        'responsive': True,
                        'title': {
                            'display': True,
                            'text': 'Data Generation Trends'
                        }
                    }
                )
            ]),
            
            c.PageSection(title="Quality Metrics", components=[
                # Quality Score Distribution
                ChartJSComponent(
                    type='pie',
                    data={
                        'labels': ['Low Quality', 'Medium Quality', 'High Quality'],
                        'datasets': [{
                            'data': [
                                organization_analytics.get('quality_scores', {}).get('low', 0),
                                organization_analytics.get('quality_scores', {}).get('medium', 0),
                                organization_analytics.get('quality_scores', {}).get('high', 0)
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
                            'text': 'Data Quality Distribution'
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
                        for anomaly in organization_analytics.get('anomalies', [])
                    ]
                )
            ]),
            
            c.PageSection(title="Export Statistics", components=[
                # Export Table
                c.Table(
                    columns=[
                        {'header': 'Export Type', 'key': 'type'},
                        {'header': 'Total Exports', 'key': 'count'},
                        {'header': 'Last Export', 'key': 'last_export'}
                    ],
                    data=organization_analytics.get('export_stats', [])
                )
            ])
        ]
    
    @staticmethod
    def render_real_time_streaming(streaming_data: Dict[str, Any]) -> List[AnyComponent]:
        """
        Render real-time streaming dashboard components
        
        Args:
            streaming_data (Dict): Real-time generation and processing data
        
        Returns:
            List of FastUI components for real-time dashboard
        """
        return [
            c.PageSection(title="Real-Time Generation", components=[
                # Current Generation Status
                c.Card(
                    title="Current Generation Status",
                    content=streaming_data.get('current_status', 'Idle')
                ),
                
                # Live Performance Chart
                ChartJSComponent(
                    type='line',
                    data={
                        'labels': streaming_data.get('timestamps', []),
                        'datasets': [{
                            'label': 'Real-Time Events',
                            'data': streaming_data.get('event_counts', []),
                            'borderColor': 'rgb(255, 99, 132)',
                            'tension': 0.4
                        }]
                    },
                    options={
                        'responsive': True,
                        'animation': {'duration': 1000},
                        'title': {
                            'display': True,
                            'text': 'Live Event Generation'
                        }
                    }
                )
            ])
        ]