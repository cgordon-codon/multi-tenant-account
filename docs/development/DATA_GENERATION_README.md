# Multi-Tenant SaaS Platform - Test Data Generation

This directory contains comprehensive test data generation scripts for the multi-tenant SaaS platform. The scripts generate realistic organizations, users, and admin users following the project specifications.

## 📁 Files

- **`comprehensive_test_data_generator.py`** - Main data generation engine
- **`run_data_generation.py`** - Simple runner script with presets
- **`validate_generated_data.py`** - Data validation and verification
- **`DATA_GENERATION_README.md`** - This documentation file

## 🚀 Quick Start

### 1. Basic Usage (Recommended)

Generate data matching the full specifications (75-100 orgs, 1000-1500 users, 8-12 admins):

```bash
# Run with confirmation prompt
python run_data_generation.py --size large

# Run without prompts (automated)
python run_data_generation.py --size large --yes
```

### 2. Different Dataset Sizes

```bash
# Demo dataset (5-8 orgs, 50-80 users, 2-3 admins)
python run_data_generation.py --size demo

# Small dataset (10-15 orgs, 100-200 users, 3-5 admins)
python run_data_generation.py --size small

# Medium dataset (35-50 orgs, 500-750 users, 5-8 admins)
python run_data_generation.py --size medium

# Large dataset (75-100 orgs, 1000-1500 users, 8-12 admins) - Default
python run_data_generation.py --size large
```

### 3. Preview Before Generation

```bash
# See what would be generated without creating data
python run_data_generation.py --size large --dry-run
```

### 4. Database Validation

```bash
# Validate database connection and setup
python run_data_generation.py --validate-only

# Validate generated data integrity
python validate_generated_data.py
```

## 📊 Generated Data Specifications

### Organizations (75-100 records)
- **Industries**: Technology (25%), Healthcare (15%), Financial Services (15%), E-commerce (12%), Manufacturing (10%), Others (23%)
- **Company Names**: Industry-appropriate realistic names
- **API Credentials**: 32-character alphanumeric API keys with bcrypt-hashed secrets
- **Status**: 85% active organizations
- **Creation Dates**: Spread over 2 years with realistic growth patterns

### Users (1000-1500 records)
- **Names**: International names with proper Unicode character support
- **Email Distribution**: 
  - 40% company domains (derived from organization names)
  - 45% major providers (Gmail, Outlook, Yahoo, Hotmail)
  - 15% regional and specialized providers
- **Distribution**: 5-50 users per organization with realistic patterns
- **Status**: 80% active users, 15% admin users within organizations
- **Authentication**: Bcrypt-hashed passwords
- **Activity**: Realistic login patterns and email verification

### Admin Users (8-12 records)
- **System Level**: Not tied to any specific organization
- **Roles**: 2 super admin accounts, 6-10 regular admin accounts
- **Security**: Strong password requirements, optional password change flags
- **Activity**: High activity rates with recent login patterns

## 🔧 Advanced Configuration

### Custom Date Ranges

```bash
# Generate data starting from a specific date
python run_data_generation.py --start-date 2023-01-01

# Different growth patterns
python run_data_generation.py --growth-pattern exponential  # realistic, linear, exponential
```

### Direct Script Usage

For maximum flexibility, use the main script directly:

```python
from comprehensive_test_data_generator import ComprehensiveDataGenerator, GenerationConfig

# Custom configuration
config = GenerationConfig()
config.min_organizations = 50
config.max_organizations = 75
config.min_users = 800
config.max_users = 1200

# Generate data
with ComprehensiveDataGenerator(config) as generator:
    if generator.validate_preconditions():
        organizations = generator.generate_organizations()
        users = generator.generate_users(organizations)
        admin_users = generator.generate_admin_users()
        
        if generator.save_to_database():
            stats = generator.generate_summary_stats()
            generator.print_summary()
```

## 🔍 Data Validation

The validation script performs comprehensive checks:

### Integrity Checks
- ✅ No orphaned users (all users belong to valid organizations)
- ✅ Unique constraints (organization names, API keys, user emails per org)
- ✅ Foreign key relationships

### Business Rule Compliance
- ✅ Record counts within specified ranges
- ✅ Percentage distributions (active users, admin users, etc.)
- ✅ Users per organization limits (5-50)

### Data Quality Checks
- ✅ Realistic email domain distribution
- ✅ Name diversity and international character support
- ✅ Temporal consistency (creation dates, login patterns)

### Running Validation

```bash
# Validate all generated data
python validate_generated_data.py

# View validation results
cat validation_report_*.json
```

## 📈 Output and Reporting

### Generation Reports
- **JSON Report**: Detailed statistics and configuration saved to `data_generation_report_YYYYMMDD_HHMMSS.json`
- **Console Output**: Summary statistics and generation progress
- **Log File**: Detailed generation log in `data_generation.log`

### Validation Reports
- **JSON Report**: Comprehensive validation results in `validation_report_YYYYMMDD_HHMMSS.json`
- **Console Output**: Formatted validation summary with pass/fail status

### Example Output
```
🎉 DATA GENERATION COMPLETED SUCCESSFULLY
============================================================

📈 SUMMARY STATISTICS:
   Organizations: 87 (74 active)
   Users:         1,247 (998 active, 187 admin)
   Admin Users:   10 (2 super admin)

👥 USERS PER ORGANIZATION:
   Min: 8, Max: 47, Avg: 14.3

🏢 INDUSTRY DISTRIBUTION:
   Technology: 22, Healthcare: 13, Financial Services: 13
   E-commerce: 10, Manufacturing: 9, Education: 7, Other: 13

📧 TOP EMAIL DOMAINS:
   gmail.com: 287, company domains: 498, outlook.com: 145
```

## 🛠️ Troubleshooting

### Common Issues

1. **Database Connection Error**
   ```bash
   # Check database is running and accessible
   python run_data_generation.py --validate-only
   ```

2. **Import Errors**
   ```bash
   # Ensure you're in the backend directory
   cd /path/to/backend
   python run_data_generation.py
   ```

3. **Existing Data**
   - The script will prompt before adding to existing data
   - Use `--yes` flag to skip confirmation
   - Consider backing up existing data first

### Performance Considerations
- Generation typically takes 2-5 minutes for full dataset
- Memory usage: ~50-100MB during generation
- Database size: ~10-15MB for full dataset with indexes

## 🔒 Security Notes

- All passwords are properly hashed using bcrypt
- API secrets are securely generated and hashed
- No plain-text passwords or secrets are stored
- Email addresses and names are synthetic (not real personal data)

## 📋 Requirements

Ensure all dependencies are installed:
```bash
pip install -r requirements.txt
```

Key dependencies:
- `sqlalchemy>=2.0.23` - Database ORM
- `bcrypt>=4.1.2` - Password hashing
- `faker>=20.1.0` - Synthetic data generation
- `pandas>=2.1.4` - Data manipulation
- `tqdm>=4.65.0` - Progress bars

## 🤝 Integration with Existing Backend

The scripts integrate seamlessly with the existing FastAPI backend:

- Uses existing models from `app.models`
- Leverages existing database configuration from `app.core`
- Follows existing security patterns and password hashing
- Respects database constraints and relationships
- Works with existing migration system (Alembic)

This ensures generated data is fully compatible with the production application structure.