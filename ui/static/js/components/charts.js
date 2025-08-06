// SDV Visualization Charts Configuration
import Chart from 'chart.js/auto';
import { WebSocketClient } from './websocket.js';

class SDVChartManager {
    constructor() {
        this.charts = {};
        this.websocketClient = new WebSocketClient();
    }

    // Generate progress bar for data generation
    initGenerationProgressChart(elementId) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.generationProgress = new Chart(ctx, {
            type: 'gauge',
            data: {
                labels: ['Progress'],
                datasets: [{
                    data: [0, 100],
                    backgroundColor: ['#36A2EB', '#E0E0E0'],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Data Generation Progress'
                },
                plugins: {
                    tooltip: {
                        enabled: false
                    }
                }
            }
        });

        // WebSocket listener for progress updates
        this.websocketClient.on('sdv_generation_progress', (progress) => {
            this.updateGenerationProgressChart(progress);
        });
    }

    updateGenerationProgressChart(progress) {
        if (this.charts.generationProgress) {
            this.charts.generationProgress.data.datasets[0].data = [progress, 100 - progress];
            this.charts.generationProgress.update();
        }
    }

    // Synthesizer Performance Comparison
    initSynthesizerComparisonChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.synthesizerComparison = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['CTGAN', 'TVAE', 'GaussianCopula'],
                datasets: [
                    {
                        label: 'Generation Time (ms)',
                        data: data.generationTime,
                        backgroundColor: '#36A2EB'
                    },
                    {
                        label: 'Quality Score',
                        data: data.qualityScores,
                        backgroundColor: '#4BC0C0'
                    }
                ]
            },
            options: {
                responsive: true,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                },
                plugins: {
                    title: {
                        display: true,
                        text: 'Synthesizer Performance Comparison'
                    }
                }
            }
        });
    }

    // Data Distribution Heatmap
    initDataDistributionHeatmap(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.dataDistribution = new Chart(ctx, {
            type: 'heatmap',
            data: {
                datasets: [{
                    label: 'Data Distribution',
                    data: data.heatmapData,
                    backgroundColor: (context) => {
                        const value = context.dataset.data[context.dataIndex].v;
                        const alpha = value / 100;
                        return `rgba(54, 162, 235, ${alpha})`;
                    }
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    title: {
                        display: true,
                        text: 'Data Distribution Heatmap'
                    }
                }
            }
        });
    }

    // Usage Analytics Line Chart
    initUsageAnalyticsChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.usageAnalytics = new Chart(ctx, {
            type: 'line',
            data: {
                labels: data.labels,
                datasets: [{
                    label: 'API Calls',
                    data: data.apiCalls,
                    borderColor: '#36A2EB',
                    fill: false
                }, {
                    label: 'Data Generation Volume',
                    data: data.generationVolume,
                    borderColor: '#4BC0C0',
                    fill: false
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    title: {
                        display: true,
                        text: 'SDV Usage Analytics'
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }

    // Export functionality for charts
    exportChartAsPNG(chartId) {
        const canvas = document.getElementById(chartId);
        const image = canvas.toDataURL('image/png');
        const link = document.createElement('a');
        link.download = `${chartId}_export.png`;
        link.href = image;
        link.click();
    }
}

export default new SDVChartManager();