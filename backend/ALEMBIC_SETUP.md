# Alembic Database Migration Setup

This document describes the complete Alembic setup for the multi-tenant SaaS application database migrations.

## Overview

The migration system is configured for PostgreSQL with the following features:
- Multi-tenant schema with Organizations and Users tables
- Comprehensive indexes for performance optimization
- Foreign key relationships with cascade delete
- Automatic timestamp updates via database triggers
- Transaction-safe migrations with rollback capabilities

## Directory Structure

```
backend/
├── alembic.ini                 # Alembic configuration
├── alembic_utils.py            # Database management utilities
├── alembic/
│   ├── env.py                  # Alembic environment configuration
│   ├── script.py.mako          # Migration template
│   └── versions/
│       └── 001_initial_schema.py  # Initial migration
└── app/
    ├── core.py                 # Database configuration
    └── models.py               # SQLAlchemy models
```

## Configuration

### Database URLs

The system supports both synchronous and asynchronous database connections:

- **Synchronous** (for migrations): `postgresql+psycopg2://user:password@localhost:5432/saas_db`
- **Asynchronous** (for FastAPI): `postgresql+asyncpg://user:password@localhost:5432/saas_db`

Set via environment variables:
```bash
export DATABASE_URL="postgresql+psycopg2://user:password@localhost:5432/saas_db"
export ASYNC_DATABASE_URL="postgresql+asyncpg://user:password@localhost:5432/saas_db"
```

### Key Configuration Features

- **Multi-environment support**: Development, staging, production
- **Automatic model detection**: Imports all models from `app.models`
- **Transaction safety**: All migrations run within transactions
- **Error handling**: Comprehensive error recovery and logging
- **Performance optimization**: Connection pooling and timeout handling

## Database Schema

### Organizations Table
- **Purpose**: Multi-tenant organization management
- **Key Features**:
  - UUID primary key
  - Unique organization names and API keys
  - API secret hashing for security
  - Activity status tracking
  - Automatic timestamps

### Users Table
- **Purpose**: User management within organizations
- **Key Features**:
  - UUID primary key
  - Multi-tenant email uniqueness (email + organization_id)
  - Password hashing
  - Role-based permissions (admin flag)
  - Email verification tracking
  - Login activity tracking
  - Automatic timestamps

### Indexes and Performance

**Organizations indexes**:
- `idx_org_name_active`: (name, is_active) - Active organization lookups
- `idx_org_api_key_active`: (api_key, is_active) - API authentication

**Users indexes**:
- `idx_user_org_email`: (organization_id, email) - Multi-tenant user lookups
- `idx_user_org_active`: (organization_id, is_active) - Active users per org
- `idx_user_org_admin`: (organization_id, is_admin) - Admin users per org
- `idx_user_email_verified`: (email_verified, organization_id) - Verification status

### Database Triggers

Automatic `updated_at` timestamp updates via PostgreSQL triggers:
```sql
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ language 'plpgsql';
```

## Migration Commands

### Basic Operations

```bash
# Check current migration status
alembic current

# View migration history
alembic history --verbose

# Upgrade to latest
alembic upgrade head

# Downgrade one revision
alembic downgrade -1

# Downgrade to specific revision
alembic downgrade 001

# Generate SQL (offline mode)
alembic upgrade head --sql
alembic downgrade 001:base --sql
```

### Creating New Migrations

```bash
# Create new migration manually
alembic revision -m "Add new table"

# Auto-generate from model changes
alembic revision --autogenerate -m "Update user model"
```

### Management Utilities

The `alembic_utils.py` script provides additional functionality:

```bash
# Initialize database and run migrations
python alembic_utils.py init --create-db

# Show current status
python alembic_utils.py show-current

# Validate schema against models
python alembic_utils.py validate

# Create new migration
python alembic_utils.py revision -m "Migration message" --autogenerate

# Upgrade database
python alembic_utils.py upgrade

# Downgrade database
python alembic_utils.py downgrade -r base
```

## Initial Migration Details

The initial migration (`001_initial_schema.py`) creates:

1. **Organizations table** with:
   - UUID primary key
   - Unique constraints on name and api_key
   - Performance indexes
   - Automatic timestamps

2. **Users table** with:
   - UUID primary key
   - Foreign key to organizations (CASCADE DELETE)
   - Multi-tenant unique constraint (email + organization_id)
   - Performance indexes for multi-tenant queries
   - Automatic timestamps

3. **Database functions and triggers** for:
   - Automatic `updated_at` timestamp updates
   - Transaction-safe operations

## Production Deployment

### Pre-deployment Checklist

1. **Database backup**: Always backup before migrations
2. **Environment validation**: Verify database URLs and credentials
3. **Dry run**: Test migrations with `--sql` flag first
4. **Monitoring**: Set up migration monitoring and alerting

### Migration Strategy

```bash
# 1. Backup database
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d_%H%M%S).sql

# 2. Test migration (generates SQL)
alembic upgrade head --sql > migration_preview.sql

# 3. Apply migration
alembic upgrade head

# 4. Verify migration
alembic current
python alembic_utils.py validate
```

### Rollback Strategy

```bash
# 1. Identify target revision
alembic history

# 2. Generate rollback SQL
alembic downgrade current:001 --sql > rollback_preview.sql

# 3. Apply rollback if needed
alembic downgrade 001

# 4. Restore from backup if necessary
psql $DATABASE_URL < backup_20241218_100000.sql
```

## Error Handling

### Common Issues and Solutions

1. **Connection Errors**:
   - Verify database URL format
   - Check PostgreSQL service status
   - Validate credentials and network access

2. **Migration Conflicts**:
   - Use `alembic merge` for branch conflicts
   - Manual resolution for complex conflicts

3. **Schema Drift**:
   - Run `python alembic_utils.py validate` to detect differences
   - Create corrective migrations as needed

4. **Rollback Issues**:
   - Ensure all migrations have proper downgrade() implementations
   - Test rollbacks in development environment first

### Logging and Monitoring

Alembic logs include:
- Migration execution details
- SQL statement execution
- Error contexts and stack traces
- Performance timing information

## Security Considerations

1. **Database Credentials**: Store in environment variables, never in code
2. **Migration Scripts**: Review all auto-generated migrations before applying
3. **Access Control**: Restrict migration execution to authorized users
4. **Audit Trail**: Maintain logs of all migration activities
5. **Backup Strategy**: Regular backups before schema changes

## Testing

### Migration Testing

```python
# Test migration up/down cycle
import subprocess

def test_migration_cycle():
    # Apply migration
    result = subprocess.run(['alembic', 'upgrade', 'head'], capture_output=True)
    assert result.returncode == 0
    
    # Verify schema
    result = subprocess.run(['python', 'alembic_utils.py', 'validate'], capture_output=True)
    assert result.returncode == 0
    
    # Test rollback
    result = subprocess.run(['alembic', 'downgrade', 'base'], capture_output=True)
    assert result.returncode == 0
```

### Schema Validation

```python
def test_schema_matches_models():
    """Verify database schema matches SQLAlchemy models."""
    from app.models import Base
    from sqlalchemy import create_engine, MetaData
    from alembic.autogenerate import compare_metadata
    
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        db_metadata = MetaData()
        db_metadata.reflect(bind=conn)
        
        diffs = compare_metadata(context, Base.metadata)
        assert len(diffs) == 0, f"Schema differences found: {diffs}"
```

## Performance Considerations

1. **Index Strategy**: All multi-tenant queries have supporting indexes
2. **Connection Pooling**: Configured for production load
3. **Transaction Scope**: Minimize transaction duration
4. **Batch Operations**: Use batch mode for large data migrations
5. **Monitoring**: Track migration execution times

## Maintenance

### Regular Tasks

1. **Schema Validation**: Weekly validation against models
2. **Performance Review**: Monitor query performance on indexed columns
3. **Cleanup**: Remove obsolete migration files (with caution)
4. **Documentation**: Keep migration messages descriptive and detailed

### Upgrade Path

When upgrading Alembic:
1. Test in development environment
2. Review changelog for breaking changes
3. Update migration templates if necessary
4. Validate all existing migrations work with new version

## Support and Troubleshooting

For issues:
1. Check Alembic logs for detailed error information
2. Run `python alembic_utils.py show-current` for status overview
3. Use `alembic history --verbose` to review migration sequence
4. Validate environment configuration and database connectivity