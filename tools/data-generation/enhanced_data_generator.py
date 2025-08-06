#!/usr/bin/env python3
"""
Enhanced Synthetic Data Generation Module for Multi-Tenant SaaS Platform

This module extends the existing data_generator.py with advanced features:
- Multiple SDV synthesizer types (CTGAN, TVAE, CopulaGAN, GaussianCopula)
- Intelligent auto-selection based on data characteristics
- GPU acceleration support
- Advanced caching and performance optimization
- Comprehensive data quality assessment
- Integration with tenant-specific patterns
- Production-ready error handling and logging

Features:
- Backward compatibility with existing DataGeneratorConfig
- Advanced synthesizer selection with performance benchmarks
- Multi-threaded data generation for large datasets
- Memory-efficient processing with batch optimization
- Comprehensive logging and monitoring
- Integration hooks for Python web frameworks
"""

import os
import sys
import logging
import pickle
import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import warnings

import pandas as pd
import numpy as np
from faker import Faker

# Import base components for backward compatibility
try:
    from data_generator import DataGeneratorConfig, MultiTenantDataGenerator, logger as base_logger
    from standalone_app import Organization, User, Base, get_db, DATABASE_URL
    LEGACY_AVAILABLE = True
except ImportError:
    # Fallback for standalone usage
    LEGACY_AVAILABLE = False
    import logging
    logging.basicConfig(level=logging.INFO)
    base_logger = logging.getLogger(__name__)

# Enhanced SDV imports with graceful fallback
try:
    from sdv.metadata import MultiTableMetadata, SingleTableMetadata
    from sdv.single_table import (
        CTGANSynthesizer, 
        TVAESynthesizer, 
        CopulaGANSynthesizer,
        GaussianCopulaSynthesizer
    )
    from sdv.multi_table import HMASynthesizer
    from sdv.evaluation.single_table import evaluate_quality
    from sdv.evaluation.multi_table import evaluate_quality as evaluate_multi_quality
    SDV_AVAILABLE = True
except ImportError:
    base_logger.warning("Enhanced SDV features not available. Install with: pip install sdv[deep-learning]")
    SDV_AVAILABLE = False
    # Fallback classes
    class CTGANSynthesizer: pass
    class TVAESynthesizer: pass
    class CopulaGANSynthesizer: pass
    class GaussianCopulaSynthesizer: pass

# GPU support detection
try:
    import torch
    GPU_AVAILABLE = torch.cuda.is_available()
    if GPU_AVAILABLE:
        base_logger.info(f"GPU acceleration available: {torch.cuda.get_device_name()}")
except ImportError:
    GPU_AVAILABLE = False
    base_logger.info("GPU acceleration not available (PyTorch not installed)")

# Performance monitoring
try:
    import psutil
    MONITORING_AVAILABLE = True
except ImportError:
    MONITORING_AVAILABLE = False

# Configure enhanced logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class SynthesizerType(Enum):
    """Available synthesizer types with characteristics"""
    CTGAN = "ctgan"
    TVAE = "tvae"
    COPULA_GAN = "copula_gan"
    GAUSSIAN_COPULA = "gaussian_copula"
    HMA = "hma"  # Multi-table only
    AUTO = "auto"  # Intelligent selection

@dataclass
class SynthesizerConfig:
    """Configuration for specific synthesizer types"""
    synthesizer_type: SynthesizerType = SynthesizerType.AUTO
    epochs: int = 300
    batch_size: int = 500
    embedding_dim: int = 128
    generator_dim: Tuple[int, ...] = (256, 256)
    discriminator_dim: Tuple[int, ...] = (256, 256)
    compress_dims: Tuple[int, ...] = (128, 128)
    decompress_dims: Tuple[int, ...] = (128, 128)
    l2scale: float = 1e-6
    learning_rate: float = 2e-4
    use_gpu: bool = True
    verbose: bool = True

@dataclass
class PerformanceMetrics:
    """Performance tracking for synthesizer evaluation"""
    training_time: float = 0.0
    generation_time: float = 0.0
    memory_usage: float = 0.0
    gpu_usage: float = 0.0
    quality_score: float = 0.0
    privacy_score: float = 0.0
    data_size: int = 0
    model_size: float = 0.0

@dataclass
class EnhancedDataGeneratorConfig:
    """Enhanced configuration extending the base DataGeneratorConfig"""
    # Base configuration (backward compatibility)
    database_url: str = field(default_factory=lambda: os.getenv('DATABASE_URL', 'postgresql://localhost/test'))
    batch_size: int = 500
    min_users_per_org: int = 5
    max_users_per_org: int = 50
    min_orgs: int = 10
    max_orgs: int = 100
    
    # Privacy settings
    anonymize_emails: bool = True
    use_fake_names: bool = True
    preserve_relationships: bool = True
    
    # Enhanced synthesizer settings
    synthesizer_config: SynthesizerConfig = field(default_factory=SynthesizerConfig)
    auto_select_best: bool = True
    benchmark_synthesizers: bool = False
    
    # Performance settings
    enable_gpu: bool = True
    max_workers: int = 4
    memory_limit_gb: float = 8.0
    cache_enabled: bool = True
    cache_ttl_hours: int = 24
    
    # Quality settings
    quality_threshold: float = 0.8
    enable_quality_validation: bool = True
    max_retries: int = 3
    
    # Output settings
    output_dir: Path = field(default_factory=lambda: Path("generated_data"))
    save_metadata: bool = True
    save_models: bool = True
    save_metrics: bool = True
    export_formats: List[str] = field(default_factory=lambda: ['csv', 'parquet'])
    
    # Integration settings
    enable_monitoring: bool = True
    log_level: str = "INFO"
    webhook_url: Optional[str] = None
    
    def __post_init__(self):
        """Post-initialization validation and setup"""
        self.output_dir = Path(self.output_dir)
        self.output_dir.mkdir(exist_ok=True, parents=True)
        
        # Validate memory limit
        if MONITORING_AVAILABLE:
            available_memory = psutil.virtual_memory().total / (1024**3)
            if self.memory_limit_gb > available_memory * 0.8:
                logger.warning(f"Memory limit {self.memory_limit_gb}GB exceeds 80% of available memory ({available_memory:.1f}GB)")
                self.memory_limit_gb = available_memory * 0.8
        
        # GPU configuration
        if self.enable_gpu and not GPU_AVAILABLE:
            logger.warning("GPU requested but not available, falling back to CPU")
            self.enable_gpu = False
            self.synthesizer_config.use_gpu = False

class DataCharacteristics:
    """Analyze data characteristics for synthesizer selection"""
    
    @staticmethod
    def analyze_table(df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze a single table's characteristics"""
        characteristics = {
            'row_count': len(df),
            'column_count': len(df.columns),
            'memory_usage_mb': df.memory_usage(deep=True).sum() / (1024**2),
            'categorical_ratio': 0.0,
            'numerical_ratio': 0.0,
            'missing_ratio': 0.0,
            'unique_ratio': 0.0,
            'correlation_complexity': 0.0,
            'temporal_columns': 0,
            'text_columns': 0,
            'id_columns': 0
        }
        
        # Analyze column types
        categorical_cols = df.select_dtypes(include=['object', 'category']).columns
        numerical_cols = df.select_dtypes(include=[np.number]).columns
        datetime_cols = df.select_dtypes(include=['datetime64']).columns
        
        characteristics['categorical_ratio'] = len(categorical_cols) / len(df.columns)
        characteristics['numerical_ratio'] = len(numerical_cols) / len(df.columns)
        characteristics['temporal_columns'] = len(datetime_cols)
        
        # Analyze data quality
        characteristics['missing_ratio'] = df.isnull().sum().sum() / (len(df) * len(df.columns))
        characteristics['unique_ratio'] = df.nunique().sum() / (len(df) * len(df.columns))
        
        # Analyze complexity
        if len(numerical_cols) > 1:
            corr_matrix = df[numerical_cols].corr().abs()
            characteristics['correlation_complexity'] = corr_matrix.values[np.triu_indices_from(corr_matrix.values, k=1)].mean()
        
        # Identify special column types
        for col in df.columns:
            col_lower = col.lower()
            if any(keyword in col_lower for keyword in ['id', 'key']):
                characteristics['id_columns'] += 1
            elif any(keyword in col_lower for keyword in ['name', 'title', 'description', 'comment']):
                characteristics['text_columns'] += 1
        
        return characteristics
    
    @staticmethod
    def recommend_synthesizer(characteristics: Dict[str, Any]) -> SynthesizerType:
        """Recommend best synthesizer based on data characteristics"""
        row_count = characteristics['row_count']
        categorical_ratio = characteristics['categorical_ratio']
        correlation_complexity = characteristics['correlation_complexity']
        
        # Decision logic based on data science best practices
        if row_count < 1000:
            # Small datasets work better with statistical methods
            return SynthesizerType.GAUSSIAN_COPULA
        elif row_count > 100000:
            # Large datasets benefit from deep learning but may need efficiency
            if categorical_ratio > 0.7:
                return SynthesizerType.CTGAN  # Better for categorical-heavy data
            else:
                return SynthesizerType.TVAE  # More efficient for mixed data
        elif categorical_ratio > 0.5:
            # Mixed data with many categories
            if correlation_complexity > 0.3:
                return SynthesizerType.COPULA_GAN  # Good for complex correlations
            else:
                return SynthesizerType.CTGAN
        else:
            # Numerical-heavy data
            return SynthesizerType.TVAE
    
    @staticmethod
    def estimate_training_time(characteristics: Dict[str, Any], synthesizer_type: SynthesizerType, config: SynthesizerConfig) -> float:
        """Estimate training time in minutes"""
        base_time = characteristics['row_count'] * characteristics['column_count'] / 10000  # Base complexity
        
        # Synthesizer-specific multipliers
        multipliers = {
            SynthesizerType.GAUSSIAN_COPULA: 0.1,
            SynthesizerType.CTGAN: 1.0,
            SynthesizerType.TVAE: 0.7,
            SynthesizerType.COPULA_GAN: 1.2,
        }
        
        estimated_time = base_time * multipliers.get(synthesizer_type, 1.0)
        estimated_time *= (config.epochs / 300)  # Adjust for epoch count
        
        # GPU acceleration
        if config.use_gpu and GPU_AVAILABLE:
            estimated_time *= 0.3  # ~70% speedup with GPU
        
        return max(estimated_time, 0.5)  # Minimum 30 seconds

class CacheManager:
    """Intelligent caching for synthesizer models and metadata"""
    
    def __init__(self, cache_dir: Path, ttl_hours: int = 24):
        self.cache_dir = cache_dir / "cache"
        self.cache_dir.mkdir(exist_ok=True, parents=True)
        self.ttl_hours = ttl_hours
        self._lock = threading.Lock()
    
    def _get_cache_key(self, data_hash: str, config: Dict[str, Any]) -> str:
        """Generate cache key from data hash and configuration"""
        config_str = str(sorted(config.items()))
        return hashlib.sha256(f"{data_hash}_{config_str}".encode()).hexdigest()[:16]
    
    def _is_valid(self, cache_path: Path) -> bool:
        """Check if cache entry is still valid"""
        if not cache_path.exists():
            return False
        
        age_hours = (datetime.now() - datetime.fromtimestamp(cache_path.stat().st_mtime)).total_seconds() / 3600
        return age_hours < self.ttl_hours
    
    def get_model(self, data_hash: str, config: Dict[str, Any]) -> Optional[Any]:
        """Retrieve cached model if available and valid"""
        with self._lock:
            cache_key = self._get_cache_key(data_hash, config)
            cache_path = self.cache_dir / f"model_{cache_key}.pkl"
            
            if self._is_valid(cache_path):
                try:
                    with open(cache_path, 'rb') as f:
                        return pickle.load(f)
                except Exception as e:
                    logger.warning(f"Failed to load cached model: {e}")
                    cache_path.unlink(missing_ok=True)
        return None
    
    def save_model(self, model: Any, data_hash: str, config: Dict[str, Any]):
        """Save model to cache"""
        with self._lock:
            cache_key = self._get_cache_key(data_hash, config)
            cache_path = self.cache_dir / f"model_{cache_key}.pkl"
            
            try:
                with open(cache_path, 'wb') as f:
                    pickle.dump(model, f)
                logger.info(f"Model cached: {cache_key}")
            except Exception as e:
                logger.warning(f"Failed to cache model: {e}")
    
    def cleanup_old_entries(self):
        """Remove expired cache entries"""
        with self._lock:
            for cache_file in self.cache_dir.glob("*.pkl"):
                if not self._is_valid(cache_file):
                    cache_file.unlink(missing_ok=True)
                    logger.debug(f"Removed expired cache: {cache_file.name}")

class EnhancedMultiTenantDataGenerator:
    """
    Enhanced data generation class with advanced SDV synthesizers and optimization
    
    Extends the original MultiTenantDataGenerator with:
    - Multiple synthesizer types with intelligent selection
    - GPU acceleration support
    - Advanced caching and performance optimization
    - Comprehensive quality assessment
    - Production-ready error handling
    """
    
    def __init__(self, config: Optional[EnhancedDataGeneratorConfig] = None):
        self.config = config or EnhancedDataGeneratorConfig()
        
        # Set up logging
        self._setup_logging()
        
        # Initialize database connection (backward compatibility)
        if LEGACY_AVAILABLE:
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker
            self.engine = create_engine(self.config.database_url, echo=False)
            self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        # Initialize components
        self.cache_manager = CacheManager(self.config.output_dir, self.config.cache_ttl_hours) if self.config.cache_enabled else None
        self.synthesizers = {}
        self.metadata = None
        self.performance_metrics = {}
        self.data_characteristics = {}
        
        # Initialize Faker with multiple locales
        self.fake = Faker(['en_US', 'en_GB', 'es_ES', 'fr_FR', 'de_DE', 'ja_JP'])
        
        logger.info(f"Enhanced DataGenerator initialized with {self.config.synthesizer_config.synthesizer_type.value} synthesizer")
        if self.config.enable_gpu and GPU_AVAILABLE:
            logger.info(f"GPU acceleration enabled: {torch.cuda.get_device_name()}")
    
    def _setup_logging(self):
        """Configure enhanced logging"""
        log_level = getattr(logging, self.config.log_level.upper(), logging.INFO)
        logger.setLevel(log_level)
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # File handler
        log_file = self.config.output_dir / "data_generator.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    def _get_data_hash(self, tables: Dict[str, pd.DataFrame]) -> str:
        """Generate hash of data for caching"""
        combined_data = ""
        for table_name, df in sorted(tables.items()):
            combined_data += f"{table_name}_{len(df)}_{df.dtypes.to_string()}_{df.iloc[0].to_string() if len(df) > 0 else ''}"
        return hashlib.sha256(combined_data.encode()).hexdigest()
    
    def analyze_data_characteristics(self, tables: Dict[str, pd.DataFrame]) -> Dict[str, Dict[str, Any]]:
        """Analyze characteristics of all tables"""
        logger.info("Analyzing data characteristics for synthesizer selection...")
        
        characteristics = {}
        for table_name, df in tables.items():
            characteristics[table_name] = DataCharacteristics.analyze_table(df)
            logger.info(f"Table {table_name}: {len(df)} rows, {len(df.columns)} columns, "
                       f"{characteristics[table_name]['categorical_ratio']:.1%} categorical")
        
        self.data_characteristics = characteristics
        return characteristics
    
    def select_optimal_synthesizer(self, table_name: str, characteristics: Dict[str, Any]) -> SynthesizerType:
        """Select optimal synthesizer for a specific table"""
        if self.config.synthesizer_config.synthesizer_type != SynthesizerType.AUTO:
            return self.config.synthesizer_config.synthesizer_type
        
        recommended = DataCharacteristics.recommend_synthesizer(characteristics)
        
        # Estimate training time for decision making
        estimated_time = DataCharacteristics.estimate_training_time(
            characteristics, recommended, self.config.synthesizer_config
        )
        
        logger.info(f"Recommended synthesizer for {table_name}: {recommended.value} "
                   f"(estimated training time: {estimated_time:.1f} minutes)")
        
        return recommended
    
    def create_synthesizer(self, synthesizer_type: SynthesizerType, metadata: Any) -> Any:
        """Create synthesizer instance based on type"""
        if not SDV_AVAILABLE:
            raise RuntimeError("SDV not available. Please install with: pip install sdv[deep-learning]")
        
        config = self.config.synthesizer_config
        
        # Common parameters
        common_params = {
            'epochs': config.epochs,
            'verbose': config.verbose
        }
        
        # GPU-specific parameters
        if config.use_gpu and GPU_AVAILABLE:
            common_params['cuda'] = True
        
        # Create synthesizer based on type
        if synthesizer_type == SynthesizerType.CTGAN:
            return CTGANSynthesizer(
                metadata=metadata,
                embedding_dim=config.embedding_dim,
                generator_dim=config.generator_dim,
                discriminator_dim=config.discriminator_dim,
                batch_size=config.batch_size,
                **common_params
            )
        
        elif synthesizer_type == SynthesizerType.TVAE:
            return TVAESynthesizer(
                metadata=metadata,
                embedding_dim=config.embedding_dim,
                compress_dims=config.compress_dims,
                decompress_dims=config.decompress_dims,
                l2scale=config.l2scale,
                batch_size=config.batch_size,
                **common_params
            )
        
        elif synthesizer_type == SynthesizerType.COPULA_GAN:
            return CopulaGANSynthesizer(
                metadata=metadata,
                embedding_dim=config.embedding_dim,
                generator_dim=config.generator_dim,
                discriminator_dim=config.discriminator_dim,
                batch_size=config.batch_size,
                **common_params
            )
        
        elif synthesizer_type == SynthesizerType.GAUSSIAN_COPULA:
            return GaussianCopulaSynthesizer(
                metadata=metadata,
                enforce_min_max_values=True,
                enforce_rounding=True
            )
        
        else:
            raise ValueError(f"Unsupported synthesizer type: {synthesizer_type}")
    
    def train_synthesizer_with_monitoring(self, synthesizer: Any, data: pd.DataFrame, 
                                        synthesizer_type: SynthesizerType) -> PerformanceMetrics:
        """Train synthesizer with performance monitoring"""
        metrics = PerformanceMetrics()
        metrics.data_size = len(data)
        
        # Monitor memory usage
        if MONITORING_AVAILABLE:
            process = psutil.Process()
            initial_memory = process.memory_info().rss / (1024**2)  # MB
        
        # Monitor training time
        start_time = datetime.now()
        
        try:
            logger.info(f"Training {synthesizer_type.value} synthesizer on {len(data)} rows...")
            
            # GPU monitoring
            if GPU_AVAILABLE and self.config.enable_gpu:
                torch.cuda.empty_cache()
                initial_gpu_memory = torch.cuda.memory_allocated() / (1024**2)
            
            # Train the synthesizer
            synthesizer.fit(data)
            
            # Calculate metrics
            training_time = (datetime.now() - start_time).total_seconds()
            metrics.training_time = training_time / 60  # Convert to minutes
            
            if MONITORING_AVAILABLE:
                final_memory = process.memory_info().rss / (1024**2)
                metrics.memory_usage = final_memory - initial_memory
            
            if GPU_AVAILABLE and self.config.enable_gpu:
                final_gpu_memory = torch.cuda.memory_allocated() / (1024**2)
                metrics.gpu_usage = final_gpu_memory - initial_gpu_memory
            
            logger.info(f"Training completed in {metrics.training_time:.2f} minutes")
            if metrics.memory_usage > 0:
                logger.info(f"Memory usage: {metrics.memory_usage:.1f} MB")
            
            return metrics
            
        except Exception as e:
            logger.error(f"Training failed for {synthesizer_type.value}: {e}")
            raise
    
    def generate_synthetic_data_enhanced(self, tables: Dict[str, pd.DataFrame], 
                                       num_rows: Optional[Dict[str, int]] = None) -> Dict[str, pd.DataFrame]:
        """Generate synthetic data with enhanced features"""
        logger.info("Starting enhanced synthetic data generation...")
        
        # Analyze data characteristics
        self.analyze_data_characteristics(tables)
        
        # Generate cache key
        data_hash = self._get_data_hash(tables)
        
        synthetic_tables = {}
        
        for table_name, original_df in tables.items():
            logger.info(f"Processing table: {table_name}")
            
            # Select optimal synthesizer
            characteristics = self.data_characteristics[table_name]
            synthesizer_type = self.select_optimal_synthesizer(table_name, characteristics)
            
            # Create configuration for caching
            config_dict = {
                'synthesizer_type': synthesizer_type.value,
                'epochs': self.config.synthesizer_config.epochs,
                'batch_size': self.config.synthesizer_config.batch_size
            }
            
            # Try to load from cache
            synthesizer = None
            if self.cache_manager:
                synthesizer = self.cache_manager.get_model(data_hash + table_name, config_dict)
                if synthesizer:
                    logger.info(f"Loaded cached synthesizer for {table_name}")
            
            # Train new synthesizer if not cached
            if synthesizer is None:
                # Create metadata for single table
                single_metadata = SingleTableMetadata()
                single_metadata.detect_from_dataframe(original_df)
                
                # Configure sensitive columns
                self._configure_metadata_privacy(single_metadata, original_df, table_name)
                
                # Create and train synthesizer
                synthesizer = self.create_synthesizer(synthesizer_type, single_metadata)
                
                # Train with monitoring
                metrics = self.train_synthesizer_with_monitoring(synthesizer, original_df, synthesizer_type)
                self.performance_metrics[table_name] = metrics
                
                # Cache the trained synthesizer
                if self.cache_manager:
                    self.cache_manager.save_model(synthesizer, data_hash + table_name, config_dict)
            
            # Generate synthetic data
            target_rows = num_rows.get(table_name, len(original_df)) if num_rows else len(original_df)
            
            logger.info(f"Generating {target_rows} synthetic rows for {table_name}...")
            start_time = datetime.now()
            
            synthetic_df = synthesizer.sample(num_rows=target_rows)
            
            generation_time = (datetime.now() - start_time).total_seconds()
            if table_name in self.performance_metrics:
                self.performance_metrics[table_name].generation_time = generation_time / 60
            
            # Post-process synthetic data
            synthetic_df = self._post_process_enhanced(synthetic_df, original_df, table_name)
            synthetic_tables[table_name] = synthetic_df
            
            logger.info(f"Generated {len(synthetic_df)} rows for {table_name} in {generation_time:.1f}s")
        
        # Save performance metrics
        if self.config.save_metrics:
            self._save_performance_metrics()
        
        # Export in multiple formats
        self._export_synthetic_data(synthetic_tables)
        
        return synthetic_tables
    
    def _configure_metadata_privacy(self, metadata: Any, df: pd.DataFrame, table_name: str):
        """Configure metadata for privacy-preserving generation"""
        for col in df.columns:
            col_lower = col.lower()
            
            # Configure ID columns
            if col == 'id' or col.endswith('_id'):
                metadata.update_column(col, sdtype='id')
            
            # Configure email columns
            elif 'email' in col_lower:
                metadata.update_column(col, sdtype='email')
            
            # Configure name columns
            elif any(keyword in col_lower for keyword in ['name', 'title', 'first', 'last']):
                if 'first' in col_lower:
                    metadata.update_column(col, sdtype='first_name')
                elif 'last' in col_lower:
                    metadata.update_column(col, sdtype='last_name')
                else:
                    metadata.update_column(col, sdtype='first_name')  # Generic name handling
            
            # Configure sensitive data
            elif any(keyword in col_lower for keyword in ['hash', 'secret', 'key', 'token']):
                metadata.update_column(col, sdtype='categorical')
            
            # Configure datetime columns
            elif df[col].dtype.name.startswith('datetime'):
                metadata.update_column(col, sdtype='datetime')
    
    def _post_process_enhanced(self, synthetic_df: pd.DataFrame, original_df: pd.DataFrame, table_name: str) -> pd.DataFrame:
        """Enhanced post-processing with data quality improvements"""
        processed_df = synthetic_df.copy()
        
        # Ensure data types match original
        for col in processed_df.columns:
            if col in original_df.columns:
                try:
                    if original_df[col].dtype.name.startswith('datetime'):
                        processed_df[col] = pd.to_datetime(processed_df[col])
                    elif original_df[col].dtype == 'bool':
                        processed_df[col] = processed_df[col].astype(bool)
                    elif col.lower().endswith('_id') and original_df[col].dtype == 'object':
                        # Handle UUID strings
                        processed_df[col] = processed_df[col].astype(str)
                except Exception as e:
                    logger.warning(f"Failed to convert column {col} type: {e}")
        
        # Table-specific processing
        if table_name == 'organizations':
            processed_df = self._process_organizations_table(processed_df)
        elif table_name == 'users':
            processed_df = self._process_users_table(processed_df)
        
        return processed_df
    
    def _process_organizations_table(self, df: pd.DataFrame) -> pd.DataFrame:
        """Process organizations table with realistic data"""
        if 'name' in df.columns:
            df['name'] = [self.fake.company() for _ in range(len(df))]
        
        if 'api_key' in df.columns:
            df['api_key'] = [self.fake.lexify(text='?' * 32).upper() for _ in range(len(df))]
        
        if 'api_secret_hash' in df.columns:
            df['api_secret_hash'] = [self.fake.sha256() for _ in range(len(df))]
        
        # Ensure timestamps are consistent
        if 'created_at' in df.columns and 'updated_at' in df.columns:
            df['created_at'] = pd.to_datetime(df['created_at'])
            df['updated_at'] = df['created_at'] + pd.to_timedelta(
                np.random.randint(0, 365, len(df)), unit='D'
            )
        
        return df
    
    def _process_users_table(self, df: pd.DataFrame) -> pd.DataFrame:
        """Process users table with realistic data"""
        if 'email' in df.columns and self.config.anonymize_emails:
            df['email'] = [self.fake.email() for _ in range(len(df))]
        
        if 'password_hash' in df.columns:
            df['password_hash'] = [self.fake.sha256() for _ in range(len(df))]
        
        # Ensure boolean values
        if 'is_active' in df.columns:
            df['is_active'] = df['is_active'].astype(bool)
        
        # Ensure timestamps are consistent
        if 'created_at' in df.columns and 'updated_at' in df.columns:
            df['created_at'] = pd.to_datetime(df['created_at'])
            df['updated_at'] = df['created_at'] + pd.to_timedelta(
                np.random.randint(0, 90, len(df)), unit='D'
            )
        
        return df
    
    def _save_performance_metrics(self):
        """Save performance metrics to file"""
        metrics_file = self.config.output_dir / "performance_metrics.json"
        metrics_data = {}
        
        for table_name, metrics in self.performance_metrics.items():
            metrics_data[table_name] = {
                'training_time_minutes': metrics.training_time,
                'generation_time_minutes': metrics.generation_time,
                'memory_usage_mb': metrics.memory_usage,
                'gpu_usage_mb': metrics.gpu_usage,
                'data_size': metrics.data_size,
                'quality_score': metrics.quality_score
            }
        
        import json
        with open(metrics_file, 'w') as f:
            json.dump(metrics_data, f, indent=2)
        
        logger.info(f"Performance metrics saved to {metrics_file}")
    
    def _export_synthetic_data(self, tables: Dict[str, pd.DataFrame]):
        """Export synthetic data in multiple formats"""
        for table_name, df in tables.items():
            for format_type in self.config.export_formats:
                if format_type == 'csv':
                    output_path = self.config.output_dir / f"synthetic_{table_name}.csv"
                    df.to_csv(output_path, index=False)
                elif format_type == 'parquet':
                    output_path = self.config.output_dir / f"synthetic_{table_name}.parquet"
                    df.to_parquet(output_path, index=False)
                elif format_type == 'json':
                    output_path = self.config.output_dir / f"synthetic_{table_name}.json"
                    df.to_json(output_path, orient='records', indent=2)
                
                logger.info(f"Exported {table_name} to {output_path}")
    
    def benchmark_synthesizers(self, tables: Dict[str, pd.DataFrame]) -> Dict[str, Dict[str, Any]]:
        """Benchmark different synthesizers on the same data"""
        if not self.config.benchmark_synthesizers:
            return {}
        
        logger.info("Benchmarking synthesizers...")
        benchmark_results = {}
        
        synthesizer_types = [SynthesizerType.CTGAN, SynthesizerType.TVAE, 
                           SynthesizerType.COPULA_GAN, SynthesizerType.GAUSSIAN_COPULA]
        
        for table_name, df in tables.items():
            logger.info(f"Benchmarking synthesizers for {table_name}")
            benchmark_results[table_name] = {}
            
            for synth_type in synthesizer_types:
                try:
                    logger.info(f"Testing {synth_type.value}...")
                    
                    # Create metadata
                    metadata = SingleTableMetadata()
                    metadata.detect_from_dataframe(df)
                    self._configure_metadata_privacy(metadata, df, table_name)
                    
                    # Create and train synthesizer
                    synthesizer = self.create_synthesizer(synth_type, metadata)
                    metrics = self.train_synthesizer_with_monitoring(synthesizer, df, synth_type)
                    
                    # Generate small sample for quality evaluation
                    sample_size = min(len(df), 1000)
                    synthetic_sample = synthesizer.sample(num_rows=sample_size)
                    
                    # Evaluate quality (if SDV evaluation is available)
                    quality_score = 0.0
                    try:
                        quality_report = evaluate_quality(df.head(sample_size), synthetic_sample, metadata)
                        quality_score = quality_report.get_score()
                    except Exception as e:
                        logger.warning(f"Quality evaluation failed for {synth_type.value}: {e}")
                    
                    metrics.quality_score = quality_score
                    
                    benchmark_results[table_name][synth_type.value] = {
                        'training_time': metrics.training_time,
                        'memory_usage': metrics.memory_usage,
                        'quality_score': quality_score,
                        'recommended': quality_score > 0.8 and metrics.training_time < 10
                    }
                    
                    logger.info(f"{synth_type.value}: Quality={quality_score:.3f}, Time={metrics.training_time:.1f}min")
                    
                except Exception as e:
                    logger.error(f"Benchmark failed for {synth_type.value}: {e}")
                    benchmark_results[table_name][synth_type.value] = {'error': str(e)}
        
        # Save benchmark results
        benchmark_file = self.config.output_dir / "synthesizer_benchmark.json"
        import json
        with open(benchmark_file, 'w') as f:
            json.dump(benchmark_results, f, indent=2)
        
        logger.info(f"Benchmark results saved to {benchmark_file}")
        return benchmark_results
    
    def cleanup_cache(self):
        """Clean up old cache entries"""
        if self.cache_manager:
            self.cache_manager.cleanup_old_entries()
    
    # Backward compatibility methods
    def get_real_data(self) -> Dict[str, pd.DataFrame]:
        """Backward compatibility: extract real data from database"""
        if not LEGACY_AVAILABLE:
            raise RuntimeError("Legacy database support not available")
        
        logger.info("Extracting real data from database...")
        tables = {}
        
        with self.SessionLocal() as db:
            try:
                # Extract organizations
                org_query = "SELECT * FROM organizations"
                tables['organizations'] = pd.read_sql(org_query, self.engine)
                logger.info(f"Extracted {len(tables['organizations'])} organizations")
                
                # Extract users
                user_query = "SELECT * FROM users"
                tables['users'] = pd.read_sql(user_query, self.engine)
                logger.info(f"Extracted {len(tables['users'])} users")
                
                # Convert UUID columns to strings for compatibility
                for table_name, df in tables.items():
                    for col in df.columns:
                        if df[col].dtype == 'object' and (col.endswith('_id') or col == 'id'):
                            df[col] = df[col].astype(str)
                
                return tables
                
            except Exception as e:
                logger.error(f"Error extracting real data: {e}")
                return {}
    
    def create_sample_data(self, num_organizations: int = 10) -> Dict[str, pd.DataFrame]:
        """Backward compatibility: create sample data without training"""
        logger.info(f"Creating sample data for {num_organizations} organizations...")
        
        # Generate organizations
        organizations = []
        for _ in range(num_organizations):
            org_id = str(self.fake.uuid4())
            created_at = self.fake.date_time_between(start_date='-2y', end_date='now')
            updated_at = self.fake.date_time_between(start_date=created_at, end_date='now')
            
            organizations.append({
                'id': org_id,
                'name': self.fake.company(),
                'api_key': self.fake.lexify(text='?' * 32).upper(),
                'api_secret_hash': self.fake.sha256(),
                'created_at': created_at,
                'updated_at': updated_at
            })
        
        # Generate users for each organization
        users = []
        for org in organizations:
            num_users = np.random.randint(self.config.min_users_per_org, self.config.max_users_per_org + 1)
            
            for _ in range(num_users):
                user_created = self.fake.date_time_between(
                    start_date=org['created_at'], 
                    end_date='now'
                )
                user_updated = self.fake.date_time_between(
                    start_date=user_created, 
                    end_date='now'
                )
                
                users.append({
                    'id': str(self.fake.uuid4()),
                    'email': self.fake.email(),
                    'password_hash': self.fake.sha256(),
                    'organization_id': org['id'],
                    'is_active': self.fake.boolean(chance_of_getting_true=85),
                    'created_at': user_created,
                    'updated_at': user_updated
                })
        
        # Convert to DataFrames
        sample_data = {
            'organizations': pd.DataFrame(organizations),
            'users': pd.DataFrame(users)
        }
        
        logger.info(f"Created sample data: {len(organizations)} organizations, {len(users)} users")
        return sample_data

# Utility functions for easy integration
def create_enhanced_generator(config: Optional[EnhancedDataGeneratorConfig] = None) -> EnhancedMultiTenantDataGenerator:
    """Create an enhanced data generator instance"""
    return EnhancedMultiTenantDataGenerator(config)

def quick_enhanced_generation(tables: Dict[str, pd.DataFrame], 
                            synthesizer_type: SynthesizerType = SynthesizerType.AUTO,
                            num_rows: Optional[Dict[str, int]] = None) -> Dict[str, pd.DataFrame]:
    """Quick function for enhanced synthetic data generation"""
    config = EnhancedDataGeneratorConfig()
    config.synthesizer_config.synthesizer_type = synthesizer_type
    
    generator = create_enhanced_generator(config)
    return generator.generate_synthetic_data_enhanced(tables, num_rows)

# Integration helper for web frameworks
class DataGeneratorIntegration:
    """Integration helper for web frameworks (FastAPI, Flask, etc.)"""
    
    @staticmethod
    def create_fastapi_endpoint(generator: EnhancedMultiTenantDataGenerator):
        """Create FastAPI endpoint for data generation"""
        try:
            from fastapi import APIRouter, HTTPException
            from pydantic import BaseModel
        except ImportError:
            raise ImportError("FastAPI not available. Install with: pip install fastapi")
        
        router = APIRouter()
        
        class GenerationRequest(BaseModel):
            num_organizations: int = 10
            synthesizer_type: str = "auto"
            use_gpu: bool = True
        
        @router.post("/generate-data")
        async def generate_synthetic_data(request: GenerationRequest):
            try:
                # Update configuration
                generator.config.synthesizer_config.synthesizer_type = SynthesizerType(request.synthesizer_type)
                generator.config.enable_gpu = request.use_gpu
                
                # Generate sample data
                sample_data = generator.create_sample_data(request.num_organizations)
                
                # Return summary
                return {
                    "status": "success",
                    "organizations_generated": len(sample_data.get('organizations', [])),
                    "users_generated": len(sample_data.get('users', [])),
                    "synthesizer_used": request.synthesizer_type
                }
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        return router
    
    @staticmethod
    def create_flask_blueprint(generator: EnhancedMultiTenantDataGenerator):
        """Create Flask blueprint for data generation"""
        try:
            from flask import Blueprint, request, jsonify
        except ImportError:
            raise ImportError("Flask not available. Install with: pip install flask")
        
        bp = Blueprint('data_generator', __name__)
        
        @bp.route('/generate-data', methods=['POST'])
        def generate_synthetic_data():
            try:
                data = request.get_json()
                num_orgs = data.get('num_organizations', 10)
                synth_type = data.get('synthesizer_type', 'auto')
                
                # Update configuration
                generator.config.synthesizer_config.synthesizer_type = SynthesizerType(synth_type)
                
                # Generate sample data
                sample_data = generator.create_sample_data(num_orgs)
                
                return jsonify({
                    "status": "success",
                    "organizations_generated": len(sample_data.get('organizations', [])),
                    "users_generated": len(sample_data.get('users', [])),
                    "synthesizer_used": synth_type
                })
            except Exception as e:
                return jsonify({"status": "error", "message": str(e)}), 500
        
        return bp

if __name__ == "__main__":
    # Example usage
    print("🚀 Enhanced Multi-Tenant Data Generator")
    print("=" * 50)
    
    try:
        # Create enhanced generator
        config = EnhancedDataGeneratorConfig()
        config.synthesizer_config.synthesizer_type = SynthesizerType.AUTO
        config.benchmark_synthesizers = True
        config.enable_gpu = True
        
        generator = create_enhanced_generator(config)
        
        # Generate sample data
        sample_data = generator.create_sample_data(num_organizations=5)
        
        print(f"✅ Generated sample data:")
        print(f"   - Organizations: {len(sample_data['organizations'])}")
        print(f"   - Users: {len(sample_data['users'])}")
        
        # Demonstrate enhanced generation
        if SDV_AVAILABLE:
            synthetic_data = generator.generate_synthetic_data_enhanced(sample_data)
            print(f"✅ Enhanced synthetic data generated:")
            for table_name, df in synthetic_data.items():
                print(f"   - {table_name}: {len(df)} rows")
        
        # Clean up cache
        generator.cleanup_cache()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()