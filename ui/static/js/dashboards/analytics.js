// Advanced Analytics Dashboard Visualizations
import Chart from 'chart.js/auto';

class AnalyticsDashboard {
    constructor() {
        this.charts = {};
    }

    // Organization Growth Trends
    initOrganizationGrowthChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.orgGrowth = new Chart(ctx, {
            type: 'line',
            data: {
                labels: data.months,
                datasets: [{
                    label: 'New Organizations',
                    data: data.newOrgs,
                    borderColor: '#007bff',
                    fill: false
                }, {
                    label: 'Total Organizations',
                    data: data.totalOrgs,
                    borderColor: '#28a745',
                    fill: false
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Organization Growth Trends'
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }

    // User Activity Heatmap
    initUserActivityHeatmap(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.userActivity = new Chart(ctx, {
            type: 'heatmap',
            data: {
                datasets: [{
                    label: 'User Activity',
                    data: data.activityData,
                    backgroundColor: (context) => {
                        const value = context.dataset.data[context.dataIndex].v;
                        const alpha = value / 100;
                        return `rgba(54, 162, 235, ${alpha})`;
                    }
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'User Activity Heatmap'
                }
            }
        });
    }

    // Geographic Distribution
    initGeographicDistributionChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.geoDistribution = new Chart(ctx, {
            type: 'bubble',
            data: {
                datasets: [{
                    label: 'Organizations by Location',
                    data: data.locations,
                    backgroundColor: 'rgba(75, 192, 192, 0.6)'
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Geographic Distribution of Organizations'
                },
                scales: {
                    x: { display: false },
                    y: { display: false }
                }
            }
        });
    }

    // Performance Metrics
    initPerformanceMetricsChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.performanceMetrics = new Chart(ctx, {
            type: 'radar',
            data: {
                labels: ['API Response Time', 'Data Generation', 'Synthesis Speed', 'Query Performance', 'Resource Utilization'],
                datasets: [{
                    label: 'System Performance',
                    data: data.metrics,
                    backgroundColor: 'rgba(255, 99, 132, 0.2)',
                    borderColor: 'rgb(255, 99, 132)',
                    pointBackgroundColor: 'rgb(255, 99, 132)'
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'System Performance Metrics'
                }
            }
        });
    }

    // Multi-tenant Usage Comparison
    initMultitenantUsageChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.multitenantUsage = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: data.organizations,
                datasets: [{
                    label: 'API Calls',
                    data: data.apiCalls,
                    backgroundColor: '#36A2EB'
                }, {
                    label: 'Data Generation Volume',
                    data: data.generationVolume,
                    backgroundColor: '#4BC0C0'
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Multi-tenant Usage Comparison'
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }
}

export default new AnalyticsDashboard();