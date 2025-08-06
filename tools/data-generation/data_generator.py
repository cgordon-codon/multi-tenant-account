#!/usr/bin/env python3
"""
Synthetic Data Generation Module for Multi-Tenant SaaS Platform

This module provides synthetic data generation capabilities using the SDV library
for creating realistic test data while maintaining data privacy and security.

Features:
- Multi-table synthetic data generation
- Tenant-aware data generation
- Configurable data volume and patterns
- Integration with existing PostgreSQL models
- Data privacy and GDPR compliance
"""

import os
import logging
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from pathlib import Path

import pandas as pd
import numpy as np
from faker import Faker
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

# Import our models from the standalone app
from standalone_app import Organization, User, Base, get_db, DATABASE_URL

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# SDV imports - wrapped in try/except for graceful fallback
try:
    from sdv.metadata import MultiTableMetadata
    from sdv.multi_table import HMASynthesizer
    from sdv.single_table import GaussianCopulaSynthesizer
    SDV_AVAILABLE = True
except ImportError:
    logger.warning("SDV not available. Install with: pip install sdv")
    MultiTableMetadata = None
    HMASynthesizer = None
    GaussianCopulaSynthesizer = None
    SDV_AVAILABLE = False

# Initialize Faker with locale support
fake = Faker(['en_US', 'en_GB', 'es_ES', 'fr_FR', 'de_DE'])

class DataGeneratorConfig:
    """Configuration class for data generation parameters"""
    
    def __init__(self):
        # Database configuration
        self.database_url = DATABASE_URL
        self.batch_size = 100
        
        # Generation parameters
        self.min_users_per_org = 5
        self.max_users_per_org = 50
        self.min_orgs = 10
        self.max_orgs = 100
        
        # Privacy and security settings
        self.anonymize_emails = True
        self.use_fake_names = True
        self.preserve_relationships = True
        
        # SDV model settings
        self.epochs = 300
        self.enforce_min_max_values = True
        self.enforce_rounding = True
        
        # Output settings
        self.output_dir = Path("generated_data")
        self.save_metadata = True
        self.save_models = True

class MultiTenantDataGenerator:
    """
    Main data generation class for multi-tenant SaaS platform
    
    Provides methods for:
    - Analyzing existing data patterns
    - Training SDV models on real data
    - Generating synthetic data
    - Maintaining referential integrity
    - Ensuring data privacy compliance
    """
    
    def __init__(self, config: Optional[DataGeneratorConfig] = None):
        self.config = config or DataGeneratorConfig()
        self.engine = create_engine(self.config.database_url, echo=False)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        # Initialize SDV components
        self.metadata = None
        self.synthesizer = None
        
        # Ensure output directory exists
        self.config.output_dir.mkdir(exist_ok=True)
        
        logger.info(f"DataGenerator initialized with database: {self.config.database_url[:50]}...")
    
    def get_real_data(self) -> Dict[str, pd.DataFrame]:
        """
        Extract real data from the database for training SDV models
        
        Returns:
            Dict mapping table names to DataFrames
        """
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
                
                # Convert UUID columns to strings for SDV compatibility
                for table_name, df in tables.items():
                    for col in df.columns:
                        if df[col].dtype == 'object' and col.endswith('_id') or col == 'id':
                            df[col] = df[col].astype(str)
                
                return tables
                
            except Exception as e:
                logger.error(f"Error extracting real data: {e}")
                return {}
    
    def create_metadata(self, tables: Dict[str, pd.DataFrame]) -> Optional[Any]:
        """
        Create SDV metadata from real data tables
        
        Args:
            tables: Dictionary of table name to DataFrame mappings
            
        Returns:
            Configured MultiTableMetadata object or None if SDV not available
        """
        if not SDV_AVAILABLE:
            logger.error("SDV not available. Cannot create metadata.")
            return None
            
        logger.info("Creating SDV metadata...")
        
        metadata = MultiTableMetadata()
        
        # Detect metadata from tables
        metadata.detect_from_dataframes(tables)
        
        # Configure primary keys
        if 'organizations' in tables:
            metadata.update_column(
                table_name='organizations',
                column_name='id',
                sdtype='id'
            )
            
        if 'users' in tables:
            metadata.update_column(
                table_name='users',
                column_name='id',
                sdtype='id'
            )
            
            # Configure foreign key relationship
            metadata.add_relationship(
                parent_table_name='organizations',
                child_table_name='users',
                parent_primary_key='id',
                child_foreign_key='organization_id'
            )
        
        # Configure sensitive columns for privacy
        for table_name, df in tables.items():
            for col in df.columns:
                if 'email' in col.lower():
                    metadata.update_column(
                        table_name=table_name,
                        column_name=col,
                        sdtype='email'
                    )
                elif 'name' in col.lower() and col != 'table_name':
                    metadata.update_column(
                        table_name=table_name,
                        column_name=col,
                        sdtype='first_name'  # SDV will generate realistic names
                    )
                elif 'hash' in col.lower() or 'secret' in col.lower():
                    # Treat sensitive data as categorical to preserve format but anonymize content
                    metadata.update_column(
                        table_name=table_name,
                        column_name=col,
                        sdtype='categorical'
                    )
        
        # Save metadata if configured
        if self.config.save_metadata:
            metadata_path = self.config.output_dir / "metadata.json"
            metadata.save_to_json(str(metadata_path))
            logger.info(f"Metadata saved to {metadata_path}")
        
        self.metadata = metadata
        return metadata
    
    def train_synthesizer(self, tables: Dict[str, pd.DataFrame]) -> Optional[Any]:
        """
        Train the SDV synthesizer on real data
        
        Args:
            tables: Dictionary of table name to DataFrame mappings
            
        Returns:
            Trained HMASynthesizer or None if SDV not available
        """
        if not SDV_AVAILABLE:
            logger.error("SDV not available. Cannot train synthesizer.")
            return None
            
        logger.info("Training SDV synthesizer...")
        
        if not self.metadata:
            self.create_metadata(tables)
        
        if not self.metadata:
            logger.error("Failed to create metadata. Cannot train synthesizer.")
            return None
        
        # Initialize synthesizer with privacy-preserving settings
        synthesizer = HMASynthesizer(
            metadata=self.metadata,
            enforce_min_max_values=self.config.enforce_min_max_values,
            enforce_rounding=self.config.enforce_rounding,
            locales=['en_US']  # Ensure consistent locale for generated data
        )
        
        # Train the synthesizer
        try:
            synthesizer.fit(tables)
            logger.info("Synthesizer training completed successfully")
            
            # Save trained model if configured
            if self.config.save_models:
                model_path = self.config.output_dir / "synthesizer_model.pkl"
                synthesizer.save(str(model_path))
                logger.info(f"Trained model saved to {model_path}")
                
        except Exception as e:
            logger.error(f"Error training synthesizer: {e}")
            raise
        
        self.synthesizer = synthesizer
        return synthesizer
    
    def generate_synthetic_data(self, num_organizations: Optional[int] = None) -> Dict[str, pd.DataFrame]:
        """
        Generate synthetic data using the trained model
        
        Args:
            num_organizations: Number of organizations to generate (uses config if None)
            
        Returns:
            Dictionary of synthetic data tables
        """
        if not SDV_AVAILABLE:
            logger.warning("SDV not available. Falling back to create_sample_data()")
            return self.create_sample_data(num_organizations or 10)
            
        if not self.synthesizer:
            raise ValueError("Synthesizer not trained. Call train_synthesizer() first.")
        
        num_orgs = num_organizations or np.random.randint(
            self.config.min_orgs, 
            self.config.max_orgs + 1
        )
        
        logger.info(f"Generating synthetic data for {num_orgs} organizations...")
        
        try:
            # Generate synthetic data maintaining relationships
            synthetic_data = self.synthesizer.sample(
                scale=num_orgs / self.synthesizer.metadata.tables['organizations'].shape[0]
            )
            
            # Post-process synthetic data for consistency
            synthetic_data = self._post_process_synthetic_data(synthetic_data)
            
            # Save synthetic data if configured
            for table_name, df in synthetic_data.items():
                output_path = self.config.output_dir / f"synthetic_{table_name}.csv"
                df.to_csv(output_path, index=False)
                logger.info(f"Synthetic {table_name} data saved to {output_path}")
            
            logger.info(f"Generated {len(synthetic_data.get('organizations', []))} organizations "
                       f"and {len(synthetic_data.get('users', []))} users")
            
            return synthetic_data
            
        except Exception as e:
            logger.error(f"Error generating synthetic data: {e}")
            raise
    
    def _post_process_synthetic_data(self, data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """
        Post-process synthetic data to ensure consistency and realism
        
        Args:
            data: Raw synthetic data from SDV
            
        Returns:
            Processed synthetic data
        """
        logger.info("Post-processing synthetic data...")
        
        processed_data = data.copy()
        
        # Process organizations table
        if 'organizations' in processed_data:
            orgs_df = processed_data['organizations'].copy()
            
            # Ensure unique organization names
            orgs_df['name'] = [fake.company() for _ in range(len(orgs_df))]
            
            # Generate realistic API keys and secrets
            orgs_df['api_key'] = [fake.lexify(text='?' * 32) for _ in range(len(orgs_df))]
            
            # Generate consistent timestamps
            orgs_df['created_at'] = pd.to_datetime(orgs_df['created_at'])
            orgs_df['updated_at'] = orgs_df['created_at'] + pd.to_timedelta(
                np.random.randint(0, 365, len(orgs_df)), unit='D'
            )
            
            processed_data['organizations'] = orgs_df
        
        # Process users table
        if 'users' in processed_data:
            users_df = processed_data['users'].copy()
            
            # Generate realistic email addresses
            if self.config.anonymize_emails:
                users_df['email'] = [fake.email() for _ in range(len(users_df))]
            
            # Ensure consistent timestamps
            users_df['created_at'] = pd.to_datetime(users_df['created_at'])
            users_df['updated_at'] = users_df['created_at'] + pd.to_timedelta(
                np.random.randint(0, 90, len(users_df)), unit='D'
            )
            
            # Ensure boolean values for is_active
            users_df['is_active'] = users_df['is_active'].astype(bool)
            
            processed_data['users'] = users_df
        
        return processed_data
    
    def create_sample_data(self, num_organizations: int = 10) -> Dict[str, pd.DataFrame]:
        """
        Create sample data without training on real data (for bootstrapping)
        
        Args:
            num_organizations: Number of organizations to create
            
        Returns:
            Dictionary of sample data tables
        """
        logger.info(f"Creating sample data for {num_organizations} organizations...")
        
        # Generate organizations
        organizations = []
        for _ in range(num_organizations):
            org_id = str(uuid.uuid4())
            created_at = fake.date_time_between(start_date='-2y', end_date='now')
            updated_at = fake.date_time_between(start_date=created_at, end_date='now')
            
            organizations.append({
                'id': org_id,
                'name': fake.company(),
                'api_key': fake.lexify(text='?' * 32),
                'api_secret_hash': fake.sha256(),
                'created_at': created_at,
                'updated_at': updated_at
            })
        
        # Generate users for each organization
        users = []
        for org in organizations:
            num_users = np.random.randint(self.config.min_users_per_org, self.config.max_users_per_org + 1)
            
            for _ in range(num_users):
                user_created = fake.date_time_between(
                    start_date=org['created_at'], 
                    end_date='now'
                )
                user_updated = fake.date_time_between(
                    start_date=user_created, 
                    end_date='now'
                )
                
                users.append({
                    'id': str(uuid.uuid4()),
                    'email': fake.email(),
                    'password_hash': fake.sha256(),
                    'organization_id': org['id'],
                    'is_active': fake.boolean(chance_of_getting_true=85),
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
    
    def insert_synthetic_data(self, data: Dict[str, pd.DataFrame], clear_existing: bool = False):
        """
        Insert synthetic data into the database
        
        Args:
            data: Synthetic data to insert
            clear_existing: Whether to clear existing data first
        """
        logger.info("Inserting synthetic data into database...")
        
        with self.SessionLocal() as db:
            try:
                if clear_existing:
                    logger.warning("Clearing existing data...")
                    db.query(User).delete()
                    db.query(Organization).delete()
                    db.commit()
                
                # Insert organizations first (parent table)
                if 'organizations' in data:
                    orgs_df = data['organizations']
                    for _, row in orgs_df.iterrows():
                        org = Organization(
                            id=uuid.UUID(row['id']) if isinstance(row['id'], str) else row['id'],
                            name=row['name'],
                            api_key=row['api_key'],
                            api_secret_hash=row['api_secret_hash'],
                            created_at=pd.to_datetime(row['created_at']),
                            updated_at=pd.to_datetime(row['updated_at'])
                        )
                        db.add(org)
                    
                    db.commit()
                    logger.info(f"Inserted {len(orgs_df)} organizations")
                
                # Insert users (child table)
                if 'users' in data:
                    users_df = data['users']
                    for _, row in users_df.iterrows():
                        user = User(
                            id=uuid.UUID(row['id']) if isinstance(row['id'], str) else row['id'],
                            email=row['email'],
                            password_hash=row['password_hash'],
                            organization_id=uuid.UUID(row['organization_id']) if isinstance(row['organization_id'], str) else row['organization_id'],
                            is_active=bool(row['is_active']),
                            created_at=pd.to_datetime(row['created_at']),
                            updated_at=pd.to_datetime(row['updated_at'])
                        )
                        db.add(user)
                    
                    db.commit()
                    logger.info(f"Inserted {len(users_df)} users")
                
                logger.info("Synthetic data insertion completed successfully")
                
            except Exception as e:
                logger.error(f"Error inserting synthetic data: {e}")
                db.rollback()
                raise
    
    def generate_and_insert_sample_data(self, num_organizations: int = 10, clear_existing: bool = False):
        """
        Convenience method to generate and insert sample data in one step
        
        Args:
            num_organizations: Number of organizations to generate
            clear_existing: Whether to clear existing data first
        """
        sample_data = self.create_sample_data(num_organizations)
        self.insert_synthetic_data(sample_data, clear_existing)
        
        return sample_data


# Utility functions for easy access
def create_generator(config: Optional[DataGeneratorConfig] = None) -> MultiTenantDataGenerator:
    """Create a configured data generator instance"""
    return MultiTenantDataGenerator(config)

def quick_sample_data(num_orgs: int = 10, clear_existing: bool = False) -> Dict[str, pd.DataFrame]:
    """Quick function to generate and insert sample data"""
    generator = create_generator()
    return generator.generate_and_insert_sample_data(num_orgs, clear_existing)

# Example usage and testing
if __name__ == "__main__":
    # Example: Create sample data for testing
    print("🚀 Multi-Tenant Data Generator")
    print("=" * 50)
    
    try:
        # Create generator with default config
        generator = create_generator()
        
        # Generate sample data
        sample_data = generator.create_sample_data(num_organizations=5)
        
        print(f"✅ Generated sample data:")
        print(f"   - Organizations: {len(sample_data['organizations'])}")
        print(f"   - Users: {len(sample_data['users'])}")
        
        # Optionally insert into database (uncomment to use)
        # generator.insert_synthetic_data(sample_data, clear_existing=True)
        # print("✅ Sample data inserted into database")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise