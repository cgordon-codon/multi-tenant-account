# Quick Start: Test Data Generation

This guide provides the fastest way to generate comprehensive test data for your multi-tenant SaaS platform.

## 🚀 Quick Start (Recommended)

### Option 1: Standalone Generator (Simplest)
The standalone generator is completely self-contained and doesn't depend on the complex application configuration:

```bash
cd /Users/cgordon/workstation/multi-tenant-accounts/backend
python standalone_data_generator.py
```

This will generate:
- **75-100 organizations** with realistic industry distribution
- **1000-1500 users** with international names and proper email domains
- **8-12 admin users** with 2 super admins
- **Proper relationships** and foreign key constraints
- **Realistic temporal patterns** over 2-year period

### Option 2: Simple Generator (Uses Standalone Models)
If you prefer the simplified models from the standalone app:

```bash
python simple_test_data_generator.py
```

## 📊 What Gets Generated

### Organizations
- **Count**: 75-100 organizations
- **Industries**: Technology (25%), Healthcare (15%), Financial (15%), E-commerce (12%), Manufacturing (10%), Others (23%)
- **Status**: 85% active organizations
- **API Credentials**: Secure 64-char API keys with bcrypt-hashed secrets
- **Names**: Industry-appropriate realistic company names

### Users  
- **Count**: 1000-1500 users
- **Distribution**: 5-50 users per organization
- **Status**: 80% active users, 15% admin users within organizations
- **Email Domains**: 
  - 40% company domains (derived from organization names)
  - 45% major providers (Gmail, Outlook, Yahoo, Hotmail)
  - 15% regional providers (Yandex, QQ, Naver, etc.)
- **Names**: International names with proper Unicode support
- **Authentication**: Bcrypt-hashed passwords (16+ characters)

### Admin Users
- **Count**: 8-12 system administrators
- **Roles**: 2 super admin accounts, 6-10 regular admin accounts
- **Status**: High activity rates with recent login patterns
- **Security**: 20-character passwords, optional password change requirements

## 🔧 Customization

### Environment Variables
Set these before running the generator:

```bash
# Database connection
export DATABASE_URL="postgresql://username:password@host:port/database"

# For Docker setup (default)
export DATABASE_URL="postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform"
```

### Quick Configuration Changes
Edit the configuration directly in the script:

```python
# In standalone_data_generator.py, modify these values:
self.config = {
    "organizations": {"min": 50, "max": 75},  # Smaller dataset
    "users": {"min": 500, "max": 750},        # Fewer users
    # ... other settings
}
```

## 📈 Output and Reports

### Console Output
```
🎉 COMPREHENSIVE TEST DATA GENERATION COMPLETED
====================================================================

📊 GENERATION SUMMARY:
   Organizations: 87 (74 active, 85.1%)
   Users: 1,247 (998 active, 80.0%)
   Admin Users (tenant): 187 (15.0%)
   System Admins: 10 (2 super admin)
   Verified Users: 898 (72.0%)

👥 USERS PER ORGANIZATION:
   Min: 8, Max: 47, Avg: 14.3

🏢 INDUSTRY DISTRIBUTION:
   Technology: 22 (25.3%)
   Healthcare: 13 (14.9%)
   Financial Services: 13 (14.9%)
   ...

📧 TOP EMAIL DOMAINS:
   gmail.com: 287 (23.0%)
   company domains: 498 (39.9%)
   outlook.com: 145 (11.6%)
   ...
```

### JSON Report
A detailed report is saved as `comprehensive_data_report_YYYYMMDD_HHMMSS.json` with:
- Complete statistics and percentages
- Industry and email domain distributions
- Generation configuration and timestamps
- Validation metrics

## ⚡ Performance

- **Generation Time**: 2-5 minutes for full dataset
- **Memory Usage**: ~50-100MB during generation  
- **Database Size**: ~10-15MB for complete dataset with indexes
- **Records Created**: ~1,100-1,600 total records

## 🔒 Security Features

- **Password Security**: All passwords hashed with bcrypt (12+ rounds)
- **API Security**: Cryptographically secure API keys and secrets
- **Data Privacy**: All generated data is synthetic (no real personal information)
- **Email Uniqueness**: Enforced per organization with realistic domains

## 🛠️ Troubleshooting

### Database Connection Issues
```bash
# Test database connection first
python -c "
import psycopg2
conn = psycopg2.connect('postgresql://postgres:dev_password_change_in_prod@localhost:5432/saas_platform')
print('✅ Database connection successful')
conn.close()
"
```

### Import Errors
Make sure you're in the backend directory:
```bash
cd /Users/cgordon/workstation/multi-tenant-accounts/backend
python standalone_data_generator.py
```

### Existing Data
The generator will prompt before adding to existing data:
```
Existing data found. Add more data? (y/N):
```

Type 'y' to add more data or 'N' to cancel.

## 🔍 Data Validation

After generation, validate data quality:

```bash
python validate_generated_data.py
```

This runs comprehensive checks on:
- Data integrity and foreign key relationships
- Business rule compliance (counts, percentages, ranges)
- Realistic distributions and patterns
- Temporal consistency

## 📋 Next Steps

1. **Run the generator** using the standalone version
2. **Review the output** and generated reports
3. **Validate the data** using the validation script
4. **Integrate with your application** - all data follows the existing model schema
5. **Test your application** with the realistic test dataset

The generated data is fully compatible with your existing FastAPI backend and follows all database constraints and relationships.