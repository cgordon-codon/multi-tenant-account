// SDV Data Quality and Comparison Visualizations
import Chart from 'chart.js/auto';

class SDVDataQualityCharts {
    constructor() {
        this.charts = {};
    }

    // Original vs Synthetic Data Comparison
    initDataComparisonChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.dataComparison = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['Statistical Similarity', 'Privacy Preservation', 'Distribution Accuracy', 'Correlation Preservation'],
                datasets: [
                    {
                        label: 'Original Data',
                        data: data.originalData,
                        backgroundColor: 'rgba(54, 162, 235, 0.6)'
                    },
                    {
                        label: 'Synthetic Data',
                        data: data.syntheticData,
                        backgroundColor: 'rgba(255, 99, 132, 0.6)'
                    }
                ]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Original vs Synthetic Data Comparison'
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100
                    }
                }
            }
        });
    }

    // Privacy Preservation Dashboard
    initPrivacyPreservationChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.privacyPreservation = new Chart(ctx, {
            type: 'radar',
            data: {
                labels: ['K-Anonymity', 'Differential Privacy', 'Data Utility', 'Information Loss', 'Re-identification Risk'],
                datasets: [{
                    label: 'Privacy Metrics',
                    data: data.privacyMetrics,
                    backgroundColor: 'rgba(75, 192, 192, 0.2)',
                    borderColor: 'rgb(75, 192, 192)',
                    pointBackgroundColor: 'rgb(75, 192, 192)'
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Privacy Preservation Dashboard'
                }
            }
        });
    }

    // Correlation Matrix Visualization
    initCorrelationMatrixChart(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.correlationMatrix = new Chart(ctx, {
            type: 'heatmap',
            data: {
                datasets: [{
                    label: 'Feature Correlation Matrix',
                    data: data.correlationData,
                    backgroundColor: (context) => {
                        const value = context.dataset.data[context.dataIndex].v;
                        const alpha = Math.abs(value);
                        const color = value >= 0 ? '54, 162, 235' : '255, 99, 132';
                        return `rgba(${color}, ${alpha})`;
                    }
                }]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Feature Correlation Matrix'
                }
            }
        });
    }

    // Data Quality Scorecard
    initDataQualityScorecard(elementId, data) {
        const ctx = document.getElementById(elementId).getContext('2d');
        this.charts.dataQualityScorecard = new Chart(ctx, {
            type: 'radar',
            data: {
                labels: ['Completeness', 'Consistency', 'Accuracy', 'Timeliness', 'Uniqueness'],
                datasets: [
                    {
                        label: 'Original Data Quality',
                        data: data.originalDataQuality,
                        backgroundColor: 'rgba(54, 162, 235, 0.2)',
                        borderColor: 'rgb(54, 162, 235)',
                        pointBackgroundColor: 'rgb(54, 162, 235)'
                    },
                    {
                        label: 'Synthetic Data Quality',
                        data: data.syntheticDataQuality,
                        backgroundColor: 'rgba(255, 99, 132, 0.2)',
                        borderColor: 'rgb(255, 99, 132)',
                        pointBackgroundColor: 'rgb(255, 99, 132)'
                    }
                ]
            },
            options: {
                responsive: true,
                title: {
                    display: true,
                    text: 'Data Quality Scorecard'
                },
                scale: {
                    min: 0,
                    max: 100
                }
            }
        });
    }
}

export default new SDVDataQualityCharts();