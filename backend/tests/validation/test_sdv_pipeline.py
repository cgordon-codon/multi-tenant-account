"""
SDV Pipeline Validation Tests

Comprehensive validation of Synthetic Data Vault (SDV) pipeline including:
- Data quality metrics and statistical similarity
- Privacy preservation verification  
- Correlation structure preservation
- Export format validation
- Generation progress tracking
- Error recovery and rollback testing
"""

import pytest
import pandas as pd
import numpy as np
import json
import os
import tempfile
import zipfile
import io
from typing import Dict, Any, List, Tuple
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
import scipy.stats as stats
from sklearn.metrics import mean_squared_error
from pathlib import Path

# Import SDV components
try:
    from sdv.tabular import GaussianCopula, CTGAN
    from sdv.evaluation import evaluate
    from sdv.constraints import FixedCombinations
    HAS_SDV = True
except ImportError:
    HAS_SDV = False


@pytest.mark.sdv
@pytest.mark.integration
@pytest.mark.skipif(not HAS_SDV, reason="SDV not installed")
class TestSDVPipeline:
    """SDV pipeline validation test suite."""

    @pytest.fixture
    def sample_customer_data(self):
        """Create sample customer data for testing."""
        np.random.seed(42)
        
        n_customers = 1000
        
        # Generate realistic customer data
        data = {
            'customer_id': range(1, n_customers + 1),
            'age': np.random.normal(40, 15, n_customers).astype(int).clip(18, 80),
            'income': np.random.lognormal(10, 0.5, n_customers).astype(int),
            'credit_score': np.random.normal(650, 100, n_customers).astype(int).clip(300, 850),
            'account_balance': np.random.exponential(1000, n_customers).astype(float),
            'num_transactions': np.random.poisson(10, n_customers),
            'is_premium': np.random.choice([0, 1], n_customers, p=[0.7, 0.3]),
            'signup_date': pd.date_range('2020-01-01', '2023-12-31', periods=n_customers),
            'country': np.random.choice(['US', 'UK', 'CA', 'AU'], n_customers, p=[0.4, 0.3, 0.2, 0.1]),
            'product_type': np.random.choice(['Basic', 'Premium', 'Enterprise'], n_customers, p=[0.5, 0.3, 0.2])
        }
        
        df = pd.DataFrame(data)
        
        # Add correlations to make data more realistic
        # Higher income tends to correlate with higher credit score
        correlation_mask = df['income'] > df['income'].median()
        df.loc[correlation_mask, 'credit_score'] += np.random.normal(0, 20, correlation_mask.sum())
        
        # Premium customers tend to have higher balances
        premium_mask = df['is_premium'] == 1
        df.loc[premium_mask, 'account_balance'] *= np.random.uniform(1.2, 2.0, premium_mask.sum())
        
        return df

    @pytest.fixture
    def trained_sdv_model(self, sample_customer_data):
        """Create a trained SDV model for testing."""
        model = GaussianCopula()
        model.fit(sample_customer_data)
        return model

    def test_data_quality_metrics_basic(self, sample_customer_data, trained_sdv_model):
        """Test basic data quality metrics for synthetic data."""
        
        # Generate synthetic data
        synthetic_data = trained_sdv_model.sample(len(sample_customer_data))
        
        # Test basic shape and structure
        assert synthetic_data.shape == sample_customer_data.shape
        assert list(synthetic_data.columns) == list(sample_customer_data.columns)
        
        # Test data types preservation
        for col in sample_customer_data.columns:
            original_dtype = str(sample_customer_data[col].dtype)
            synthetic_dtype = str(synthetic_data[col].dtype)
            
            # Allow for some flexibility in numeric types
            if 'int' in original_dtype:
                assert 'int' in synthetic_dtype or 'float' in synthetic_dtype
            elif 'float' in original_dtype:
                assert 'float' in synthetic_dtype
            elif 'object' in original_dtype or 'category' in original_dtype:
                assert synthetic_dtype in ['object', 'category']
            elif 'datetime' in original_dtype:
                assert 'datetime' in synthetic_dtype

    def test_statistical_similarity_threshold(self, sample_customer_data, trained_sdv_model):
        """Test statistical similarity meets 85% threshold."""
        
        synthetic_data = trained_sdv_model.sample(len(sample_customer_data))
        
        # Calculate statistical similarity for numeric columns
        numeric_columns = sample_customer_data.select_dtypes(include=[np.number]).columns
        similarities = {}
        
        for col in numeric_columns:
            original_values = sample_customer_data[col].dropna()
            synthetic_values = synthetic_data[col].dropna()
            
            # Kolmogorov-Smirnov test for distribution similarity
            ks_statistic, ks_p_value = stats.ks_2samp(original_values, synthetic_values)
            
            # Calculate similarity score (1 - KS statistic gives similarity)
            similarity_score = 1 - ks_statistic
            similarities[col] = similarity_score
            
            # Individual column should have reasonable similarity
            assert similarity_score > 0.7, f"Column {col} similarity too low: {similarity_score}"
        
        # Overall average similarity should meet threshold
        average_similarity = np.mean(list(similarities.values()))
        assert average_similarity > 0.85, f"Overall similarity {average_similarity} below 85% threshold"

    def test_privacy_preservation_verification(self, sample_customer_data, trained_sdv_model):
        """Test privacy preservation through data distance analysis."""
        
        synthetic_data = trained_sdv_model.sample(len(sample_customer_data))
        
        # Test that synthetic data points are not identical to original
        numeric_columns = sample_customer_data.select_dtypes(include=[np.number]).columns
        
        for idx in range(min(100, len(synthetic_data))):  # Check first 100 rows
            synthetic_row = synthetic_data[numeric_columns].iloc[idx]
            
            # Calculate minimum distance to any original row
            distances = []
            for orig_idx in range(len(sample_customer_data)):
                original_row = sample_customer_data[numeric_columns].iloc[orig_idx]
                distance = np.sqrt(np.sum((synthetic_row - original_row) ** 2))
                distances.append(distance)
            
            min_distance = min(distances)
            
            # Should not be identical (distance > 0)
            assert min_distance > 0, f"Synthetic row {idx} is identical to original data"
            
            # Should not be too close (privacy threshold)
            assert min_distance > 0.1, f"Synthetic row {idx} too close to original data"

    def test_k_anonymity_preservation(self, sample_customer_data, trained_sdv_model):
        """Test k-anonymity preservation in synthetic data."""
        
        synthetic_data = trained_sdv_model.sample(len(sample_customer_data))
        
        # Define quasi-identifiers (columns that could be used to identify individuals)
        quasi_identifiers = ['age', 'income', 'credit_score', 'country']
        
        # Check k-anonymity for combinations of quasi-identifiers
        for k in [2, 3, 5]:  # Test different k values
            # Group by quasi-identifiers and count occurrences
            grouped = synthetic_data[quasi_identifiers].groupby(quasi_identifiers).size()
            
            # Count groups that don't meet k-anonymity
            non_k_anonymous = (grouped < k).sum()
            total_groups = len(grouped)
            
            # Allow some flexibility, but most groups should meet k-anonymity
            k_anonymous_ratio = 1 - (non_k_anonymous / total_groups)
            assert k_anonymous_ratio > 0.8, f"K-anonymity (k={k}) ratio {k_anonymous_ratio} too low"

    def test_correlation_structure_preservation(self, sample_customer_data, trained_sdv_model):
        """Test preservation of correlation structures in synthetic data."""
        
        synthetic_data = trained_sdv_model.sample(len(sample_customer_data))
        
        # Calculate correlation matrices
        numeric_columns = ['age', 'income', 'credit_score', 'account_balance', 'num_transactions']
        
        original_corr = sample_customer_data[numeric_columns].corr()
        synthetic_corr = synthetic_data[numeric_columns].corr()
        
        # Compare correlation matrices
        correlation_differences = []
        for i in range(len(numeric_columns)):
            for j in range(i+1, len(numeric_columns)):
                col1, col2 = numeric_columns[i], numeric_columns[j]
                orig_corr_val = original_corr.loc[col1, col2]
                synth_corr_val = synthetic_corr.loc[col1, col2]
                
                diff = abs(orig_corr_val - synth_corr_val)
                correlation_differences.append(diff)
        
        # Average correlation difference should be small
        avg_corr_diff = np.mean(correlation_differences)
        assert avg_corr_diff < 0.1, f"Average correlation difference {avg_corr_diff} too high"
        
        # Maximum correlation difference should be reasonable
        max_corr_diff = max(correlation_differences)
        assert max_corr_diff < 0.3, f"Maximum correlation difference {max_corr_diff} too high"

    def test_marginal_distribution_preservation(self, sample_customer_data, trained_sdv_model):
        """Test preservation of marginal distributions."""
        
        synthetic_data = trained_sdv_model.sample(len(sample_customer_data))
        
        # Test continuous variables
        continuous_vars = ['age', 'income', 'credit_score', 'account_balance']
        
        for var in continuous_vars:
            original_vals = sample_customer_data[var].dropna()
            synthetic_vals = synthetic_data[var].dropna()
            
            # Test mean similarity
            mean_diff = abs(original_vals.mean() - synthetic_vals.mean()) / original_vals.mean()
            assert mean_diff < 0.1, f"{var} mean difference {mean_diff} too high"
            
            # Test standard deviation similarity
            std_diff = abs(original_vals.std() - synthetic_vals.std()) / original_vals.std()
            assert std_diff < 0.2, f"{var} std difference {std_diff} too high"
        
        # Test categorical variables
        categorical_vars = ['country', 'product_type', 'is_premium']
        
        for var in categorical_vars:
            original_props = sample_customer_data[var].value_counts(normalize=True)
            synthetic_props = synthetic_data[var].value_counts(normalize=True)
            
            # Ensure all categories are present
            for category in original_props.index:
                assert category in synthetic_props.index, f"Category {category} missing from synthetic {var}"
            
            # Test proportion similarity
            for category in original_props.index:
                orig_prop = original_props[category]
                synth_prop = synthetic_props.get(category, 0)
                
                prop_diff = abs(orig_prop - synth_prop)
                assert prop_diff < 0.1, f"{var} category {category} proportion diff {prop_diff} too high"

    def test_export_format_validation_csv(self, trained_sdv_model, sample_customer_data):
        """Test CSV export format validation."""
        
        synthetic_data = trained_sdv_model.sample(100)
        
        with tempfile.NamedTemporaryFile(mode='w+', suffix='.csv', delete=False) as f:
            synthetic_data.to_csv(f.name, index=False)
            
            # Read back and validate
            loaded_data = pd.read_csv(f.name)
            
            # Test structure
            assert loaded_data.shape[0] == 100
            assert list(loaded_data.columns) == list(sample_customer_data.columns)
            
            # Test data integrity
            for col in loaded_data.columns:
                assert not loaded_data[col].isna().all(), f"Column {col} is all NaN after CSV export"
        
        # Cleanup
        os.unlink(f.name)

    def test_export_format_validation_json(self, trained_sdv_model, sample_customer_data):
        """Test JSON export format validation."""
        
        synthetic_data = trained_sdv_model.sample(50)
        
        # Convert datetime columns to string for JSON compatibility
        json_data = synthetic_data.copy()
        for col in json_data.columns:
            if pd.api.types.is_datetime64_any_dtype(json_data[col]):
                json_data[col] = json_data[col].dt.strftime('%Y-%m-%d')
        
        with tempfile.NamedTemporaryFile(mode='w+', suffix='.json', delete=False) as f:
            json_data.to_json(f.name, orient='records', date_format='iso')
            
            # Read back and validate
            with open(f.name, 'r') as read_f:
                loaded_data = json.load(read_f)
            
            # Test structure
            assert len(loaded_data) == 50
            assert all(isinstance(record, dict) for record in loaded_data)
            
            # Test that all columns are present in records
            expected_columns = set(json_data.columns)
            for record in loaded_data[:5]:  # Check first 5 records
                actual_columns = set(record.keys())
                assert expected_columns == actual_columns, "Column mismatch in JSON export"
        
        # Cleanup
        os.unlink(f.name)

    def test_export_format_validation_excel(self, trained_sdv_model, sample_customer_data):
        """Test Excel export format validation."""
        
        synthetic_data = trained_sdv_model.sample(75)
        
        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as f:
            synthetic_data.to_excel(f.name, index=False)
            
            # Read back and validate
            loaded_data = pd.read_excel(f.name)
            
            # Test structure
            assert loaded_data.shape[0] == 75
            assert list(loaded_data.columns) == list(sample_customer_data.columns)
            
            # Test data types are reasonable after round-trip
            for col in loaded_data.columns:
                assert not loaded_data[col].isna().all(), f"Column {col} is all NaN after Excel export"
        
        # Cleanup
        os.unlink(f.name)

    def test_generation_progress_tracking(self, sample_customer_data):
        """Test generation progress tracking functionality."""
        
        progress_updates = []
        
        def mock_progress_callback(progress_info):
            progress_updates.append(progress_info)
        
        # Mock the progress tracking (in real implementation, this would be integrated)
        class ProgressTrackingModel:
            def __init__(self):
                self.model = GaussianCopula()
                self.progress_callback = None
            
            def fit(self, data, progress_callback=None):
                self.progress_callback = progress_callback
                if self.progress_callback:
                    self.progress_callback({'stage': 'fitting', 'progress': 0})
                
                # Simulate fitting progress
                self.model.fit(data)
                
                if self.progress_callback:
                    self.progress_callback({'stage': 'fitting', 'progress': 100})
            
            def sample(self, num_samples, progress_callback=None):
                self.progress_callback = progress_callback
                
                if self.progress_callback:
                    self.progress_callback({'stage': 'sampling', 'progress': 0})
                
                # Simulate sampling progress
                synthetic_data = self.model.sample(num_samples)
                
                if self.progress_callback:
                    self.progress_callback({'stage': 'sampling', 'progress': 100})
                
                return synthetic_data
        
        # Test progress tracking
        model = ProgressTrackingModel()
        model.fit(sample_customer_data, progress_callback=mock_progress_callback)
        synthetic_data = model.sample(100, progress_callback=mock_progress_callback)
        
        # Verify progress updates were recorded
        assert len(progress_updates) >= 2
        assert any(update['stage'] == 'fitting' for update in progress_updates)
        assert any(update['stage'] == 'sampling' for update in progress_updates)
        
        # Verify progress values are reasonable
        for update in progress_updates:
            assert 0 <= update['progress'] <= 100

    def test_error_recovery_and_rollback(self, sample_customer_data):
        """Test error recovery and rollback functionality."""
        
        # Test handling of corrupted data
        corrupted_data = sample_customer_data.copy()
        corrupted_data.loc[0:10, 'age'] = np.inf  # Introduce infinite values
        corrupted_data.loc[20:30, 'income'] = np.nan  # Introduce more NaN values
        
        model = GaussianCopula()
        
        # Should handle corrupted data gracefully
        try:
            model.fit(corrupted_data)
            synthetic_data = model.sample(100)
            
            # Verify synthetic data is valid
            assert not np.isinf(synthetic_data.values).any(), "Synthetic data contains infinite values"
            assert synthetic_data.shape[0] == 100
            
        except Exception as e:
            # If it fails, that's also acceptable - should fail gracefully
            assert "infinite" in str(e).lower() or "nan" in str(e).lower()

    def test_memory_usage_during_generation(self, sample_customer_data, trained_sdv_model):
        """Test memory usage during large synthetic data generation."""
        
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Generate larger dataset
        large_synthetic_data = trained_sdv_model.sample(5000)
        
        peak_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = peak_memory - initial_memory
        
        # Memory usage should be reasonable
        assert memory_increase < 500, f"Memory usage increased by {memory_increase} MB, too high"
        
        # Verify data was generated correctly
        assert large_synthetic_data.shape[0] == 5000
        assert large_synthetic_data.shape[1] == sample_customer_data.shape[1]

    def test_batch_generation_consistency(self, sample_customer_data, trained_sdv_model):
        """Test consistency across different batch sizes."""
        
        # Generate in different batch sizes
        single_batch = trained_sdv_model.sample(1000)
        
        # Simulate batch generation
        batches = []
        batch_sizes = [200, 300, 500]
        for batch_size in batch_sizes:
            batch = trained_sdv_model.sample(batch_size)
            batches.append(batch)
        
        combined_batches = pd.concat(batches, ignore_index=True)
        
        # Compare statistical properties
        numeric_columns = ['age', 'income', 'credit_score', 'account_balance']
        
        for col in numeric_columns:
            single_mean = single_batch[col].mean()
            combined_mean = combined_batches[col].mean()
            
            # Means should be similar
            mean_diff = abs(single_mean - combined_mean) / single_mean
            assert mean_diff < 0.1, f"Batch generation inconsistency in {col} mean: {mean_diff}"

    @pytest.mark.slow
    def test_large_dataset_generation_performance(self, sample_customer_data):
        """Test performance with large dataset generation."""
        
        import time
        
        # Create a larger training dataset
        large_training_data = pd.concat([sample_customer_data] * 3, ignore_index=True)
        
        model = GaussianCopula()
        
        # Test training time
        start_time = time.time()
        model.fit(large_training_data)
        training_time = time.time() - start_time
        
        assert training_time < 60, f"Training took {training_time} seconds, too slow"
        
        # Test generation time for large synthetic dataset
        start_time = time.time()
        synthetic_data = model.sample(5000)
        generation_time = time.time() - start_time
        
        assert generation_time < 30, f"Generation took {generation_time} seconds, too slow"
        assert synthetic_data.shape[0] == 5000

    def test_data_validation_constraints(self, sample_customer_data):
        """Test data validation with business constraints."""
        
        # Define business constraints
        constraints = [
            # Age should be between 18 and 80
            {'column': 'age', 'min': 18, 'max': 80},
            # Credit score should be between 300 and 850
            {'column': 'credit_score', 'min': 300, 'max': 850},
            # Account balance should be non-negative
            {'column': 'account_balance', 'min': 0},
        ]
        
        model = GaussianCopula()
        model.fit(sample_customer_data)
        synthetic_data = model.sample(1000)
        
        # Validate constraints
        for constraint in constraints:
            col = constraint['column']
            
            if 'min' in constraint:
                min_violations = (synthetic_data[col] < constraint['min']).sum()
                violation_rate = min_violations / len(synthetic_data)
                assert violation_rate < 0.05, f"Too many min violations in {col}: {violation_rate}"
            
            if 'max' in constraint:
                max_violations = (synthetic_data[col] > constraint['max']).sum()
                violation_rate = max_violations / len(synthetic_data)
                assert violation_rate < 0.05, f"Too many max violations in {col}: {violation_rate}"


@pytest.mark.sdv
@pytest.mark.performance
@pytest.mark.skipif(not HAS_SDV, reason="SDV not installed")
class TestSDVPerformance:
    """SDV performance and scalability tests."""

    def test_generation_performance_benchmarks(self, sample_customer_data):
        """Test generation performance against benchmarks."""
        
        import time
        
        model = GaussianCopula()
        model.fit(sample_customer_data)
        
        # Test different sample sizes
        sample_sizes = [100, 500, 1000, 2000]
        generation_times = []
        
        for size in sample_sizes:
            start_time = time.time()
            synthetic_data = model.sample(size)
            end_time = time.time()
            
            generation_time = end_time - start_time
            generation_times.append(generation_time)
            
            # Verify correct size
            assert synthetic_data.shape[0] == size
            
            # Performance benchmarks (adjust based on hardware)
            time_per_row = generation_time / size
            assert time_per_row < 0.01, f"Generation too slow: {time_per_row}s per row for size {size}"
        
        # Verify scaling is reasonable (shouldn't be exponential)
        for i in range(1, len(sample_sizes)):
            size_ratio = sample_sizes[i] / sample_sizes[i-1]
            time_ratio = generation_times[i] / generation_times[i-1]
            
            # Time ratio should not exceed size ratio by too much
            assert time_ratio < size_ratio * 2, f"Poor scaling: size ratio {size_ratio}, time ratio {time_ratio}"

    @pytest.mark.slow
    def test_memory_efficiency_large_datasets(self, sample_customer_data):
        """Test memory efficiency with large datasets."""
        
        import psutil
        import gc
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024
        
        # Create progressively larger datasets
        dataset_multipliers = [1, 2, 3, 4, 5]
        
        for multiplier in dataset_multipliers:
            # Clean up from previous iteration
            gc.collect()
            
            # Create larger dataset
            large_data = pd.concat([sample_customer_data] * multiplier, ignore_index=True)
            
            model = GaussianCopula()
            model.fit(large_data)
            
            # Generate synthetic data
            synthetic_data = model.sample(len(large_data))
            
            current_memory = process.memory_info().rss / 1024 / 1024
            memory_usage = current_memory - initial_memory
            
            # Memory usage should scale reasonably with data size
            expected_max_memory = 100 + (multiplier * 50)  # Base + scaling
            assert memory_usage < expected_max_memory, \
                f"Memory usage {memory_usage} MB too high for multiplier {multiplier}"
            
            # Clean up for next iteration
            del large_data, model, synthetic_data
            gc.collect()


@pytest.mark.sdv
@pytest.mark.integration  
@pytest.mark.skipif(not HAS_SDV, reason="SDV not installed")
class TestSDVIntegration:
    """SDV integration with multi-tenant pipeline tests."""

    def test_multi_tenant_data_generation(self, sample_customer_data):
        """Test SDV integration with multi-tenant data isolation."""
        
        # Simulate multi-tenant scenario
        tenants = ['tenant_a', 'tenant_b', 'tenant_c']
        
        # Create tenant-specific datasets
        tenant_datasets = {}
        tenant_models = {}
        
        for i, tenant in enumerate(tenants):
            # Create tenant-specific data variations
            tenant_data = sample_customer_data.copy()
            
            # Add tenant-specific variations
            tenant_data['tenant_id'] = tenant
            tenant_data['age'] += i * 5  # Age shift per tenant
            tenant_data['income'] *= (1 + i * 0.1)  # Income scaling per tenant
            
            tenant_datasets[tenant] = tenant_data
            
            # Train tenant-specific model
            model = GaussianCopula()
            model.fit(tenant_data.drop('tenant_id', axis=1))
            tenant_models[tenant] = model
        
        # Generate synthetic data for each tenant
        synthetic_datasets = {}
        for tenant in tenants:
            synthetic_data = tenant_models[tenant].sample(200)
            synthetic_data['tenant_id'] = tenant
            synthetic_datasets[tenant] = synthetic_data
        
        # Verify tenant isolation in synthetic data
        for tenant in tenants:
            tenant_synthetic = synthetic_datasets[tenant]
            tenant_original = tenant_datasets[tenant]
            
            # Check that synthetic data reflects tenant-specific patterns
            synthetic_mean_age = tenant_synthetic['age'].mean()
            original_mean_age = tenant_original['age'].mean()
            
            age_diff = abs(synthetic_mean_age - original_mean_age) / original_mean_age
            assert age_diff < 0.2, f"Tenant {tenant} age pattern not preserved: {age_diff}"

    def test_api_integration_data_export(self, trained_sdv_model):
        """Test integration with API export functionality."""
        
        # Simulate API request for data export
        export_formats = ['csv', 'json', 'excel']
        sample_sizes = [50, 100, 200]
        
        for format_type in export_formats:
            for sample_size in sample_sizes:
                # Generate synthetic data
                synthetic_data = trained_sdv_model.sample(sample_size)
                
                # Test export format
                if format_type == 'csv':
                    with tempfile.NamedTemporaryFile(mode='w+', suffix='.csv') as f:
                        synthetic_data.to_csv(f.name, index=False)
                        
                        # Verify file was created and is valid
                        exported_data = pd.read_csv(f.name)
                        assert len(exported_data) == sample_size
                
                elif format_type == 'json':
                    # Handle datetime columns for JSON
                    json_data = synthetic_data.copy()
                    for col in json_data.columns:
                        if pd.api.types.is_datetime64_any_dtype(json_data[col]):
                            json_data[col] = json_data[col].dt.strftime('%Y-%m-%d')
                    
                    with tempfile.NamedTemporaryFile(mode='w+', suffix='.json') as f:
                        json_data.to_json(f.name, orient='records')
                        
                        # Verify JSON is valid
                        with open(f.name, 'r') as read_f:
                            exported_data = json.load(read_f)
                        assert len(exported_data) == sample_size
                
                elif format_type == 'excel':
                    with tempfile.NamedTemporaryFile(suffix='.xlsx') as f:
                        synthetic_data.to_excel(f.name, index=False)
                        
                        # Verify Excel file is valid
                        exported_data = pd.read_excel(f.name)
                        assert len(exported_data) == sample_size

    def test_websocket_progress_integration(self, sample_customer_data):
        """Test integration with WebSocket progress updates."""
        
        progress_messages = []
        
        def mock_websocket_send(message):
            progress_messages.append(message)
        
        class WebSocketProgressModel:
            def __init__(self, websocket_send_func):
                self.model = GaussianCopula()
                self.websocket_send = websocket_send_func
            
            def fit_with_progress(self, data):
                self.websocket_send({'type': 'progress', 'stage': 'fitting', 'progress': 0})
                self.model.fit(data)
                self.websocket_send({'type': 'progress', 'stage': 'fitting', 'progress': 100})
            
            def sample_with_progress(self, num_samples):
                self.websocket_send({'type': 'progress', 'stage': 'generating', 'progress': 0})
                synthetic_data = self.model.sample(num_samples)
                self.websocket_send({'type': 'progress', 'stage': 'generating', 'progress': 100})
                self.websocket_send({'type': 'complete', 'samples_generated': len(synthetic_data)})
                return synthetic_data
        
        # Test WebSocket integration
        ws_model = WebSocketProgressModel(mock_websocket_send)
        ws_model.fit_with_progress(sample_customer_data)
        synthetic_data = ws_model.sample_with_progress(500)
        
        # Verify progress messages were sent
        assert len(progress_messages) >= 3
        assert any(msg.get('stage') == 'fitting' for msg in progress_messages)
        assert any(msg.get('stage') == 'generating' for msg in progress_messages)
        assert any(msg.get('type') == 'complete' for msg in progress_messages)
        
        # Verify data was generated
        assert len(synthetic_data) == 500

    def test_error_handling_integration(self, sample_customer_data):
        """Test error handling integration with the broader system."""
        
        error_logs = []
        
        def mock_error_logger(error_info):
            error_logs.append(error_info)
        
        class ErrorHandlingModel:
            def __init__(self, error_logger):
                self.model = GaussianCopula()
                self.error_logger = error_logger
            
            def safe_fit(self, data):
                try:
                    self.model.fit(data)
                    return True
                except Exception as e:
                    self.error_logger({
                        'type': 'fit_error',
                        'error': str(e),
                        'data_shape': data.shape
                    })
                    return False
            
            def safe_sample(self, num_samples):
                try:
                    return self.model.sample(num_samples)
                except Exception as e:
                    self.error_logger({
                        'type': 'sample_error',
                        'error': str(e),
                        'requested_samples': num_samples
                    })
                    return None
        
        # Test with valid data
        error_model = ErrorHandlingModel(mock_error_logger)
        success = error_model.safe_fit(sample_customer_data)
        assert success
        assert len(error_logs) == 0
        
        synthetic_data = error_model.safe_sample(100)
        assert synthetic_data is not None
        assert len(synthetic_data) == 100
        
        # Test with invalid data
        invalid_data = pd.DataFrame({'col1': [np.inf, np.inf, np.inf]})
        success = error_model.safe_fit(invalid_data)
        
        if not success:  # If it failed (expected)
            assert len(error_logs) > 0
            assert any(log['type'] == 'fit_error' for log in error_logs)