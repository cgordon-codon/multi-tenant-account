# Enhanced Synthetic Data Generation Suite

A comprehensive synthetic data generation suite built on top of the existing `data_generator.py`, featuring advanced synthesizers, quality validation, multi-tenant patterns, and an interactive CLI.

## 🚀 Features

### Advanced Synthesizer Selection
- **CTGAN**: Best for categorical-heavy data
- **TVAE**: Efficient for mixed data types with GPU acceleration
- **CopulaGAN**: Superior correlation preservation
- **Gaussian Copula**: Fast statistical method for small datasets
- **Intelligent Auto-Selection**: Automatically chooses optimal synthesizer based on data characteristics

### Data Quality Assessment
- Statistical similarity validation using KS tests and Chi-square tests
- Privacy preservation assessment with distance-based analysis
- Data utility measurement using ML task performance
- Comprehensive quality scoring and reporting
- Visual quality assessment with matplotlib/seaborn

### Multi-Tenant SaaS Patterns
- Subscription lifecycle management (trial, active, expired, cancelled)
- Realistic billing and payment patterns
- API usage logs with rate limiting and quota patterns
- Comprehensive audit logs for compliance (GDPR, SOC2)
- Feature usage patterns based on subscription tiers

### Interactive CLI
- Wizard-driven data generation
- Real-time progress monitoring with Rich
- Quality assessment tools
- Configuration management
- Batch processing capabilities

## 📦 Installation

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **For GPU acceleration (optional but recommended):**
```bash
# CUDA support for PyTorch
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

## 🎯 Quick Start

### 1. Interactive CLI (Recommended)

```bash
# Start the interactive wizard
python sdv_cli.py wizard

# Non-interactive generation
python sdv_cli.py generate --num-orgs 50 --synthesizer ctgan --gpu

# Quality validation
python sdv_cli.py validate --real-data real.csv --synthetic-data synthetic.csv

# Multi-tenant patterns only
python sdv_cli.py patterns --num-orgs 20 --num-days 180
```

### 2. Programmatic Usage

#### Basic Enhanced Generation
```python
from enhanced_data_generator import create_enhanced_generator, EnhancedDataGeneratorConfig, SynthesizerType

# Create configuration
config = EnhancedDataGeneratorConfig()
config.synthesizer_config.synthesizer_type = SynthesizerType.CTGAN
config.enable_gpu = True
config.quality_threshold = 0.8

# Create generator
generator = create_enhanced_generator(config)

# Generate sample data
sample_data = generator.create_sample_data(num_organizations=100)

# Enhanced synthetic generation
synthetic_data = generator.generate_synthetic_data_enhanced(sample_data)
```

#### Quality Assessment
```python
from data_quality_validator import DataQualityValidator

# Create validator
validator = DataQualityValidator(output_dir="quality_reports", enable_plots=True)

# Validate data quality
report = validator.validate_single_table(real_data, synthetic_data, "users")

print(f"Overall Quality Score: {report.overall_score:.3f}")
print(f"Privacy Level: {report.privacy_level.value}")
```

#### Multi-Tenant Patterns
```python
from tenant_patterns import MultiTenantPatternGenerator, TenantPatternConfig

# Create configuration
config = TenantPatternConfig()
config.api_rate_limits = {'free': 1000, 'pro': 100000}
config.trial_duration_days = 14

# Generate patterns
generator = MultiTenantPatternGenerator(config)
patterns = generator.generate_all_tenant_patterns(organizations, users, num_days=90)

# Available patterns:
# - subscriptions
# - billing_records  
# - api_usage_logs
# - audit_logs
# - feature_usage
```

## 🏗️ Architecture

### Enhanced Data Generator (`enhanced_data_generator.py`)
- **Intelligent Synthesizer Selection**: Analyzes data characteristics to recommend optimal synthesizer
- **GPU Acceleration**: Automatic CUDA detection and utilization
- **Advanced Caching**: Thread-safe model caching with TTL
- **Performance Monitoring**: Real-time metrics tracking
- **Backward Compatibility**: Seamless integration with existing `data_generator.py`

### Data Quality Validator (`data_quality_validator.py`)
- **Statistical Validation**: KS tests, Chi-square, Jensen-Shannon divergence
- **Privacy Assessment**: Distance-based record similarity analysis
- **Utility Measurement**: ML model performance comparison
- **Visual Reports**: Comprehensive quality visualization
- **Multi-table Support**: Batch validation capabilities

### Tenant Patterns Generator (`tenant_patterns.py`)
- **Subscription Management**: Complete SaaS subscription lifecycle
- **Financial Patterns**: Realistic billing, payments, and revenue data
- **Usage Analytics**: API calls, feature usage, and activity patterns
- **Compliance Logs**: GDPR-compliant audit trails
- **Temporal Dependencies**: Realistic time-based relationships

### Interactive CLI (`sdv_cli.py`)
- **Rich UI**: Beautiful terminal interface with progress bars
- **Wizard Mode**: Step-by-step guided generation
- **Configuration Management**: Persistent user preferences
- **Batch Operations**: Efficient large-scale processing
- **Analysis Tools**: Built-in data analysis and benchmarking

## 🔧 Configuration

### Synthesizer Configuration
```python
from enhanced_data_generator import SynthesizerConfig, SynthesizerType

config = SynthesizerConfig(
    synthesizer_type=SynthesizerType.CTGAN,
    epochs=500,
    batch_size=1000,
    use_gpu=True,
    learning_rate=2e-4
)
```

### Quality Thresholds
```python
config = EnhancedDataGeneratorConfig()
config.quality_threshold = 0.8          # Minimum acceptable quality
config.enable_quality_validation = True
config.max_retries = 3                  # Retries if quality is low
```

### Multi-Tenant Configuration
```python
from tenant_patterns import TenantPatternConfig

config = TenantPatternConfig(
    trial_duration_days=14,
    subscription_churn_rate=0.05,
    api_rate_limits={'free': 1000, 'pro': 100000},
    gdpr_compliant=True
)
```

## 📊 Quality Metrics

The quality validator provides comprehensive assessment:

- **Statistical Similarity** (0.0-1.0): KS tests for numerical, Chi-square for categorical
- **Column Shapes** (0.0-1.0): Distribution preservation using Wasserstein distance
- **Column Pair Trends** (0.0-1.0): Correlation and mutual information preservation
- **Privacy Preservation** (0.0-1.0): Distance-based privacy risk assessment
- **Data Utility** (0.0-1.0): ML model performance comparison
- **Overall Score** (0.0-1.0): Weighted average of all metrics

### Privacy Levels
- **SAFE**: < 0.3 similarity to real records
- **LOW_RISK**: 0.3-0.5 similarity  
- **MEDIUM_RISK**: 0.5-0.8 similarity
- **HIGH_RISK**: > 0.8 similarity

## 🏢 Multi-Tenant Data Patterns

### Generated Tables
1. **subscriptions**: Subscription lifecycle with tiers and billing cycles
2. **billing_records**: Payment processing with realistic failure rates
3. **api_usage_logs**: Usage patterns with rate limiting and peak hours  
4. **audit_logs**: Comprehensive event tracking for compliance
5. **feature_usage**: Feature adoption based on subscription tiers

### Realistic Patterns
- **Temporal Dependencies**: Events follow realistic time relationships
- **Business Logic**: Subscription upgrades, payment failures, feature adoption
- **Compliance Ready**: GDPR-compliant data retention and anonymization
- **Scalable**: Configurable data volumes and time ranges

## 🚀 Performance Optimization

### GPU Acceleration
- Automatic CUDA detection and utilization
- 3-5x faster training for large datasets
- Memory management and optimization

### Caching Strategy
- Thread-safe model caching with SHA-256 hashing
- TTL-based cache expiration
- Automatic cleanup of expired entries

### Memory Management
- Configurable memory limits with automatic scaling
- Batch processing for large datasets
- Resource monitoring and alerts

## 🔗 Integration

### FastAPI Integration
```python
from enhanced_data_generator import DataGeneratorIntegration

# Create FastAPI router
generator = create_enhanced_generator()
router = DataGeneratorIntegration.create_fastapi_endpoint(generator)

# Add to your FastAPI app
app.include_router(router, prefix="/api/data-generation")
```

### Flask Integration
```python
from enhanced_data_generator import DataGeneratorIntegration

# Create Flask blueprint
generator = create_enhanced_generator()
bp = DataGeneratorIntegration.create_flask_blueprint(generator)

# Register with your Flask app
app.register_blueprint(bp, url_prefix='/api/data-generation')
```

## 📈 Benchmarking

Compare synthesizer performance:

```bash
# CLI benchmarking
python sdv_cli.py benchmark

# Programmatic benchmarking
config = EnhancedDataGeneratorConfig()
config.benchmark_synthesizers = True
generator = create_enhanced_generator(config)
results = generator.benchmark_synthesizers(sample_data)
```

## 🛡️ Security and Privacy

### Privacy Features
- **Differential Privacy**: Optional noise injection
- **Data Anonymization**: Automatic PII detection and replacement
- **Distance-based Privacy**: Measures similarity to real records
- **Compliance Ready**: GDPR and SOC2 compatible patterns

### Security Best Practices
- **Input Validation**: Comprehensive data validation and sanitization
- **Secure Defaults**: Privacy-preserving configuration by default
- **Audit Logging**: Complete generation audit trails
- **Access Control**: Integration with existing authentication systems

## 📝 Examples

### Complete Multi-Tenant Generation
```python
from enhanced_data_generator import create_enhanced_generator, EnhancedDataGeneratorConfig
from tenant_patterns import create_sample_tenant_data

# Generate base tenant data
tenant_data = create_sample_tenant_data(num_organizations=50)

# Create enhanced configuration
config = EnhancedDataGeneratorConfig()
config.synthesizer_config.synthesizer_type = SynthesizerType.AUTO
config.enable_gpu = True

# Generate enhanced synthetic data
generator = create_enhanced_generator(config)
synthetic_data = generator.generate_synthetic_data_enhanced(tenant_data)

# Quality assessment
from data_quality_validator import DataQualityValidator
validator = DataQualityValidator()
reports = validator.validate_multi_table(tenant_data, synthetic_data)

# Print quality summary
for table_name, report in reports.items():
    print(f"{table_name}: {report.overall_score:.3f} ({report.privacy_level.value})")
```

### Custom Synthesizer Configuration
```python
from enhanced_data_generator import SynthesizerConfig, SynthesizerType, EnhancedDataGeneratorConfig

# Custom CTGAN configuration
synthesizer_config = SynthesizerConfig(
    synthesizer_type=SynthesizerType.CTGAN,
    epochs=1000,              # More epochs for better quality
    batch_size=2000,          # Larger batches for efficiency
    embedding_dim=256,        # Higher dimensionality
    generator_dim=(512, 512), # Larger generator
    discriminator_dim=(512, 512),
    use_gpu=True,
    learning_rate=1e-4        # Lower learning rate
)

config = EnhancedDataGeneratorConfig()
config.synthesizer_config = synthesizer_config
config.quality_threshold = 0.9  # Higher quality requirement

generator = create_enhanced_generator(config)
```

## 🔍 Troubleshooting

### Common Issues

1. **GPU not detected**: Ensure CUDA and PyTorch GPU support are installed
2. **Memory errors**: Reduce batch size or enable memory management
3. **Poor quality scores**: Try different synthesizer or increase epochs
4. **Slow performance**: Enable GPU acceleration and caching

### Performance Tuning

- **Small datasets (<1K rows)**: Use Gaussian Copula
- **Large datasets (>100K rows)**: Use TVAE with GPU
- **Categorical-heavy data**: Use CTGAN
- **Complex correlations**: Use CopulaGAN

## 📚 API Reference

### Enhanced Data Generator
- `create_enhanced_generator(config)`: Factory function
- `generate_synthetic_data_enhanced(tables, num_rows)`: Main generation method
- `benchmark_synthesizers(tables)`: Performance comparison
- `analyze_data_characteristics(tables)`: Data analysis

### Quality Validator
- `validate_single_table(real, synthetic, name)`: Single table validation
- `validate_multi_table(real_tables, synthetic_tables)`: Multi-table validation
- `QualityReport`: Comprehensive quality assessment results

### Tenant Patterns
- `generate_all_tenant_patterns(orgs, users, days)`: Complete pattern generation
- `generate_subscriptions(orgs)`: Subscription lifecycle
- `generate_api_usage_logs(orgs, users, subs, days)`: API usage patterns

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Run tests: `pytest tests/`
4. Update documentation
5. Submit pull request

## 📄 License

This project extends the existing multi-tenant accounts backend and follows the same licensing terms.

## 🆘 Support

For issues and questions:
1. Check the troubleshooting section
2. Review example usage patterns
3. Create GitHub issue with detailed information
4. Include system information and error logs