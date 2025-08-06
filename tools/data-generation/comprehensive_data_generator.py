#!/usr/bin/env python3
"""
Comprehensive Synthetic Data Generator for Multi-Domain Datasets

This module extends the enhanced_data_generator.py with specialized synthetic data generation
for multiple complex domains:
- Customer Data
- Healthcare Data
- Financial Data
- E-commerce Data

Features:
- Advanced SDV synthesizers with multiple generation strategies
- Privacy-preserving synthetic data generation
- Configurable dataset generation
- Multi-synthesizer quality assessment
- Export capabilities
"""

import os
import logging
import json
from typing import Dict, Optional, List, Any
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import uuid

# Enhanced data generator import
from enhanced_data_generator import (
    EnhancedMultiTenantDataGenerator, 
    EnhancedDataGeneratorConfig, 
    SynthesizerType
)

# Synthesizer and privacy imports
from sdv.metadata import SingleTableMetadata
from sdv.single_table import (
    CTGANSynthesizer, 
    TVAESynthesizer, 
    CopulaGANSynthesizer, 
    GaussianCopulaSynthesizer
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ComprehensiveSyntheticDataGenerator:
    """
    Advanced synthetic data generator for multiple complex domains
    """
    def __init__(self, config: Optional[EnhancedDataGeneratorConfig] = None):
        self.config = config or EnhancedDataGeneratorConfig()
        self.generator = EnhancedMultiTenantDataGenerator(self.config)
        
    def generate_customer_dataset(self, num_records: int = 1000) -> pd.DataFrame:
        """
        Generate realistic customer dataset with comprehensive attributes
        
        Attributes:
        - Demographics: age, gender, location, income
        - Contact: email, phone, address
        - Behavioral: purchase history, preferences, engagement
        - Temporal: registration, activity, lifecycle stage
        - Financial: spending patterns, payment methods
        """
        np.random.seed(42)  # Reproducibility
        
        # Generate records
        customer_data = []
        for _ in range(num_records):
            birth_year = np.random.randint(1950, 2005)
            registration_date = self.generator.fake.date_time_between(start_date='-5y', end_date='now')
            last_activity_date = self.generator.fake.date_time_between(start_date=registration_date, end_date='now')
            
            customer = {
                'id': str(uuid.uuid4()),
                'first_name': self.generator.fake.first_name(),
                'last_name': self.generator.fake.last_name(),
                'email': self.generator.fake.email(),
                'phone': self.generator.fake.phone_number(),
                'age': datetime.now().year - birth_year,
                'gender': np.random.choice(['Male', 'Female', 'Other'], p=[0.48, 0.48, 0.04]),
                'country': self.generator.fake.country(),
                'city': self.generator.fake.city(),
                'annual_income': np.random.normal(50000, 20000),
                'registration_date': registration_date,
                'last_activity_date': last_activity_date,
                
                # Behavioral metrics
                'total_purchases': np.random.randint(0, 50),
                'average_order_value': np.random.normal(100, 50),
                'customer_lifetime_value': np.random.normal(500, 250),
                'engagement_score': np.random.uniform(0, 100),
                'loyalty_tier': np.random.choice(['Bronze', 'Silver', 'Gold', 'Platinum'], p=[0.5, 0.3, 0.15, 0.05]),
                
                # Payment preferences
                'preferred_payment_method': np.random.choice(['Credit Card', 'PayPal', 'Bank Transfer', 'Cryptocurrency'], p=[0.5, 0.2, 0.2, 0.1]),
                'has_newsletter_subscription': np.random.choice([True, False], p=[0.6, 0.4]),
                'marketing_consent': np.random.choice([True, False], p=[0.7, 0.3])
            }
            customer_data.append(customer)
        
        df = pd.DataFrame(customer_data)
        return df

    def generate_healthcare_dataset(self, num_records: int = 500) -> pd.DataFrame:
        """
        Generate realistic healthcare dataset with privacy considerations
        
        Attributes:
        - Patient demographics with privacy protections
        - Medical conditions with realistic ICD codes
        - Treatment history and outcomes
        - Anonymized vital signs and measurements
        """
        np.random.seed(42)  # Reproducibility
        
        # Predefined ICD codes for various conditions
        icd_codes = [
            'E11.9', 'I10', 'J45.901', 'F32.9', 'K35.2', 'N40.0', 
            'I20.8', 'E66.9', 'M17.9', 'E78.5', 'G47.0'
        ]
        
        medical_data = []
        for _ in range(num_records):
            birth_year = np.random.randint(1940, 2005)
            admit_date = self.generator.fake.date_time_between(start_date='-10y', end_date='now')
            
            patient = {
                'patient_id': str(uuid.uuid4()),
                'age': datetime.now().year - birth_year,
                'gender': np.random.choice(['Male', 'Female', 'Other'], p=[0.48, 0.48, 0.04]),
                
                # Medical attributes
                'primary_condition_icd': np.random.choice(icd_codes),
                'secondary_condition_icd': np.random.choice(icd_codes + [None], p=[0.3, 0.7]),
                
                # Anonymized demographic details
                'region': self.generator.fake.state_abbr(),
                'race_ethnicity': np.random.choice(['White', 'Black', 'Hispanic', 'Asian', 'Other'], p=[0.6, 0.15, 0.1, 0.1, 0.05]),
                
                # Vital measurements with realistic ranges
                'height_cm': np.random.normal(170, 10),
                'weight_kg': np.random.normal(75, 15),
                'blood_pressure_systolic': np.random.normal(120, 20),
                'blood_pressure_diastolic': np.random.normal(80, 10),
                'heart_rate_bpm': np.random.normal(72, 10),
                
                # Treatment and outcomes
                'admission_date': admit_date,
                'treatment_start_date': admit_date + timedelta(days=np.random.randint(0, 7)),
                'treatment_outcome': np.random.choice(['Recovered', 'Improved', 'Stable', 'Deteriorated'], p=[0.5, 0.3, 0.15, 0.05]),
                
                # Insurance and compliance
                'insurance_type': np.random.choice(['Private', 'Medicare', 'Medicaid', 'Uninsured'], p=[0.5, 0.25, 0.2, 0.05]),
                
                # Lifestyle factors
                'smoking_status': np.random.choice(['Current Smoker', 'Former Smoker', 'Never Smoked'], p=[0.2, 0.3, 0.5]),
                'alcohol_consumption': np.random.choice(['Non-drinker', 'Moderate', 'Heavy'], p=[0.4, 0.4, 0.2])
            }
            medical_data.append(patient)
        
        df = pd.DataFrame(medical_data)
        return df

    def generate_financial_dataset(self, num_records: int = 800) -> pd.DataFrame:
        """
        Generate realistic financial dataset with regulatory compliance

        Attributes:
        - Account details
        - Transaction history
        - Credit metrics
        - Anonymized financial performance
        - Temporal financial data
        """
        np.random.seed(42)  # Reproducibility
        
        financial_data = []
        for _ in range(num_records):
            account_open_date = self.generator.fake.date_time_between(start_date='-10y', end_date='now')
            last_transaction_date = self.generator.fake.date_time_between(start_date=account_open_date, end_date='now')
            
            account = {
                'account_id': str(uuid.uuid4()),
                'account_type': np.random.choice(['Checking', 'Savings', 'Investment', 'Business'], p=[0.4, 0.3, 0.2, 0.1]),
                'account_open_date': account_open_date,
                
                # Financial metrics
                'balance': np.random.lognormal(mean=10, sigma=1) * 1000,
                'credit_score': np.random.normal(700, 100),
                'credit_limit': np.random.lognormal(mean=10, sigma=1) * 500,
                
                # Compliance and risk
                'risk_category': np.random.choice(['Low', 'Medium', 'High'], p=[0.6, 0.3, 0.1]),
                'regulatory_status': np.random.choice(['Compliant', 'Under Review'], p=[0.95, 0.05]),
                
                # Transaction patterns
                'total_transactions': np.random.randint(10, 500),
                'monthly_avg_transaction_value': np.random.normal(2000, 1000),
                
                # Income and employment
                'annual_income': np.random.normal(75000, 25000),
                'employment_status': np.random.choice(['Employed', 'Self-Employed', 'Unemployed', 'Retired'], p=[0.6, 0.2, 0.1, 0.1]),
                
                # Financial performance
                'investment_score': np.random.uniform(0, 100),
                'loan_status': np.random.choice(['Active', 'Paid Off', 'Defaulted'], p=[0.7, 0.25, 0.05]),
                
                # Temporal financial metrics
                'last_transaction_date': last_transaction_date,
                'high_value_transaction_count_90d': np.random.randint(0, 20),
                
                # Anonymized location
                'state_region': self.generator.fake.state_abbr(),
                
                # Compliance fields
                'kyc_status': np.random.choice(['Verified', 'Pending'], p=[0.9, 0.1]),
                'compliance_score': np.random.uniform(0, 100)
            }
            financial_data.append(account)
        
        df = pd.DataFrame(financial_data)
        return df

    def generate_ecommerce_dataset(self, num_records: int = 1200) -> pd.DataFrame:
        """
        Generate comprehensive e-commerce dataset with realistic patterns

        Attributes:
        - Product catalog
        - Customer orders and behavior
        - Inventory insights
        - Geographic sales patterns
        - Seasonal trends
        """
        np.random.seed(42)  # Reproducibility
        
        # Predefined product categories
        product_categories = [
            'Electronics', 'Clothing', 'Home & Kitchen', 
            'Books', 'Beauty', 'Sports', 'Toys', 'Jewelry'
        ]
        
        ecommerce_data = []
        for _ in range(num_records):
            order_date = self.generator.fake.date_time_between(start_date='-2y', end_date='now')
            ship_date = order_date + timedelta(days=np.random.randint(1, 10))
            
            # Calculate seasonal factor
            month = order_date.month
            seasonal_factor = {
                'Electronics': [1.2, 1.1, 0.9, 0.8, 0.7, 0.9, 1.0, 1.1, 1.2, 1.3, 1.1, 1.4][month-1],
                'Clothing': [0.8, 0.9, 1.1, 1.2, 1.3, 1.2, 1.0, 1.1, 0.9, 0.7, 0.8, 0.6][month-1],
                'Sports': [0.7, 0.8, 1.2, 1.3, 1.4, 1.3, 1.1, 0.9, 0.8, 0.7, 0.6, 0.5][month-1]
            }
            
            # Product details
            product_category = np.random.choice(product_categories)
            product_name = f"{product_category} {self.generator.fake.word()}"
            price = np.random.uniform(10, 500)
            qty = np.random.randint(1, 10)
            
            order = {
                'order_id': str(uuid.uuid4()),
                'customer_id': str(uuid.uuid4()),
                
                # Product details
                'product_category': product_category,
                'product_name': product_name,
                'price': price,
                
                # Order metadata
                'order_date': order_date,
                'shipping_date': ship_date,
                'order_status': np.random.choice(['Completed', 'Shipped', 'Processing', 'Cancelled'], p=[0.7, 0.2, 0.07, 0.03]),
                
                # Geographic insights
                'shipping_country': self.generator.fake.country(),
                'shipping_state': self.generator.fake.state_abbr(),
                
                # Inventory metrics
                'quantity_ordered': qty,
                'total_order_value': price * qty * seasonal_factor.get(product_category, 1.0),
                
                # Customer behavior
                'is_first_order': np.random.choice([True, False], p=[0.2, 0.8]),
                'channel': np.random.choice(['Website', 'Mobile App', 'Social Media'], p=[0.6, 0.3, 0.1]),
                
                # Performance and conversion
                'shipping_method': np.random.choice(['Standard', 'Express', 'Next Day'], p=[0.6, 0.3, 0.1]),
                'discount_applied': np.random.choice([True, False], p=[0.3, 0.7]),
                'discount_percentage': np.random.choice([0, 5, 10, 15, 20], p=[0.7, 0.1, 0.1, 0.05, 0.05]),
                
                # Customer segments
                'customer_segment': np.random.choice(['New', 'Returning', 'VIP'], p=[0.3, 0.5, 0.2]),
                
                # Marketing touchpoints
                'marketing_channel': np.random.choice(['Organic', 'Paid Search', 'Social', 'Email'], p=[0.4, 0.3, 0.2, 0.1]),
                
                # Compliance and tracking
                'tracking_number': self.generator.fake.uuid4()
            }
            ecommerce_data.append(order)
        
        df = pd.DataFrame(ecommerce_data)
        return df

    def generate_comprehensive_dataset(self, output_dir: Optional[Path] = None) -> Dict[str, pd.DataFrame]:
        """
        Generate comprehensive multi-domain synthetic datasets with quality assessment
        """
        output_dir = output_dir or Path("synthetic_datasets")
        output_dir.mkdir(exist_ok=True, parents=True)
        
        # Generate individual datasets
        datasets = {
            'customers': self.generate_customer_dataset(),
            'healthcare': self.generate_healthcare_dataset(),
            'financial': self.generate_financial_dataset(),
            'ecommerce': self.generate_ecommerce_dataset()
        }
        
        # Synthesize and evaluate each dataset
        synthesized_datasets = {}
        for dataset_name, df in datasets.items():
            logger.info(f"Synthesizing {dataset_name} dataset...")
            
            # Create metadata
            metadata = SingleTableMetadata()
            metadata.detect_from_dataframe(df)
            
            # Select and train synthesizer
            synthesizer_types = [
                SynthesizerType.CTGAN, 
                SynthesizerType.TVAE, 
                SynthesizerType.COPULA_GAN,
                SynthesizerType.GAUSSIAN_COPULA
            ]
            
            best_synthesizer = None
            best_quality_score = 0
            
            for synth_type in synthesizer_types:
                self.config.synthesizer_config.synthesizer_type = synth_type
                generator = EnhancedMultiTenantDataGenerator(self.config)
                
                try:
                    synthetic_df = generator.generate_synthetic_data_enhanced(
                        {'dataset': df}, 
                        num_rows={'dataset': len(df)}
                    )['dataset']
                    
                    # Evaluate quality
                    quality_score = generator.benchmark_synthesizers({dataset_name: df})
                    
                    if quality_score[dataset_name][synth_type.value]['quality_score'] > best_quality_score:
                        best_quality_score = quality_score[dataset_name][synth_type.value]['quality_score']
                        best_synthesizer = synthetic_df
                
                except Exception as e:
                    logger.error(f"Synthesizer {synth_type} failed: {e}")
            
            if best_synthesizer is not None:
                synthesized_datasets[dataset_name] = best_synthesizer
                
                # Export to multiple formats
                for fmt in ['csv', 'parquet', 'json']:
                    output_path = output_dir / f"{dataset_name}_synthetic.{fmt}"
                    
                    if fmt == 'csv':
                        best_synthesizer.to_csv(output_path, index=False)
                    elif fmt == 'parquet':
                        best_synthesizer.to_parquet(output_path, index=False)
                    elif fmt == 'json':
                        best_synthesizer.to_json(output_path, orient='records', indent=2)
        
        # Comprehensive metrics logging
        metrics_path = output_dir / "dataset_generation_metrics.json"
        with open(metrics_path, 'w') as f:
            json.dump({
                dataset_name: {
                    'original_rows': len(df),
                    'synthetic_rows': len(synthesized_datasets[dataset_name]),
                    'columns': list(synthesized_datasets[dataset_name].columns)
                } for dataset_name, df in datasets.items()
            }, f, indent=2)
        
        logger.info(f"Comprehensive synthetic datasets generated and saved in {output_dir}")
        
        return synthesized_datasets

def main():
    """
    Execute comprehensive dataset generation
    """
    generator = ComprehensiveSyntheticDataGenerator()
    generator.generate_comprehensive_dataset()

if __name__ == "__main__":
    main()