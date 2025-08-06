#!/usr/bin/env python3
"""
Data Generation Runner Script

This script provides a simple interface to run the comprehensive data generation
with different configuration options and validation modes.
"""

import sys
import argparse
from datetime import datetime, timedelta
from comprehensive_test_data_generator import (
    ComprehensiveDataGenerator, 
    GenerationConfig,
    logger
)


def create_small_dataset_config():
    """Create configuration for small test dataset."""
    config = GenerationConfig()
    config.min_organizations = 10
    config.max_organizations = 15
    config.min_users = 100
    config.max_users = 200
    config.min_admin_users = 3
    config.max_admin_users = 5
    config.super_admin_count = 1
    return config


def create_medium_dataset_config():
    """Create configuration for medium test dataset."""
    config = GenerationConfig()
    config.min_organizations = 35
    config.max_organizations = 50
    config.min_users = 500
    config.max_users = 750
    config.min_admin_users = 5
    config.max_admin_users = 8
    config.super_admin_count = 2
    return config


def create_large_dataset_config():
    """Create configuration for full specification dataset."""
    config = GenerationConfig()
    # Use defaults which match the specifications
    return config


def create_demo_dataset_config():
    """Create configuration for demonstration dataset."""
    config = GenerationConfig()
    config.min_organizations = 5
    config.max_organizations = 8
    config.min_users = 50
    config.max_users = 80
    config.min_admin_users = 2
    config.max_admin_users = 3
    config.super_admin_count = 1
    config.min_users_per_org = 3
    config.max_users_per_org = 20
    # Shorter time period for demo
    config.data_start_date = datetime.now() - timedelta(days=90)
    return config


def validate_database_connection():
    """Validate that database connection and models work."""
    try:
        from app.core import get_db, engine
        from app.models import Organization, User, AdminUser
        from sqlalchemy import text
        
        # Test connection
        with next(get_db()) as session:
            session.execute(text("SELECT 1"))
        
        logger.info("✅ Database connection successful")
        return True
        
    except Exception as e:
        logger.error(f"❌ Database connection failed: {e}")
        return False


def dry_run_generation(config: GenerationConfig):
    """Perform a dry run to show what would be generated."""
    print("\n🔍 DRY RUN - Preview of data generation")
    print("="*50)
    
    # Calculate estimated counts
    org_count = (config.min_organizations + config.max_organizations) // 2
    user_count = (config.min_users + config.max_users) // 2
    admin_count = (config.min_admin_users + config.max_admin_users) // 2
    
    print(f"📊 Estimated Generation:")
    print(f"   Organizations: ~{org_count} ({config.org_active_percentage:.1%} active)")
    print(f"   Users: ~{user_count} ({config.user_active_percentage:.1%} active, {config.admin_user_percentage:.1%} admin)")
    print(f"   Admin Users: ~{admin_count} ({config.super_admin_count} super admin)")
    
    print(f"\n🗓️ Time Period:")
    print(f"   From: {config.data_start_date.strftime('%Y-%m-%d')}")
    print(f"   To: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"   Growth Pattern: {config.growth_pattern}")
    
    print(f"\n🏭 Industry Distribution:")
    for industry, percentage in config.industries.items():
        estimated_count = int(org_count * percentage)
        print(f"   {industry}: ~{estimated_count} orgs ({percentage:.1%})")
    
    print(f"\n⚙️ User Distribution:")
    print(f"   Users per org: {config.min_users_per_org}-{config.max_users_per_org}")
    print(f"   Active users: {config.user_active_percentage:.1%}")
    print(f"   Admin users: {config.admin_user_percentage:.1%}")
    
    print("\n" + "="*50)


def main():
    parser = argparse.ArgumentParser(
        description="Generate comprehensive test data for multi-tenant SaaS platform"
    )
    parser.add_argument(
        "--size", 
        choices=["demo", "small", "medium", "large"], 
        default="large",
        help="Dataset size (default: large - matches specifications)"
    )
    parser.add_argument(
        "--dry-run", 
        action="store_true",
        help="Show what would be generated without creating data"
    )
    parser.add_argument(
        "--validate-only", 
        action="store_true",
        help="Only validate database connection and setup"
    )
    parser.add_argument(
        "--growth-pattern", 
        choices=["linear", "exponential", "realistic"], 
        default="realistic",
        help="Growth pattern for temporal data generation"
    )
    parser.add_argument(
        "--start-date", 
        type=str,
        help="Start date for data generation (YYYY-MM-DD, default: 2 years ago)"
    )
    parser.add_argument(
        "--yes", "-y", 
        action="store_true",
        help="Skip confirmation prompts"
    )
    
    args = parser.parse_args()
    
    print("🚀 Multi-Tenant SaaS Platform - Test Data Generator")
    print("="*60)
    
    # Validate database connection first
    if not validate_database_connection():
        return 1
    
    if args.validate_only:
        print("✅ Database validation completed successfully")
        return 0
    
    # Create configuration based on size
    config_map = {
        "demo": create_demo_dataset_config,
        "small": create_small_dataset_config,
        "medium": create_medium_dataset_config,
        "large": create_large_dataset_config
    }
    
    config = config_map[args.size]()
    
    # Apply command line overrides
    if args.growth_pattern:
        config.growth_pattern = args.growth_pattern
    
    if args.start_date:
        try:
            config.data_start_date = datetime.strptime(args.start_date, "%Y-%m-%d")
        except ValueError:
            logger.error("Invalid start date format. Use YYYY-MM-DD")
            return 1
    
    # Show configuration
    print(f"\n📋 Configuration: {args.size.upper()} dataset")
    
    # Dry run mode
    if args.dry_run:
        dry_run_generation(config)
        return 0
    
    # Confirm execution unless --yes flag is used
    if not args.yes:
        response = input(f"\nGenerate {args.size} dataset? (y/N): ")
        if response.lower() != 'y':
            print("Data generation cancelled.")
            return 0
    
    # Run generation
    try:
        with ComprehensiveDataGenerator(config) as generator:
            if not generator.validate_preconditions():
                logger.error("Precondition validation failed.")
                return 1
            
            # Generate data
            organizations = generator.generate_organizations()
            users = generator.generate_users(organizations)
            admin_users = generator.generate_admin_users()
            
            # Save to database
            if generator.save_to_database():
                stats = generator.generate_summary_stats()
                report_file = generator.save_summary_report()
                generator.print_summary()
                
                print(f"\n📄 Report: {report_file}")
                print("✅ Generation completed successfully!")
                return 0
            else:
                logger.error("Failed to save data to database.")
                return 1
                
    except KeyboardInterrupt:
        print("\n⏹️ Generation interrupted by user.")
        return 1
    except Exception as e:
        logger.error(f"Generation failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())