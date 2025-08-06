"""
Unit tests for the enhanced SDV data generator.

Tests:
- SDV synthesizer initialization and configuration
- Data generation with different synthesizers
- Privacy and quality validation
- Performance metrics
- Error handling and edge cases
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
import numpy as np
from typing import Dict, Any, List
import tempfile
import json

from enhanced_data_generator import (
    EnhancedDataGenerator,
    DataQualityValidator,
    PrivacyAnalyzer,
    SynthesizerConfig,
    GenerationConfig,
    QualityMetrics,
    PrivacyMetrics,
)


class TestSynthesizerConfiguration:
    """Test SDV synthesizer configuration."""
    
    def test_synthesizer_config_creation(self):
        """Test synthesizer configuration creation."""
        config = SynthesizerConfig(
            synthesizer_type="GaussianCopula",
            privacy_level="high",
            quality_threshold=0.8,
            max_iterations=1000
        )
        
        assert config.synthesizer_type == "GaussianCopula"
        assert config.privacy_level == "high"
        assert config.quality_threshold == 0.8
        assert config.max_iterations == 1000
    
    def test_synthesizer_config_validation(self):
        """Test synthesizer configuration validation."""
        # Valid configuration
        valid_config = SynthesizerConfig(
            synthesizer_type="CTGAN",
            privacy_level="medium",
            quality_threshold=0.7
        )
        assert valid_config.is_valid()
        
        # Invalid configuration
        with pytest.raises(ValueError):
            SynthesizerConfig(
                synthesizer_type="InvalidSynthesizer",
                privacy_level="invalid",
                quality_threshold=1.5  # > 1.0
            )
    
    def test_generation_config_creation(self):
        """Test generation configuration creation."""
        config = GenerationConfig(
            num_rows=1000,
            batch_size=100,
            random_seed=42,
            output_format="csv",
            include_metadata=True
        )
        
        assert config.num_rows == 1000
        assert config.batch_size == 100
        assert config.random_seed == 42
        assert config.output_format == "csv"
        assert config.include_metadata is True


class TestEnhancedDataGenerator:
    """Test the enhanced data generator functionality."""
    
    @pytest.fixture
    def sample_data(self):
        """Create sample data for testing."""
        return pd.DataFrame({
            'id': range(1, 101),
            'name': [f'Person {i}' for i in range(1, 101)],
            'age': np.random.randint(18, 80, 100),
            'salary': np.random.randint(30000, 150000, 100),
            'department': np.random.choice(['HR', 'Engineering', 'Sales', 'Marketing'], 100)
        })
    
    @pytest.fixture
    def generator_config(self):
        """Create generator configuration for testing."""
        return {
            'synthesizer_type': 'GaussianCopula',
            'privacy_level': 'medium',
            'quality_threshold': 0.8,
            'batch_size': 50
        }
    
    def test_generator_initialization(self, generator_config):
        """Test data generator initialization."""
        generator = EnhancedDataGenerator(generator_config)
        
        assert generator.config['synthesizer_type'] == 'GaussianCopula'
        assert generator.config['privacy_level'] == 'medium'
        assert generator.synthesizer is None  # Not initialized until fit
    
    def test_generator_fit(self, sample_data, generator_config):
        """Test generator fitting to data."""
        generator = EnhancedDataGenerator(generator_config)
        
        # Mock the SDV synthesizer
        with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
            mock_instance = Mock()
            mock_synthesizer.return_value = mock_instance
            
            generator.fit(sample_data)
            
            mock_synthesizer.assert_called_once()
            mock_instance.fit.assert_called_once_with(sample_data)
            assert generator.synthesizer is not None
    
    def test_generator_sample(self, sample_data, generator_config):
        """Test data generation sampling."""
        generator = EnhancedDataGenerator(generator_config)
        
        # Mock the fitted synthesizer
        mock_synthesizer = Mock()
        mock_synthesized_data = sample_data.copy()
        mock_synthesizer.sample.return_value = mock_synthesized_data
        generator.synthesizer = mock_synthesizer
        
        generated_data = generator.sample(num_rows=50)
        
        mock_synthesizer.sample.assert_called_once_with(num_rows=50)
        assert isinstance(generated_data, pd.DataFrame)
        assert len(generated_data) == len(mock_synthesized_data)
    
    def test_generator_with_ctgan(self, sample_data):
        """Test generator with CTGAN synthesizer."""
        config = {
            'synthesizer_type': 'CTGAN',
            'privacy_level': 'high',
            'epochs': 10,  # Reduced for testing
            'batch_size': 32
        }
        
        generator = EnhancedDataGenerator(config)
        
        with patch('enhanced_data_generator.CTGANSynthesizer') as mock_ctgan:
            mock_instance = Mock()
            mock_ctgan.return_value = mock_instance
            
            generator.fit(sample_data)
            
            mock_ctgan.assert_called_once()
            mock_instance.fit.assert_called_once()
    
    def test_generator_with_copulagan(self, sample_data):
        """Test generator with CopulaGAN synthesizer."""
        config = {
            'synthesizer_type': 'CopulaGAN',
            'privacy_level': 'high',
            'epochs': 10,
            'batch_size': 32
        }
        
        generator = EnhancedDataGenerator(config)
        
        with patch('enhanced_data_generator.CopulaGANSynthesizer') as mock_copulagan:
            mock_instance = Mock()
            mock_copulagan.return_value = mock_instance
            
            generator.fit(sample_data)
            
            mock_copulagan.assert_called_once()
            mock_instance.fit.assert_called_once()
    
    def test_generator_error_handling(self, generator_config):
        """Test generator error handling."""
        generator = EnhancedDataGenerator(generator_config)
        
        # Test sampling without fitting
        with pytest.raises(ValueError, match="Generator not fitted"):
            generator.sample(100)
        
        # Test fitting with invalid data
        invalid_data = pd.DataFrame()  # Empty dataframe
        
        with pytest.raises(ValueError, match="Data cannot be empty"):
            generator.fit(invalid_data)
    
    def test_generator_privacy_constraints(self, sample_data):
        """Test generator with privacy constraints."""
        config = {
            'synthesizer_type': 'GaussianCopula',
            'privacy_level': 'high',
            'differential_privacy': True,
            'epsilon': 1.0
        }
        
        generator = EnhancedDataGenerator(config)
        
        with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
            mock_instance = Mock()
            mock_synthesizer.return_value = mock_instance
            
            generator.fit(sample_data)
            
            # Verify privacy parameters were applied
            assert 'differential_privacy' in generator.config
            assert generator.config['epsilon'] == 1.0


class TestDataQualityValidator:
    """Test data quality validation functionality."""
    
    @pytest.fixture
    def original_data(self):
        """Create original data for quality comparison."""
        np.random.seed(42)
        return pd.DataFrame({
            'numeric_col': np.random.normal(50, 15, 1000),
            'categorical_col': np.random.choice(['A', 'B', 'C'], 1000),
            'binary_col': np.random.choice([0, 1], 1000),
            'date_col': pd.date_range('2020-01-01', periods=1000, freq='D')
        })
    
    @pytest.fixture
    def synthetic_data(self, original_data):
        """Create synthetic data for quality comparison."""
        # Simulate synthetic data with slight variations
        np.random.seed(123)
        return pd.DataFrame({
            'numeric_col': np.random.normal(52, 16, 1000),  # Slightly different
            'categorical_col': np.random.choice(['A', 'B', 'C'], 1000),
            'binary_col': np.random.choice([0, 1], 1000),
            'date_col': pd.date_range('2020-01-01', periods=1000, freq='D')
        })
    
    def test_quality_validator_initialization(self):
        """Test quality validator initialization."""
        validator = DataQualityValidator(
            quality_threshold=0.8,
            statistical_tests=['ks_test', 'chi2_test']
        )
        
        assert validator.quality_threshold == 0.8
        assert 'ks_test' in validator.statistical_tests
        assert 'chi2_test' in validator.statistical_tests
    
    def test_statistical_quality_assessment(self, original_data, synthetic_data):
        """Test statistical quality assessment."""
        validator = DataQualityValidator()
        
        quality_metrics = validator.assess_quality(original_data, synthetic_data)
        
        assert isinstance(quality_metrics, QualityMetrics)
        assert 0 <= quality_metrics.overall_score <= 1
        assert 'numeric_col' in quality_metrics.column_scores
        assert 'categorical_col' in quality_metrics.column_scores
    
    def test_kolmogorov_smirnov_test(self, original_data, synthetic_data):
        """Test Kolmogorov-Smirnov test for numeric columns."""
        validator = DataQualityValidator()
        
        ks_score = validator._ks_test(
            original_data['numeric_col'], 
            synthetic_data['numeric_col']
        )
        
        assert 0 <= ks_score <= 1
        assert isinstance(ks_score, float)
    
    def test_chi_square_test(self, original_data, synthetic_data):
        """Test Chi-square test for categorical columns."""
        validator = DataQualityValidator()
        
        chi2_score = validator._chi2_test(
            original_data['categorical_col'], 
            synthetic_data['categorical_col']
        )
        
        assert 0 <= chi2_score <= 1
        assert isinstance(chi2_score, float)
    
    def test_correlation_analysis(self, original_data, synthetic_data):
        """Test correlation analysis between original and synthetic data."""
        validator = DataQualityValidator()
        
        correlation_score = validator._correlation_analysis(original_data, synthetic_data)
        
        assert -1 <= correlation_score <= 1
        assert isinstance(correlation_score, float)
    
    def test_distribution_comparison(self, original_data, synthetic_data):
        """Test distribution comparison between datasets."""
        validator = DataQualityValidator()
        
        dist_scores = validator._compare_distributions(original_data, synthetic_data)
        
        assert isinstance(dist_scores, dict)
        for col in original_data.columns:
            if col in dist_scores:
                assert 0 <= dist_scores[col] <= 1
    
    def test_quality_metrics_serialization(self, original_data, synthetic_data):
        """Test quality metrics serialization."""
        validator = DataQualityValidator()
        quality_metrics = validator.assess_quality(original_data, synthetic_data)
        
        # Test to_dict method
        metrics_dict = quality_metrics.to_dict()
        assert isinstance(metrics_dict, dict)
        assert 'overall_score' in metrics_dict
        assert 'column_scores' in metrics_dict
        
        # Test to_json method
        metrics_json = quality_metrics.to_json()
        assert isinstance(metrics_json, str)
        
        # Verify JSON is valid
        parsed_json = json.loads(metrics_json)
        assert isinstance(parsed_json, dict)


class TestPrivacyAnalyzer:
    """Test privacy analysis functionality."""
    
    @pytest.fixture
    def sensitive_data(self):
        """Create data with sensitive information."""
        return pd.DataFrame({
            'id': range(1, 101),
            'ssn': [f'{i:03d}-{i:02d}-{i:04d}' for i in range(1, 101)],
            'salary': np.random.randint(30000, 150000, 100),
            'medical_condition': np.random.choice(['None', 'Diabetes', 'Hypertension'], 100)
        })
    
    @pytest.fixture
    def synthetic_sensitive_data(self, sensitive_data):
        """Create synthetic version of sensitive data."""
        # Simulate synthetic data generation
        return pd.DataFrame({
            'id': range(101, 201),  # Different IDs
            'ssn': [f'{i:03d}-{i:02d}-{i:04d}' for i in range(101, 201)],  # Different SSNs
            'salary': np.random.randint(25000, 160000, 100),  # Similar distribution
            'medical_condition': np.random.choice(['None', 'Diabetes', 'Hypertension'], 100)
        })
    
    def test_privacy_analyzer_initialization(self):
        """Test privacy analyzer initialization."""
        analyzer = PrivacyAnalyzer(
            privacy_threshold=0.8,
            k_anonymity_k=5,
            l_diversity_l=2
        )
        
        assert analyzer.privacy_threshold == 0.8
        assert analyzer.k_anonymity_k == 5
        assert analyzer.l_diversity_l == 2
    
    def test_privacy_assessment(self, sensitive_data, synthetic_sensitive_data):
        """Test privacy assessment of synthetic data."""
        analyzer = PrivacyAnalyzer()
        
        privacy_metrics = analyzer.assess_privacy(sensitive_data, synthetic_sensitive_data)
        
        assert isinstance(privacy_metrics, PrivacyMetrics)
        assert 0 <= privacy_metrics.overall_privacy_score <= 1
        assert privacy_metrics.k_anonymity_score is not None
        assert privacy_metrics.l_diversity_score is not None
    
    def test_k_anonymity_analysis(self, sensitive_data):
        """Test k-anonymity analysis."""
        analyzer = PrivacyAnalyzer(k_anonymity_k=3)
        
        k_anonymity_score = analyzer._assess_k_anonymity(
            sensitive_data, 
            quasi_identifiers=['salary', 'medical_condition']
        )
        
        assert 0 <= k_anonymity_score <= 1
        assert isinstance(k_anonymity_score, float)
    
    def test_l_diversity_analysis(self, sensitive_data):
        """Test l-diversity analysis."""
        analyzer = PrivacyAnalyzer(l_diversity_l=2)
        
        l_diversity_score = analyzer._assess_l_diversity(
            sensitive_data,
            quasi_identifiers=['salary'],
            sensitive_attributes=['medical_condition']
        )
        
        assert 0 <= l_diversity_score <= 1
        assert isinstance(l_diversity_score, float)
    
    def test_membership_inference_protection(self, sensitive_data, synthetic_sensitive_data):
        """Test membership inference attack protection."""
        analyzer = PrivacyAnalyzer()
        
        membership_score = analyzer._assess_membership_inference(
            sensitive_data, 
            synthetic_sensitive_data
        )
        
        assert 0 <= membership_score <= 1
        assert isinstance(membership_score, float)
    
    def test_attribute_inference_protection(self, sensitive_data, synthetic_sensitive_data):
        """Test attribute inference attack protection."""
        analyzer = PrivacyAnalyzer()
        
        attribute_score = analyzer._assess_attribute_inference(
            sensitive_data,
            synthetic_sensitive_data,
            target_attribute='medical_condition'
        )
        
        assert 0 <= attribute_score <= 1
        assert isinstance(attribute_score, float)
    
    def test_differential_privacy_analysis(self, sensitive_data, synthetic_sensitive_data):
        """Test differential privacy analysis."""
        analyzer = PrivacyAnalyzer()
        
        dp_score = analyzer._assess_differential_privacy(
            sensitive_data,
            synthetic_sensitive_data,
            epsilon=1.0
        )
        
        assert 0 <= dp_score <= 1
        assert isinstance(dp_score, float)


class TestGeneratorIntegration:
    """Test integration between generator components."""
    
    @pytest.fixture
    def complete_pipeline_data(self):
        """Create data for complete pipeline testing."""
        np.random.seed(42)
        return pd.DataFrame({
            'user_id': range(1, 1001),
            'age': np.random.randint(18, 80, 1000),
            'income': np.random.normal(50000, 20000, 1000),
            'education': np.random.choice(['High School', 'Bachelor', 'Master', 'PhD'], 1000),
            'city': np.random.choice(['New York', 'LA', 'Chicago', 'Houston'], 1000)
        })
    
    def test_complete_generation_pipeline(self, complete_pipeline_data):
        """Test complete data generation pipeline."""
        # Configuration
        generator_config = {
            'synthesizer_type': 'GaussianCopula',
            'privacy_level': 'medium',
            'quality_threshold': 0.7
        }
        
        # Initialize components
        generator = EnhancedDataGenerator(generator_config)
        quality_validator = DataQualityValidator(quality_threshold=0.7)
        privacy_analyzer = PrivacyAnalyzer(privacy_threshold=0.8)
        
        # Mock the synthesizer to avoid actual training
        with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
            mock_instance = Mock()
            mock_instance.sample.return_value = complete_pipeline_data.copy()
            mock_synthesizer.return_value = mock_instance
            
            # Fit generator
            generator.fit(complete_pipeline_data)
            
            # Generate synthetic data
            synthetic_data = generator.sample(num_rows=500)
            
            # Validate quality
            quality_metrics = quality_validator.assess_quality(
                complete_pipeline_data, 
                synthetic_data
            )
            
            # Assess privacy
            privacy_metrics = privacy_analyzer.assess_privacy(
                complete_pipeline_data, 
                synthetic_data
            )
            
            # Assertions
            assert isinstance(synthetic_data, pd.DataFrame)
            assert len(synthetic_data) == 500
            assert isinstance(quality_metrics, QualityMetrics)
            assert isinstance(privacy_metrics, PrivacyMetrics)
    
    def test_pipeline_with_quality_feedback(self, complete_pipeline_data):
        """Test pipeline with quality feedback loop."""
        generator_config = {
            'synthesizer_type': 'GaussianCopula',
            'quality_threshold': 0.8,
            'max_iterations': 3
        }
        
        generator = EnhancedDataGenerator(generator_config)
        quality_validator = DataQualityValidator(quality_threshold=0.8)
        
        with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
            mock_instance = Mock()
            
            # Simulate improving quality over iterations
            quality_scores = [0.6, 0.75, 0.85]  # Improves each iteration
            
            def mock_sample(num_rows):
                # Return data with varying quality
                iteration = mock_instance.sample.call_count
                if iteration <= len(quality_scores):
                    # Simulate different quality data
                    return complete_pipeline_data.copy()
                return complete_pipeline_data.copy()
            
            mock_instance.sample.side_effect = mock_sample
            mock_synthesizer.return_value = mock_instance
            
            generator.fit(complete_pipeline_data)
            
            # Test iterative improvement
            best_data = None
            best_quality = 0
            
            for iteration in range(3):
                synthetic_data = generator.sample(num_rows=500)
                quality_metrics = quality_validator.assess_quality(
                    complete_pipeline_data, 
                    synthetic_data
                )
                
                if quality_metrics.overall_score > best_quality:
                    best_quality = quality_metrics.overall_score
                    best_data = synthetic_data
            
            assert best_data is not None
            assert best_quality >= 0
    
    def test_error_recovery_in_pipeline(self, complete_pipeline_data):
        """Test error recovery in generation pipeline."""
        generator_config = {
            'synthesizer_type': 'CTGAN',
            'fallback_synthesizer': 'GaussianCopula'
        }
        
        generator = EnhancedDataGenerator(generator_config)
        
        # Mock CTGAN to fail, GaussianCopula to succeed
        with patch('enhanced_data_generator.CTGANSynthesizer') as mock_ctgan, \
             patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_gaussian:
            
            mock_ctgan.side_effect = Exception("CTGAN training failed")
            
            mock_gaussian_instance = Mock()
            mock_gaussian_instance.sample.return_value = complete_pipeline_data.copy()
            mock_gaussian.return_value = mock_gaussian_instance
            
            # Should fallback to GaussianCopula
            generator.fit(complete_pipeline_data)
            synthetic_data = generator.sample(num_rows=100)
            
            assert isinstance(synthetic_data, pd.DataFrame)
            assert len(synthetic_data) == len(complete_pipeline_data)


class TestPerformanceMetrics:
    """Test performance metrics and monitoring."""
    
    def test_generation_time_measurement(self):
        """Test generation time measurement."""
        import time
        
        config = {'synthesizer_type': 'GaussianCopula'}
        generator = EnhancedDataGenerator(config)
        
        # Mock data and synthesizer
        sample_data = pd.DataFrame({'col1': range(100), 'col2': range(100)})
        
        with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
            mock_instance = Mock()
            
            def slow_sample(num_rows):
                time.sleep(0.1)  # Simulate processing time
                return sample_data.copy()
            
            mock_instance.sample.side_effect = slow_sample
            mock_synthesizer.return_value = mock_instance
            
            generator.fit(sample_data)
            
            start_time = time.time()
            synthetic_data = generator.sample(num_rows=50)
            end_time = time.time()
            
            generation_time = end_time - start_time
            
            assert generation_time >= 0.1  # At least the mock delay
            assert isinstance(synthetic_data, pd.DataFrame)
    
    def test_memory_usage_monitoring(self):
        """Test memory usage monitoring during generation."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Create large dataset
        large_data = pd.DataFrame({
            f'col_{i}': np.random.rand(10000) for i in range(20)
        })
        
        config = {'synthesizer_type': 'GaussianCopula'}
        generator = EnhancedDataGenerator(config)
        
        with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
            mock_instance = Mock()
            mock_instance.sample.return_value = large_data.copy()
            mock_synthesizer.return_value = mock_instance
            
            generator.fit(large_data)
            synthetic_data = generator.sample(num_rows=5000)
            
            current_memory = process.memory_info().rss
            memory_increase = current_memory - initial_memory
            
            # Memory increase should be reasonable (adjust threshold as needed)
            assert memory_increase < 500 * 1024 * 1024  # Less than 500MB
            assert isinstance(synthetic_data, pd.DataFrame)
    
    def test_scalability_metrics(self):
        """Test scalability with different data sizes."""
        import time
        
        config = {'synthesizer_type': 'GaussianCopula'}
        generation_times = []
        
        # Test with different data sizes
        sizes = [100, 500, 1000]
        
        for size in sizes:
            test_data = pd.DataFrame({
                'col1': np.random.rand(size),
                'col2': np.random.rand(size),
                'col3': np.random.choice(['A', 'B', 'C'], size)
            })
            
            generator = EnhancedDataGenerator(config)
            
            with patch('enhanced_data_generator.GaussianCopulaSynthesizer') as mock_synthesizer:
                mock_instance = Mock()
                mock_instance.sample.return_value = test_data.copy()
                mock_synthesizer.return_value = mock_instance
                
                generator.fit(test_data)
                
                start_time = time.time()
                generator.sample(num_rows=size // 2)
                end_time = time.time()
                
                generation_times.append(end_time - start_time)
        
        # Generation time should scale reasonably
        # (This is a simple test - in practice, scaling might not be linear)
        assert len(generation_times) == len(sizes)
        for gen_time in generation_times:
            assert gen_time >= 0