#!/usr/bin/env python3
"""
Alembic utilities and database management script.

This script provides utilities for managing database migrations
and includes functions for backup, restore, and testing operations.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Optional

import click
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError

# Add the current directory to sys.path for imports
sys.path.insert(0, str(Path(__file__).parent))

from app.core import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_alembic_config() -> Config:
    """Get Alembic configuration object."""
    script_location = Path(__file__).parent / "alembic"
    config_path = Path(__file__).parent / "alembic.ini"
    
    config = Config(str(config_path))
    config.set_main_option('script_location', str(script_location))
    config.set_main_option('sqlalchemy.url', settings.database_url)
    
    return config


def create_database_if_not_exists(database_url: str) -> bool:
    """
    Create database if it doesn't exist.
    
    Args:
        database_url: Database connection URL
        
    Returns:
        bool: True if database was created or already exists, False on error
    """
    try:
        # Parse database URL to get database name
        from sqlalchemy.engine.url import make_url
        url = make_url(database_url)
        database_name = url.database
        
        # Create connection to default database (usually 'postgres')
        admin_url = url.set(database='postgres')
        admin_engine = create_engine(str(admin_url))
        
        # Check if database exists
        with admin_engine.connect() as conn:
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": database_name}
            )
            
            if result.fetchone():
                logger.info(f"Database '{database_name}' already exists")
                return True
            
            # Create database
            conn.execute(text("COMMIT"))  # End current transaction
            conn.execute(text(f'CREATE DATABASE "{database_name}"'))
            logger.info(f"Created database '{database_name}'")
            return True
            
    except Exception as e:
        logger.error(f"Failed to create database: {e}")
        return False


def test_database_connection(database_url: str) -> bool:
    """
    Test database connection.
    
    Args:
        database_url: Database connection URL
        
    Returns:
        bool: True if connection successful, False otherwise
    """
    try:
        engine = create_engine(database_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection successful")
        return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False


@click.group()
def cli():
    """Alembic database management utilities."""
    pass


@cli.command()
@click.option('--create-db', '-c', is_flag=True, help='Create database if it does not exist')
def init(create_db: bool):
    """Initialize database and run migrations."""
    try:
        if create_db:
            if not create_database_if_not_exists(settings.database_url):
                click.echo("Failed to create database", err=True)
                sys.exit(1)
        
        if not test_database_connection(settings.database_url):
            click.echo("Cannot connect to database", err=True)
            sys.exit(1)
        
        config = get_alembic_config()
        
        # Check if alembic version table exists
        try:
            command.current(config)
            click.echo("Database already initialized")
        except:
            # Initialize alembic
            command.stamp(config, "head")
            click.echo("Database initialized successfully")
            
    except Exception as e:
        logger.error(f"Initialization failed: {e}")
        sys.exit(1)


@cli.command()
@click.option('--message', '-m', required=True, help='Migration message')
@click.option('--autogenerate', '-a', is_flag=True, help='Auto-generate migration from model changes')
def revision(message: str, autogenerate: bool):
    """Create a new migration revision."""
    try:
        config = get_alembic_config()
        command.revision(config, message=message, autogenerate=autogenerate)
        click.echo(f"Created new migration: {message}")
    except Exception as e:
        logger.error(f"Failed to create revision: {e}")
        sys.exit(1)


@cli.command()
@click.option('--revision', '-r', default='head', help='Revision to upgrade to (default: head)')
@click.option('--sql', is_flag=True, help='Generate SQL instead of executing')
def upgrade(revision: str, sql: bool):
    """Upgrade database to specified revision."""
    try:
        config = get_alembic_config()
        if sql:
            command.upgrade(config, revision, sql=True)
        else:
            command.upgrade(config, revision)
            click.echo(f"Upgraded database to {revision}")
    except Exception as e:
        logger.error(f"Upgrade failed: {e}")
        sys.exit(1)


@cli.command()
@click.option('--revision', '-r', required=True, help='Revision to downgrade to')
@click.option('--sql', is_flag=True, help='Generate SQL instead of executing')
def downgrade(revision: str, sql: bool):
    """Downgrade database to specified revision."""
    try:
        config = get_alembic_config()
        if sql:
            command.downgrade(config, revision, sql=True)
        else:
            command.downgrade(config, revision)
            click.echo(f"Downgraded database to {revision}")
    except Exception as e:
        logger.error(f"Downgrade failed: {e}")
        sys.exit(1)


@cli.command()
def current():
    """Show current database revision."""
    try:
        config = get_alembic_config()
        command.current(config, verbose=True)
    except Exception as e:
        logger.error(f"Failed to get current revision: {e}")
        sys.exit(1)


@cli.command()
def history():
    """Show migration history."""
    try:
        config = get_alembic_config()
        command.history(config, verbose=True)
    except Exception as e:
        logger.error(f"Failed to get history: {e}")
        sys.exit(1)


@cli.command()
@click.option('--verbose', '-v', is_flag=True, help='Show detailed information')
def heads(verbose: bool):
    """Show current head revisions."""
    try:
        config = get_alembic_config()
        command.heads(config, verbose=verbose)
    except Exception as e:
        logger.error(f"Failed to get heads: {e}")
        sys.exit(1)


@cli.command()
def show_current():
    """Show current migration and database status."""
    try:
        if not test_database_connection(settings.database_url):
            click.echo("❌ Database connection failed", err=True)
            return
        
        click.echo("✅ Database connection successful")
        click.echo(f"🔗 Database URL: {settings.database_url}")
        
        config = get_alembic_config()
        
        # Get current revision
        try:
            current_rev = command.current(config)
            click.echo("📋 Current database status:")
            command.current(config, verbose=True)
        except Exception as e:
            click.echo(f"⚠️  Migration status unknown: {e}")
        
        # Show available migrations
        click.echo("\n📚 Available migrations:")
        command.history(config, verbose=False)
        
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        sys.exit(1)


@cli.command()
def validate():
    """Validate current database schema against models."""
    try:
        if not test_database_connection(settings.database_url):
            click.echo("❌ Database connection failed", err=True)
            return
        
        config = get_alembic_config()
        
        # This will check if there are any differences between models and database
        from alembic.autogenerate import compare_metadata
        from sqlalchemy import MetaData
        from app.models import Base
        
        engine = create_engine(settings.database_url)
        
        with engine.connect() as conn:
            # Get database metadata
            db_metadata = MetaData()
            db_metadata.reflect(bind=conn)
            
            # Compare with model metadata
            migration_context = command.MigrationContext.configure(conn)
            diff_list = compare_metadata(migration_context, Base.metadata)
            
            if diff_list:
                click.echo("⚠️  Database schema differences detected:")
                for diff in diff_list:
                    click.echo(f"  - {diff}")
                click.echo("\n💡 Consider creating a new migration with: alembic revision --autogenerate")
            else:
                click.echo("✅ Database schema is up to date with models")
                
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    cli()