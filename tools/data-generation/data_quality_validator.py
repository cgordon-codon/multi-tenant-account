#!/usr/bin/env python3
"""
Data Quality Validation Module for Synthetic Data Generation

This module provides comprehensive data quality assessment tools for validating
synthetic data against real data, ensuring privacy preservation, and measuring
statistical similarity and utility.

Features:
- Statistical similarity validation
- Privacy preservation assessment
- Data utility measurements
- Distribution comparison and visualization
- Correlation analysis
- Multi-dimensional quality scoring
- Automated quality reporting
- Integration with SDV evaluation framework
"""

import os
import logging
import warnings
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
import json

import pandas as pd
import numpy as np
from scipy import stats
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

# Visualization libraries
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    PLOTTING_AVAILABLE = True
except ImportError:
    PLOTTING_AVAILABLE = False
    warnings.warn("Matplotlib/Seaborn not available. Visualization features disabled.")

# SDV evaluation
try:
    from sdv.evaluation.single_table import evaluate_quality, run_diagnostic
    from sdv.evaluation.multi_table import evaluate_quality as evaluate_multi_quality
    from sdv.evaluation.multi_table import run_diagnostic as run_multi_diagnostic
    SDV_EVALUATION_AVAILABLE = True
except ImportError:
    SDV_EVALUATION_AVAILABLE = False
    warnings.warn("SDV evaluation not available. Install with: pip install sdv")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class QualityMetric(Enum):
    """Available quality metrics"""
    STATISTICAL_SIMILARITY = "statistical_similarity"
    COLUMN_SHAPES = "column_shapes"
    COLUMN_PAIR_TRENDS = "column_pair_trends"
    PRIVACY_PRESERVATION = "privacy_preservation"
    DATA_UTILITY = "data_utility"
    DISTRIBUTION_SIMILARITY = "distribution_similarity"
    CORRELATION_PRESERVATION = "correlation_preservation"
    OUTLIER_DETECTION = "outlier_detection"

class PrivacyLevel(Enum):
    """Privacy assessment levels"""
    HIGH_RISK = "high_risk"      # > 0.8 similarity to real records
    MEDIUM_RISK = "medium_risk"  # 0.5-0.8 similarity
    LOW_RISK = "low_risk"        # < 0.5 similarity
    SAFE = "safe"                # < 0.3 similarity

@dataclass
class QualityScore:
    """Individual quality metric score"""
    metric: QualityMetric
    score: float
    details: Dict[str, Any] = field(default_factory=dict)
    passed: bool = field(init=False)
    threshold: float = 0.8
    
    def __post_init__(self):
        self.passed = self.score >= self.threshold

@dataclass
class QualityReport:
    """Comprehensive quality assessment report"""
    table_name: str
    overall_score: float
    metric_scores: Dict[QualityMetric, QualityScore] = field(default_factory=dict)
    privacy_level: PrivacyLevel = PrivacyLevel.SAFE
    recommendations: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    
    def add_metric_score(self, metric: QualityMetric, score: float, details: Dict[str, Any], threshold: float = 0.8):
        """Add a metric score to the report"""
        quality_score = QualityScore(metric, score, details, threshold)
        self.metric_scores[metric] = quality_score
        
        # Update overall score (weighted average)
        weights = {
            QualityMetric.STATISTICAL_SIMILARITY: 0.25,
            QualityMetric.COLUMN_SHAPES: 0.20,
            QualityMetric.COLUMN_PAIR_TRENDS: 0.20,
            QualityMetric.PRIVACY_PRESERVATION: 0.15,
            QualityMetric.DATA_UTILITY: 0.10,
            QualityMetric.DISTRIBUTION_SIMILARITY: 0.10
        }
        
        weighted_sum = sum(
            score.score * weights.get(metric, 0.1) 
            for metric, score in self.metric_scores.items()
        )
        total_weight = sum(weights.get(metric, 0.1) for metric in self.metric_scores.keys())
        self.overall_score = weighted_sum / total_weight if total_weight > 0 else 0.0
    
    def get_failed_metrics(self) -> List[QualityMetric]:
        """Get list of metrics that failed their thresholds"""
        return [metric for metric, score in self.metric_scores.items() if not score.passed]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary for serialization"""
        return {
            'table_name': self.table_name,
            'overall_score': self.overall_score,
            'privacy_level': self.privacy_level.value,
            'timestamp': self.timestamp.isoformat(),
            'metric_scores': {
                metric.value: {
                    'score': score.score,
                    'passed': score.passed,
                    'threshold': score.threshold,
                    'details': score.details
                }
                for metric, score in self.metric_scores.items()
            },
            'recommendations': self.recommendations
        }

class DataQualityValidator:
    """
    Comprehensive data quality validator for synthetic data
    
    Provides statistical validation, privacy assessment, and utility measurement
    for synthetic data generated using various methods.
    """
    
    def __init__(self, output_dir: Optional[Path] = None, enable_plots: bool = True):
        self.output_dir = Path(output_dir) if output_dir else Path("quality_reports")
        self.output_dir.mkdir(exist_ok=True, parents=True)
        self.enable_plots = enable_plots and PLOTTING_AVAILABLE
        
        # Initialize plot style
        if self.enable_plots:
            plt.style.use('seaborn-v0_8' if hasattr(plt.style, 'available') and 'seaborn-v0_8' in plt.style.available else 'default')
            sns.set_palette("husl")
        
        logger.info(f"DataQualityValidator initialized with output directory: {self.output_dir}")
    
    def validate_single_table(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                            table_name: str = "table", metadata: Any = None) -> QualityReport:
        """
        Validate synthetic data quality for a single table
        
        Args:
            real_data: Original real data
            synthetic_data: Generated synthetic data
            table_name: Name of the table being validated
            metadata: SDV metadata object (optional)
            
        Returns:
            Comprehensive quality report
        """
        logger.info(f"Validating quality for table: {table_name}")
        
        report = QualityReport(table_name=table_name, overall_score=0.0)
        
        # Basic validation
        if len(real_data) == 0 or len(synthetic_data) == 0:
            report.recommendations.append("Empty datasets provided")
            return report
        
        # Align columns
        common_columns = list(set(real_data.columns) & set(synthetic_data.columns))
        if not common_columns:
            report.recommendations.append("No common columns between real and synthetic data")
            return report
        
        real_aligned = real_data[common_columns].copy()
        synthetic_aligned = synthetic_data[common_columns].copy()
        
        # Run all quality assessments
        self._assess_statistical_similarity(real_aligned, synthetic_aligned, report)
        self._assess_column_shapes(real_aligned, synthetic_aligned, report)
        self._assess_column_pair_trends(real_aligned, synthetic_aligned, report)
        self._assess_privacy_preservation(real_aligned, synthetic_aligned, report)
        self._assess_data_utility(real_aligned, synthetic_aligned, report)
        self._assess_distribution_similarity(real_aligned, synthetic_aligned, report)
        self._assess_correlation_preservation(real_aligned, synthetic_aligned, report)
        
        # SDV evaluation if available
        if SDV_EVALUATION_AVAILABLE and metadata:
            self._run_sdv_evaluation(real_aligned, synthetic_aligned, report, metadata)
        
        # Generate recommendations
        self._generate_recommendations(report)
        
        # Create visualizations
        if self.enable_plots:
            self._create_quality_visualizations(real_aligned, synthetic_aligned, report)
        
        # Save report
        self._save_report(report)
        
        logger.info(f"Quality validation completed. Overall score: {report.overall_score:.3f}")
        return report
    
    def _assess_statistical_similarity(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                                     report: QualityReport):
        """Assess statistical similarity using various tests"""
        similarity_scores = []
        details = {}
        
        numerical_columns = real_data.select_dtypes(include=[np.number]).columns
        categorical_columns = real_data.select_dtypes(include=['object', 'category']).columns
        
        # Kolmogorov-Smirnov test for numerical columns
        ks_scores = []
        for col in numerical_columns:
            if col in synthetic_data.columns:
                try:
                    real_values = real_data[col].dropna()
                    synthetic_values = synthetic_data[col].dropna()
                    
                    if len(real_values) > 0 and len(synthetic_values) > 0:
                        ks_stat, p_value = stats.ks_2samp(real_values, synthetic_values)
                        # Convert to similarity score (1 - ks_stat)
                        similarity = 1 - ks_stat
                        ks_scores.append(similarity)
                        details[f'{col}_ks_similarity'] = similarity
                        details[f'{col}_ks_pvalue'] = p_value
                except Exception as e:
                    logger.warning(f"KS test failed for column {col}: {e}")
        
        # Chi-square test for categorical columns
        chi2_scores = []
        for col in categorical_columns:
            if col in synthetic_data.columns:
                try:
                    real_counts = real_data[col].value_counts()
                    synthetic_counts = synthetic_data[col].value_counts()
                    
                    # Align categories
                    all_categories = set(real_counts.index) | set(synthetic_counts.index)
                    real_aligned = [real_counts.get(cat, 0) for cat in all_categories]
                    synthetic_aligned = [synthetic_counts.get(cat, 0) for cat in all_categories]
                    
                    if sum(real_aligned) > 0 and sum(synthetic_aligned) > 0:
                        chi2_stat, p_value = stats.chisquare(synthetic_aligned, real_aligned)
                        # Convert to similarity score
                        similarity = 1 / (1 + chi2_stat / len(all_categories))
                        chi2_scores.append(similarity)
                        details[f'{col}_chi2_similarity'] = similarity
                        details[f'{col}_chi2_pvalue'] = p_value
                except Exception as e:
                    logger.warning(f"Chi-square test failed for column {col}: {e}")
        
        # Combined similarity score
        all_scores = ks_scores + chi2_scores
        overall_similarity = np.mean(all_scores) if all_scores else 0.0
        
        details['numerical_columns_tested'] = len(ks_scores)
        details['categorical_columns_tested'] = len(chi2_scores)
        details['average_ks_similarity'] = np.mean(ks_scores) if ks_scores else 0.0
        details['average_chi2_similarity'] = np.mean(chi2_scores) if chi2_scores else 0.0
        
        report.add_metric_score(QualityMetric.STATISTICAL_SIMILARITY, overall_similarity, details)
    
    def _assess_column_shapes(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                            report: QualityReport):
        """Assess how well synthetic data preserves individual column distributions"""
        shape_scores = []
        details = {}
        
        for col in real_data.columns:
            if col in synthetic_data.columns:
                try:
                    real_col = real_data[col].dropna()
                    synthetic_col = synthetic_data[col].dropna()
                    
                    if len(real_col) == 0 or len(synthetic_col) == 0:
                        continue
                    
                    if real_col.dtype in ['object', 'category']:
                        # Categorical column shape comparison
                        real_dist = real_col.value_counts(normalize=True).sort_index()
                        synthetic_dist = synthetic_col.value_counts(normalize=True).sort_index()
                        
                        # Align distributions
                        all_values = set(real_dist.index) | set(synthetic_dist.index)
                        real_aligned = [real_dist.get(val, 0) for val in all_values]
                        synthetic_aligned = [synthetic_dist.get(val, 0) for val in all_values]
                        
                        # Jensen-Shannon divergence
                        js_distance = self._jensen_shannon_distance(real_aligned, synthetic_aligned)
                        shape_score = 1 - js_distance
                    else:
                        # Numerical column shape comparison using histogram comparison
                        bins = min(50, len(real_col.unique()))
                        real_hist, bin_edges = np.histogram(real_col, bins=bins, density=True)
                        synthetic_hist, _ = np.histogram(synthetic_col, bins=bin_edges, density=True)
                        
                        # Earth Mover's Distance (Wasserstein distance)
                        emd = stats.wasserstein_distance(real_col, synthetic_col)
                        # Normalize by data range
                        data_range = real_col.max() - real_col.min()
                        normalized_emd = emd / data_range if data_range > 0 else 0
                        shape_score = max(0, 1 - normalized_emd)
                    
                    shape_scores.append(shape_score)
                    details[f'{col}_shape_score'] = shape_score
                    
                except Exception as e:
                    logger.warning(f"Shape assessment failed for column {col}: {e}")
        
        overall_shape_score = np.mean(shape_scores) if shape_scores else 0.0
        details['columns_assessed'] = len(shape_scores)
        details['average_shape_score'] = overall_shape_score
        
        report.add_metric_score(QualityMetric.COLUMN_SHAPES, overall_shape_score, details)
    
    def _assess_column_pair_trends(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                                 report: QualityReport):
        """Assess preservation of relationships between column pairs"""
        numerical_columns = real_data.select_dtypes(include=[np.number]).columns.tolist()
        
        if len(numerical_columns) < 2:
            report.add_metric_score(QualityMetric.COLUMN_PAIR_TRENDS, 0.0, 
                                  {'error': 'Insufficient numerical columns for pair analysis'})
            return
        
        correlation_scores = []
        details = {}
        
        # Compare correlation matrices
        try:
            real_corr = real_data[numerical_columns].corr()
            synthetic_corr = synthetic_data[numerical_columns].corr()
            
            # Flatten correlation matrices (excluding diagonal)
            mask = np.triu(np.ones_like(real_corr, dtype=bool), k=1)
            real_corr_flat = real_corr.values[mask]
            synthetic_corr_flat = synthetic_corr.values[mask]
            
            # Calculate correlation between correlation vectors
            corr_preservation = stats.pearsonr(real_corr_flat, synthetic_corr_flat)[0]
            corr_preservation = max(0, corr_preservation)  # Ensure non-negative
            
            details['correlation_preservation'] = corr_preservation
            details['numerical_columns_count'] = len(numerical_columns)
            details['correlation_pairs_analyzed'] = len(real_corr_flat)
            
            correlation_scores.append(corr_preservation)
            
        except Exception as e:
            logger.warning(f"Correlation analysis failed: {e}")
            details['error'] = str(e)
        
        # Mutual information preservation (for mixed data types)
        try:
            from sklearn.feature_selection import mutual_info_regression
            
            mi_scores = []
            for i, col1 in enumerate(real_data.columns):
                for col2 in real_data.columns[i+1:]:
                    if real_data[col1].dtype in ['object', 'category'] or real_data[col2].dtype in ['object', 'category']:
                        continue  # Skip for now, needs special handling
                    
                    try:
                        real_mi = mutual_info_regression(
                            real_data[[col1]].fillna(0), 
                            real_data[col2].fillna(0)
                        )[0]
                        synthetic_mi = mutual_info_regression(
                            synthetic_data[[col1]].fillna(0), 
                            synthetic_data[col2].fillna(0)
                        )[0]
                        
                        if real_mi > 0:
                            mi_similarity = min(synthetic_mi / real_mi, real_mi / synthetic_mi) if synthetic_mi > 0 else 0
                            mi_scores.append(mi_similarity)
                    except Exception:
                        continue
            
            if mi_scores:
                details['mutual_information_preservation'] = np.mean(mi_scores)
                correlation_scores.append(np.mean(mi_scores))
        
        except ImportError:
            pass  # sklearn not available
        
        overall_score = np.mean(correlation_scores) if correlation_scores else 0.0
        report.add_metric_score(QualityMetric.COLUMN_PAIR_TRENDS, overall_score, details)
    
    def _assess_privacy_preservation(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                                   report: QualityReport):
        """Assess privacy preservation by measuring similarity to real records"""
        try:
            # Prepare data for comparison
            numerical_columns = real_data.select_dtypes(include=[np.number]).columns
            categorical_columns = real_data.select_dtypes(include=['object', 'category']).columns
            
            # Encode categorical variables
            real_encoded = real_data.copy()
            synthetic_encoded = synthetic_data.copy()
            
            label_encoders = {}
            for col in categorical_columns:
                if col in synthetic_data.columns:
                    le = LabelEncoder()
                    # Fit on combined unique values
                    all_values = pd.concat([real_data[col], synthetic_data[col]]).dropna().unique()
                    le.fit(all_values)
                    
                    real_encoded[col] = le.transform(real_data[col].fillna('missing'))
                    synthetic_encoded[col] = le.transform(synthetic_data[col].fillna('missing'))
                    label_encoders[col] = le
            
            # Normalize numerical columns
            scaler = StandardScaler()
            if len(numerical_columns) > 0:
                real_encoded[numerical_columns] = scaler.fit_transform(real_encoded[numerical_columns].fillna(0))
                synthetic_encoded[numerical_columns] = scaler.transform(synthetic_encoded[numerical_columns].fillna(0))
            
            # Calculate minimum distances between synthetic and real records
            from sklearn.metrics.pairwise import euclidean_distances
            
            # Sample for efficiency if datasets are large
            max_samples = 1000
            if len(real_encoded) > max_samples:
                real_sample = real_encoded.sample(max_samples, random_state=42)
            else:
                real_sample = real_encoded
            
            if len(synthetic_encoded) > max_samples:
                synthetic_sample = synthetic_encoded.sample(max_samples, random_state=42)
            else:
                synthetic_sample = synthetic_encoded
            
            # Calculate pairwise distances
            distances = euclidean_distances(synthetic_sample.values, real_sample.values)
            min_distances = np.min(distances, axis=1)
            
            # Privacy metrics
            privacy_details = {
                'min_distance_mean': np.mean(min_distances),
                'min_distance_std': np.std(min_distances),
                'min_distance_min': np.min(min_distances),
                'records_with_distance_below_0_1': np.sum(min_distances < 0.1),
                'records_with_distance_below_0_3': np.sum(min_distances < 0.3),
                'records_with_distance_below_0_5': np.sum(min_distances < 0.5)
            }
            
            # Determine privacy level
            high_similarity_ratio = privacy_details['records_with_distance_below_0_3'] / len(min_distances)
            
            if high_similarity_ratio > 0.1:
                privacy_level = PrivacyLevel.HIGH_RISK
                privacy_score = 0.2
            elif high_similarity_ratio > 0.05:
                privacy_level = PrivacyLevel.MEDIUM_RISK
                privacy_score = 0.5
            elif high_similarity_ratio > 0.01:
                privacy_level = PrivacyLevel.LOW_RISK
                privacy_score = 0.8
            else:
                privacy_level = PrivacyLevel.SAFE
                privacy_score = 1.0
            
            report.privacy_level = privacy_level
            privacy_details['privacy_level'] = privacy_level.value
            privacy_details['high_similarity_ratio'] = high_similarity_ratio
            
            report.add_metric_score(QualityMetric.PRIVACY_PRESERVATION, privacy_score, privacy_details)
            
        except Exception as e:
            logger.warning(f"Privacy assessment failed: {e}")
            report.add_metric_score(QualityMetric.PRIVACY_PRESERVATION, 0.0, {'error': str(e)})
    
    def _assess_data_utility(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                           report: QualityReport):
        """Assess data utility using machine learning task performance"""
        try:
            numerical_columns = real_data.select_dtypes(include=[np.number]).columns.tolist()
            
            if len(numerical_columns) < 2:
                report.add_metric_score(QualityMetric.DATA_UTILITY, 0.0, 
                                      {'error': 'Insufficient numerical columns for utility assessment'})
                return
            
            # Use first numerical column as target, others as features
            target_col = numerical_columns[0]
            feature_cols = numerical_columns[1:]
            
            if len(feature_cols) == 0:
                report.add_metric_score(QualityMetric.DATA_UTILITY, 0.0, 
                                      {'error': 'Insufficient feature columns for utility assessment'})
                return
            
            # Prepare data
            real_features = real_data[feature_cols].fillna(0)
            real_target = real_data[target_col].fillna(0)
            synthetic_features = synthetic_data[feature_cols].fillna(0)
            synthetic_target = synthetic_data[target_col].fillna(0)
            
            # Train model on real data
            from sklearn.ensemble import RandomForestRegressor
            from sklearn.metrics import r2_score, mean_squared_error
            
            rf_real = RandomForestRegressor(n_estimators=50, random_state=42)
            rf_real.fit(real_features, real_target)
            
            # Train model on synthetic data
            rf_synthetic = RandomForestRegressor(n_estimators=50, random_state=42)
            rf_synthetic.fit(synthetic_features, synthetic_target)
            
            # Test both models on a holdout set from real data
            X_train, X_test, y_train, y_test = train_test_split(
                real_features, real_target, test_size=0.3, random_state=42
            )
            
            # Performance on test set
            pred_real_model = rf_real.predict(X_test)
            pred_synthetic_model = rf_synthetic.predict(X_test)
            
            r2_real = r2_score(y_test, pred_real_model)
            r2_synthetic = r2_score(y_test, pred_synthetic_model)
            
            # Utility score is how close synthetic model performance is to real model performance
            utility_score = min(r2_synthetic / r2_real, 1.0) if r2_real > 0 else 0.0
            utility_score = max(0.0, utility_score)  # Ensure non-negative
            
            utility_details = {
                'r2_real_model': r2_real,
                'r2_synthetic_model': r2_synthetic,
                'utility_ratio': utility_score,
                'target_column': target_col,
                'feature_columns': feature_cols,
                'test_samples': len(X_test)
            }
            
            report.add_metric_score(QualityMetric.DATA_UTILITY, utility_score, utility_details)
            
        except Exception as e:
            logger.warning(f"Data utility assessment failed: {e}")
            report.add_metric_score(QualityMetric.DATA_UTILITY, 0.0, {'error': str(e)})
    
    def _assess_distribution_similarity(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                                      report: QualityReport):
        """Assess overall distribution similarity using statistical measures"""
        distribution_scores = []
        details = {}
        
        for col in real_data.columns:
            if col not in synthetic_data.columns:
                continue
            
            try:
                real_col = real_data[col].dropna()
                synthetic_col = synthetic_data[col].dropna()
                
                if len(real_col) == 0 or len(synthetic_col) == 0:
                    continue
                
                if real_col.dtype in ['object', 'category']:
                    # Categorical distribution similarity using Total Variation Distance
                    real_probs = real_col.value_counts(normalize=True)
                    synthetic_probs = synthetic_col.value_counts(normalize=True)
                    
                    all_categories = set(real_probs.index) | set(synthetic_probs.index)
                    tvd = 0.5 * sum(abs(real_probs.get(cat, 0) - synthetic_probs.get(cat, 0)) for cat in all_categories)
                    similarity = 1 - tvd
                else:
                    # Numerical distribution similarity using Wasserstein distance
                    wasserstein_dist = stats.wasserstein_distance(real_col, synthetic_col)
                    data_range = real_col.max() - real_col.min()
                    normalized_distance = wasserstein_dist / data_range if data_range > 0 else 0
                    similarity = max(0, 1 - normalized_distance)
                
                distribution_scores.append(similarity)
                details[f'{col}_distribution_similarity'] = similarity
                
            except Exception as e:
                logger.warning(f"Distribution similarity assessment failed for column {col}: {e}")
        
        overall_score = np.mean(distribution_scores) if distribution_scores else 0.0
        details['columns_assessed'] = len(distribution_scores)
        details['average_distribution_similarity'] = overall_score
        
        report.add_metric_score(QualityMetric.DISTRIBUTION_SIMILARITY, overall_score, details)
    
    def _assess_correlation_preservation(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                                       report: QualityReport):
        """Assess how well correlations are preserved"""
        numerical_columns = real_data.select_dtypes(include=[np.number]).columns.tolist()
        
        if len(numerical_columns) < 2:
            report.add_metric_score(QualityMetric.CORRELATION_PRESERVATION, 0.0, 
                                  {'error': 'Insufficient numerical columns for correlation analysis'})
            return
        
        try:
            real_corr = real_data[numerical_columns].corr()
            synthetic_corr = synthetic_data[numerical_columns].corr()
            
            # Compare correlation matrices
            mask = np.triu(np.ones_like(real_corr, dtype=bool), k=1)
            real_corr_values = real_corr.values[mask]
            synthetic_corr_values = synthetic_corr.values[mask]
            
            # Pearson correlation between correlation vectors
            correlation_preservation = stats.pearsonr(real_corr_values, synthetic_corr_values)[0]
            correlation_preservation = max(0, correlation_preservation)
            
            # Mean absolute error of correlations
            mae_correlations = np.mean(np.abs(real_corr_values - synthetic_corr_values))
            
            details = {
                'correlation_preservation': correlation_preservation,
                'mae_correlations': mae_correlations,
                'strong_correlations_real': np.sum(np.abs(real_corr_values) > 0.7),
                'strong_correlations_synthetic': np.sum(np.abs(synthetic_corr_values) > 0.7),
                'correlation_pairs_analyzed': len(real_corr_values)
            }
            
            report.add_metric_score(QualityMetric.CORRELATION_PRESERVATION, correlation_preservation, details)
            
        except Exception as e:
            logger.warning(f"Correlation preservation assessment failed: {e}")
            report.add_metric_score(QualityMetric.CORRELATION_PRESERVATION, 0.0, {'error': str(e)})
    
    def _run_sdv_evaluation(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                          report: QualityReport, metadata: Any):
        """Run SDV's built-in evaluation metrics"""
        try:
            # Quality evaluation
            quality_report = evaluate_quality(real_data, synthetic_data, metadata)
            overall_quality = quality_report.get_score()
            
            # Diagnostic report
            diagnostic_report = run_diagnostic(real_data, synthetic_data, metadata)
            
            sdv_details = {
                'sdv_overall_quality': overall_quality,
                'sdv_column_shapes': quality_report.get_details('Column Shapes').get('Score', 0),
                'sdv_column_pair_trends': quality_report.get_details('Column Pair Trends').get('Score', 0),
                'sdv_diagnostic_synthesis': diagnostic_report.get_details('Synthesis').get('Score', 0),
                'sdv_diagnostic_coverage': diagnostic_report.get_details('Coverage').get('Score', 0)
            }
            
            # Update existing metric scores with SDV data
            if QualityMetric.COLUMN_SHAPES in report.metric_scores:
                report.metric_scores[QualityMetric.COLUMN_SHAPES].details.update(sdv_details)
            
            logger.info(f"SDV evaluation completed. Overall quality: {overall_quality:.3f}")
            
        except Exception as e:
            logger.warning(f"SDV evaluation failed: {e}")
    
    def _generate_recommendations(self, report: QualityReport):
        """Generate recommendations based on quality assessment results"""
        recommendations = []
        
        failed_metrics = report.get_failed_metrics()
        
        if QualityMetric.STATISTICAL_SIMILARITY in failed_metrics:
            recommendations.append("Consider using a different synthesizer type or increasing training epochs for better statistical similarity")
        
        if QualityMetric.COLUMN_SHAPES in failed_metrics:
            recommendations.append("Column distributions are not well preserved. Try CTGAN or TVAE for better shape preservation")
        
        if QualityMetric.COLUMN_PAIR_TRENDS in failed_metrics:
            recommendations.append("Relationships between columns are not well preserved. Consider CopulaGAN for better correlation modeling")
        
        if QualityMetric.PRIVACY_PRESERVATION in failed_metrics:
            recommendations.append("Privacy risk detected. Consider increasing noise, reducing training data size, or using differential privacy")
        
        if QualityMetric.DATA_UTILITY in failed_metrics:
            recommendations.append("Data utility is low. Balance between privacy and utility by adjusting synthesizer parameters")
        
        if report.privacy_level in [PrivacyLevel.HIGH_RISK, PrivacyLevel.MEDIUM_RISK]:
            recommendations.append(f"Privacy level is {report.privacy_level.value}. Review data generation parameters for privacy-utility trade-off")
        
        if report.overall_score < 0.6:
            recommendations.append("Overall quality is low. Consider re-training with different synthesizer or parameters")
        
        report.recommendations.extend(recommendations)
    
    def _create_quality_visualizations(self, real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                                     report: QualityReport):
        """Create visualization plots for quality assessment"""
        try:
            # Create figure with subplots
            fig, axes = plt.subplots(2, 2, figsize=(15, 12))
            fig.suptitle(f'Data Quality Assessment: {report.table_name}', fontsize=16)
            
            # 1. Distribution comparison for numerical columns
            numerical_columns = real_data.select_dtypes(include=[np.number]).columns
            if len(numerical_columns) > 0:
                col = numerical_columns[0]  # Use first numerical column
                ax = axes[0, 0]
                
                real_data[col].hist(alpha=0.7, label='Real', bins=30, ax=ax, density=True)
                synthetic_data[col].hist(alpha=0.7, label='Synthetic', bins=30, ax=ax, density=True)
                ax.set_title(f'Distribution Comparison: {col}')
                ax.legend()
                ax.set_xlabel(col)
                ax.set_ylabel('Density')
            
            # 2. Correlation heatmap comparison
            if len(numerical_columns) >= 2:
                ax = axes[0, 1]
                
                # Real data correlation
                real_corr = real_data[numerical_columns].corr()
                synthetic_corr = synthetic_data[numerical_columns].corr()
                
                # Plot difference in correlations
                corr_diff = np.abs(real_corr - synthetic_corr)
                sns.heatmap(corr_diff, annot=True, cmap='Reds', ax=ax, 
                           fmt='.2f', square=True)
                ax.set_title('Correlation Difference (|Real - Synthetic|)')
            
            # 3. Quality metrics bar chart
            ax = axes[1, 0]
            metrics = []
            scores = []
            
            for metric, score in report.metric_scores.items():
                metrics.append(metric.value.replace('_', ' ').title())
                scores.append(score.score)
            
            bars = ax.bar(range(len(metrics)), scores, color='skyblue')
            ax.set_xticks(range(len(metrics)))
            ax.set_xticklabels(metrics, rotation=45, ha='right')
            ax.set_ylabel('Score')
            ax.set_title('Quality Metrics')
            ax.axhline(y=0.8, color='red', linestyle='--', label='Threshold')
            ax.legend()
            
            # Color bars based on pass/fail
            for bar, score in zip(bars, scores):
                if score >= 0.8:
                    bar.set_color('green')
                elif score >= 0.6:
                    bar.set_color('orange')
                else:
                    bar.set_color('red')
            
            # 4. Privacy assessment visualization
            ax = axes[1, 1]
            privacy_data = report.metric_scores.get(QualityMetric.PRIVACY_PRESERVATION)
            
            if privacy_data and 'records_with_distance_below_0_1' in privacy_data.details:
                distances = ['<0.1', '0.1-0.3', '0.3-0.5', '>0.5']
                counts = [
                    privacy_data.details['records_with_distance_below_0_1'],
                    privacy_data.details['records_with_distance_below_0_3'] - privacy_data.details['records_with_distance_below_0_1'],
                    privacy_data.details['records_with_distance_below_0_5'] - privacy_data.details['records_with_distance_below_0_3'],
                    1000 - privacy_data.details['records_with_distance_below_0_5']  # Assuming 1000 sample size
                ]
                
                colors = ['red', 'orange', 'yellow', 'green']
                ax.pie(counts, labels=distances, colors=colors, autopct='%1.1f%%')
                ax.set_title('Privacy Risk Distribution\n(Distance to Nearest Real Record)')
            
            plt.tight_layout()
            
            # Save plot
            plot_file = self.output_dir / f"quality_assessment_{report.table_name}.png"
            plt.savefig(plot_file, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"Quality visualization saved to {plot_file}")
            
        except Exception as e:
            logger.warning(f"Failed to create quality visualizations: {e}")
    
    def _save_report(self, report: QualityReport):
        """Save quality report to JSON file"""
        report_file = self.output_dir / f"quality_report_{report.table_name}_{report.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(report_file, 'w') as f:
            json.dump(report.to_dict(), f, indent=2)
        
        logger.info(f"Quality report saved to {report_file}")
    
    def validate_multi_table(self, real_tables: Dict[str, pd.DataFrame], 
                           synthetic_tables: Dict[str, pd.DataFrame],
                           metadata: Any = None) -> Dict[str, QualityReport]:
        """Validate synthetic data quality for multiple tables"""
        logger.info(f"Validating quality for {len(real_tables)} tables")
        
        reports = {}
        
        # Validate each table individually
        for table_name in real_tables.keys():
            if table_name in synthetic_tables:
                report = self.validate_single_table(
                    real_tables[table_name], 
                    synthetic_tables[table_name], 
                    table_name,
                    metadata
                )
                reports[table_name] = report
        
        # Additional multi-table validation if SDV is available
        if SDV_EVALUATION_AVAILABLE and metadata:
            try:
                multi_quality_report = evaluate_multi_quality(real_tables, synthetic_tables, metadata)
                overall_multi_score = multi_quality_report.get_score()
                
                logger.info(f"Multi-table quality score: {overall_multi_score:.3f}")
                
                # Add multi-table score to summary
                summary_file = self.output_dir / "multi_table_summary.json"
                summary = {
                    'overall_multi_table_score': overall_multi_score,
                    'individual_table_scores': {
                        table: report.overall_score 
                        for table, report in reports.items()
                    },
                    'timestamp': datetime.now().isoformat()
                }
                
                with open(summary_file, 'w') as f:
                    json.dump(summary, f, indent=2)
                
            except Exception as e:
                logger.warning(f"Multi-table evaluation failed: {e}")
        
        return reports
    
    @staticmethod
    def _jensen_shannon_distance(p: List[float], q: List[float]) -> float:
        """Calculate Jensen-Shannon distance between two probability distributions"""
        p = np.array(p)
        q = np.array(q)
        
        # Normalize to probabilities
        p = p / np.sum(p) if np.sum(p) > 0 else p
        q = q / np.sum(q) if np.sum(q) > 0 else q
        
        # Add small epsilon to avoid log(0)
        epsilon = 1e-10
        p = p + epsilon
        q = q + epsilon
        
        m = 0.5 * (p + q)
        
        divergence = 0.5 * stats.entropy(p, m) + 0.5 * stats.entropy(q, m)
        return np.sqrt(divergence)

# Utility functions for easy integration
def validate_synthetic_data(real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                          table_name: str = "table", output_dir: Optional[Path] = None) -> QualityReport:
    """Quick function to validate synthetic data quality"""
    validator = DataQualityValidator(output_dir)
    return validator.validate_single_table(real_data, synthetic_data, table_name)

def batch_validate_tables(real_tables: Dict[str, pd.DataFrame], 
                         synthetic_tables: Dict[str, pd.DataFrame],
                         output_dir: Optional[Path] = None) -> Dict[str, QualityReport]:
    """Quick function to validate multiple tables"""
    validator = DataQualityValidator(output_dir)
    return validator.validate_multi_table(real_tables, synthetic_tables)

if __name__ == "__main__":
    # Example usage
    print("🔍 Data Quality Validator")
    print("=" * 50)
    
    try:
        # Create sample data for demonstration
        np.random.seed(42)
        
        # Real data
        real_data = pd.DataFrame({
            'id': range(1000),
            'value1': np.random.normal(100, 15, 1000),
            'value2': np.random.exponential(2, 1000),
            'category': np.random.choice(['A', 'B', 'C'], 1000, p=[0.5, 0.3, 0.2]),
            'is_active': np.random.choice([True, False], 1000, p=[0.8, 0.2])
        })
        
        # Synthetic data (slightly different distribution)
        synthetic_data = pd.DataFrame({
            'id': range(1000, 2000),
            'value1': np.random.normal(105, 18, 1000),  # Slightly different mean/std
            'value2': np.random.exponential(2.2, 1000),  # Slightly different parameter
            'category': np.random.choice(['A', 'B', 'C'], 1000, p=[0.45, 0.35, 0.2]),  # Different proportions
            'is_active': np.random.choice([True, False], 1000, p=[0.75, 0.25])  # Different proportions
        })
        
        # Validate quality
        validator = DataQualityValidator()
        report = validator.validate_single_table(real_data, synthetic_data, "sample_table")
        
        print(f"✅ Quality validation completed")
        print(f"   - Overall Score: {report.overall_score:.3f}")
        print(f"   - Privacy Level: {report.privacy_level.value}")
        print(f"   - Failed Metrics: {len(report.get_failed_metrics())}")
        
        if report.recommendations:
            print("📋 Recommendations:")
            for rec in report.recommendations:
                print(f"   - {rec}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()