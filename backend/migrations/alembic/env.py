"""
Alembic environment configuration for multi-tenant SaaS application.

This module configures Alembic to work with our SQLAlchemy models
and provides both online and offline migration support.
"""

import logging
import os
import sys
from logging.config import fileConfig
from typing import Union

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection

# Add the parent directory to sys.path to import our models
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# Import our models and configuration
from app.core import settings
from app.models import Base  # This will import all models via Base.metadata

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set target metadata from our models
target_metadata = Base.metadata

# Set the database URL from environment or settings
def get_database_url() -> str:
    """
    Get database URL from environment variables or settings.
    
    Priority:
    1. DATABASE_URL environment variable
    2. ALEMBIC_DATABASE_URL environment variable  
    3. Settings configuration
    4. alembic.ini configuration
    """
    # Check for DATABASE_URL first (common in production)
    db_url = os.getenv('DATABASE_URL')
    if db_url:
        return db_url
    
    # Check for Alembic-specific URL
    db_url = os.getenv('ALEMBIC_DATABASE_URL')
    if db_url:
        return db_url
    
    # Use settings from core configuration
    return settings.database_url

# Override the database URL in config
config.set_main_option('sqlalchemy.url', get_database_url())

def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # Include schema options for PostgreSQL
        render_as_batch=False,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.
    """
    
    def process_revision_directives(context, revision, directives):
        """
        Process revision directives to add custom logic.
        
        This can be used to modify migration generation behavior,
        such as ignoring certain changes or adding custom checks.
        """
        # Log the migration being generated
        if directives:
            migration_script = directives[0]
            if migration_script.upgrade_ops:
                logging.info(f"Generating migration: {migration_script.message}")
    
    # Get database URL and create engine
    database_url = get_database_url()
    
    # Configure engine with appropriate settings
    engine_kwargs = {
        'poolclass': pool.NullPool,  # Use NullPool for migrations
        'echo': False,  # Set to True for SQL debugging
    }
    
    # Add PostgreSQL-specific configurations
    if 'postgresql' in database_url:
        engine_kwargs.update({
            'pool_pre_ping': True,  # Verify connections before use
            'pool_recycle': 300,    # Recycle connections every 5 minutes
        })
    
    connectable = create_engine(database_url, **engine_kwargs)

    with connectable.connect() as connection:
        # Configure the migration context
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            process_revision_directives=process_revision_directives,
            # Migration options
            render_as_batch=False,  # Set to True for SQLite
            compare_type=True,      # Compare column types
            compare_server_default=True,  # Compare server defaults
            # Include indexes and constraints
            include_object=include_object,
            # Transaction handling
            transaction_per_migration=True,
        )

        # Run migrations within a transaction
        with context.begin_transaction():
            context.run_migrations()


def include_object(object, name, type_, reflected, compare_to):
    """
    Determine whether an object should be included in migrations.
    
    This function can be used to exclude certain objects from
    automatic migration generation (e.g., temporary tables, views).
    
    Args:
        object: The schema object (table, index, etc.)
        name: Name of the object
        type_: Type of object ('table', 'column', 'index', etc.)
        reflected: Whether object was reflected from database
        compare_to: Object being compared to (for diffs)
    
    Returns:
        bool: True if object should be included, False otherwise
    """
    
    # Exclude temporary tables
    if type_ == "table" and name.startswith("temp_"):
        return False
    
    # Exclude system tables (if any)
    if type_ == "table" and name.startswith("sys_"):
        return False
    
    # Include all other objects
    return True


# Determine whether we're running in offline or online mode
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()