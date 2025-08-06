#!/usr/bin/env python3
"""
Interactive CLI for Enhanced Synthetic Data Generation

This module provides a comprehensive command-line interface for synthetic data generation
using Click and Rich for an interactive and user-friendly experience.

Features:
- Interactive data generation wizard
- Advanced synthesizer selection and configuration
- Real-time progress monitoring with Rich displays
- Quality assessment and validation
- Multi-tenant pattern generation
- Batch processing capabilities
- Configuration management
- Export in multiple formats
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import tempfile

import click
import pandas as pd

# Rich imports for beautiful CLI
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
    from rich.prompt import Prompt, Confirm, IntPrompt, FloatPrompt
    from rich.syntax import Syntax
    from rich.tree import Tree
    from rich.columns import Columns
    from rich.text import Text
    from rich.layout import Layout
    from rich.live import Live
    from rich.align import Align
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    print("Rich not available. Install with: pip install rich")
    sys.exit(1)

# Import our enhanced modules
try:
    from enhanced_data_generator import (
        EnhancedMultiTenantDataGenerator, 
        EnhancedDataGeneratorConfig,
        SynthesizerType,
        SynthesizerConfig,
        create_enhanced_generator
    )
    from data_quality_validator import DataQualityValidator, validate_synthetic_data
    from tenant_patterns import MultiTenantPatternGenerator, TenantPatternConfig, create_sample_tenant_data
    from data_generator import MultiTenantDataGenerator, DataGeneratorConfig
    MODULES_AVAILABLE = True
except ImportError as e:
    print(f"Required modules not available: {e}")
    MODULES_AVAILABLE = False

# Initialize Rich console
console = Console()

class CLIConfig:
    """CLI configuration and state management"""
    
    def __init__(self):
        self.config_file = Path.home() / '.sdv_cli_config.json'
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            except Exception:
                pass
        
        # Default configuration
        return {
            'output_dir': str(Path.cwd() / 'generated_data'),
            'database_url': 'postgresql://localhost/test',
            'default_synthesizer': 'auto',
            'enable_gpu': True,
            'quality_threshold': 0.8,
            'enable_plots': True
        }
    
    def save_config(self):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            console.print(f"[red]Failed to save config: {e}[/red]")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set configuration value"""
        self.config[key] = value
        self.save_config()

# Global CLI config
cli_config = CLIConfig()

@click.group()
@click.version_option(version="1.0.0", prog_name="SDV CLI")
def cli():
    """
    🚀 Enhanced Synthetic Data Generation CLI
    
    Generate high-quality synthetic data with advanced features including
    multiple synthesizer types, quality validation, and multi-tenant patterns.
    """
    if not MODULES_AVAILABLE:
        console.print("[red]Required modules not available. Please install dependencies.[/red]")
        raise click.Abort()

@cli.command()
def wizard():
    """🧙 Interactive data generation wizard"""
    console.print(Panel.fit("🧙 Welcome to the Synthetic Data Generation Wizard!", style="bold blue"))
    
    # Step 1: Choose generation mode
    generation_modes = {
        "1": "Generate from existing database",
        "2": "Generate sample data (no database required)",
        "3": "Generate multi-tenant patterns only",
        "4": "Quality assessment of existing data"
    }
    
    console.print("\n[bold]Choose generation mode:[/bold]")
    for key, value in generation_modes.items():
        console.print(f"  {key}. {value}")
    
    mode = Prompt.ask("Select mode", choices=list(generation_modes.keys()), default="2")
    
    if mode == "1":
        _wizard_database_generation()
    elif mode == "2":
        _wizard_sample_generation()
    elif mode == "3":
        _wizard_tenant_patterns()
    elif mode == "4":
        _wizard_quality_assessment()

def _wizard_database_generation():
    """Wizard for database-based generation"""
    console.print("\n[bold cyan]Database Generation Configuration[/bold cyan]")
    
    # Database URL
    default_db_url = cli_config.get('database_url')
    db_url = Prompt.ask("Database URL", default=default_db_url)
    cli_config.set('database_url', db_url)
    
    # Synthesizer selection
    synthesizer = _prompt_synthesizer_selection()
    
    # Output configuration
    output_dir = _prompt_output_configuration()
    
    # Advanced options
    advanced = Confirm.ask("Configure advanced options?", default=False)
    
    config = EnhancedDataGeneratorConfig()
    config.database_url = db_url
    config.synthesizer_config.synthesizer_type = synthesizer
    config.output_dir = Path(output_dir)
    
    if advanced:
        config = _configure_advanced_options(config)
    
    # Execute generation
    _execute_database_generation(config)

def _wizard_sample_generation():
    """Wizard for sample data generation"""
    console.print("\n[bold cyan]Sample Data Generation Configuration[/bold cyan]")
    
    # Number of organizations
    num_orgs = IntPrompt.ask("Number of organizations to generate", default=10, show_default=True)
    
    # Synthesizer selection
    synthesizer = _prompt_synthesizer_selection()
    
    # Include tenant patterns
    include_patterns = Confirm.ask("Include multi-tenant patterns (subscriptions, billing, etc.)?", default=True)
    
    # Output configuration
    output_dir = _prompt_output_configuration()
    
    # Advanced options
    advanced = Confirm.ask("Configure advanced options?", default=False)
    
    config = EnhancedDataGeneratorConfig()
    config.synthesizer_config.synthesizer_type = synthesizer
    config.output_dir = Path(output_dir)
    
    if advanced:
        config = _configure_advanced_options(config)
    
    # Execute generation
    _execute_sample_generation(config, num_orgs, include_patterns)

def _wizard_tenant_patterns():
    """Wizard for tenant patterns generation"""
    console.print("\n[bold cyan]Multi-Tenant Patterns Configuration[/bold cyan]")
    
    # Load existing data or generate sample
    use_existing = Confirm.ask("Use existing organizations and users data?", default=False)
    
    if use_existing:
        org_file = Prompt.ask("Path to organizations CSV file")
        users_file = Prompt.ask("Path to users CSV file")
        
        try:
            organizations = pd.read_csv(org_file)
            users = pd.read_csv(users_file)
        except Exception as e:
            console.print(f"[red]Error loading data: {e}[/red]")
            return
    else:
        num_orgs = IntPrompt.ask("Number of organizations for sample data", default=10)
        sample_data = create_sample_tenant_data(num_orgs)
        organizations = sample_data['organizations']
        users = sample_data['users']
    
    # Pattern configuration
    num_days = IntPrompt.ask("Number of days of historical data", default=90)
    
    # Output configuration
    output_dir = _prompt_output_configuration()
    
    # Execute generation
    _execute_tenant_patterns_generation(organizations, users, num_days, Path(output_dir))

def _wizard_quality_assessment():
    """Wizard for quality assessment"""
    console.print("\n[bold cyan]Data Quality Assessment Configuration[/bold cyan]")
    
    # Input files
    real_data_file = Prompt.ask("Path to real data CSV file")
    synthetic_data_file = Prompt.ask("Path to synthetic data CSV file")
    
    try:
        real_data = pd.read_csv(real_data_file)
        synthetic_data = pd.read_csv(synthetic_data_file)
    except Exception as e:
        console.print(f"[red]Error loading data: {e}[/red]")
        return
    
    # Table name
    table_name = Prompt.ask("Table name for report", default="data_table")
    
    # Output configuration
    output_dir = _prompt_output_configuration()
    
    # Execute assessment
    _execute_quality_assessment(real_data, synthetic_data, table_name, Path(output_dir))

def _prompt_synthesizer_selection() -> SynthesizerType:
    """Prompt for synthesizer selection"""
    synthesizers = {
        "auto": "Automatic selection (recommended)",
        "ctgan": "CTGAN - Best for categorical data",
        "tvae": "TVAE - Best for mixed data types",
        "copula_gan": "CopulaGAN - Best for complex correlations",
        "gaussian_copula": "Gaussian Copula - Fast, good for small datasets"
    }
    
    console.print("\n[bold]Select synthesizer:[/bold]")
    for key, value in synthesizers.items():
        console.print(f"  {key}: {value}")
    
    choice = Prompt.ask("Synthesizer", choices=list(synthesizers.keys()), default="auto")
    return SynthesizerType(choice)

def _prompt_output_configuration() -> str:
    """Prompt for output configuration"""
    default_output = cli_config.get('output_dir')
    output_dir = Prompt.ask("Output directory", default=default_output)
    cli_config.set('output_dir', output_dir)
    return output_dir

def _configure_advanced_options(config: EnhancedDataGeneratorConfig) -> EnhancedDataGeneratorConfig:
    """Configure advanced options"""
    console.print("\n[bold cyan]Advanced Configuration[/bold cyan]")
    
    # GPU settings
    if Confirm.ask("Enable GPU acceleration?", default=config.enable_gpu):
        config.enable_gpu = True
        config.synthesizer_config.use_gpu = True
    
    # Quality settings
    config.quality_threshold = FloatPrompt.ask("Quality threshold", default=config.quality_threshold)
    config.enable_quality_validation = Confirm.ask("Enable quality validation?", default=True)
    
    # Performance settings
    config.max_workers = IntPrompt.ask("Maximum worker threads", default=config.max_workers)
    config.memory_limit_gb = FloatPrompt.ask("Memory limit (GB)", default=config.memory_limit_gb)
    
    # Caching
    config.cache_enabled = Confirm.ask("Enable caching?", default=config.cache_enabled)
    
    # Export formats
    console.print("Available export formats: csv, parquet, json")
    formats_input = Prompt.ask("Export formats (comma-separated)", default="csv,parquet")
    config.export_formats = [f.strip() for f in formats_input.split(',')]
    
    return config

def _execute_database_generation(config: EnhancedDataGeneratorConfig):
    """Execute database-based generation"""
    console.print("\n[bold green]Starting database generation...[/bold green]")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        
        try:
            # Create generator
            task1 = progress.add_task("Initializing generator...", total=100)
            generator = create_enhanced_generator(config)
            progress.update(task1, advance=20)
            
            # Extract real data
            progress.update(task1, description="Extracting real data...")
            real_data = generator.get_real_data()
            progress.update(task1, advance=30)
            
            if not real_data:
                console.print("[red]No real data found in database[/red]")
                return
            
            # Generate synthetic data
            progress.update(task1, description="Generating synthetic data...")
            synthetic_data = generator.generate_synthetic_data_enhanced(real_data)
            progress.update(task1, advance=30)
            
            # Quality validation
            if config.enable_quality_validation:
                progress.update(task1, description="Validating quality...")
                _run_quality_validation(real_data, synthetic_data, config.output_dir)
                progress.update(task1, advance=20)
            
            progress.update(task1, advance=100)
            
        except Exception as e:
            console.print(f"[red]Generation failed: {e}[/red]")
            return
    
    _display_generation_results(synthetic_data, config.output_dir)

def _execute_sample_generation(config: EnhancedDataGeneratorConfig, num_orgs: int, include_patterns: bool):
    """Execute sample data generation"""
    console.print("\n[bold green]Starting sample data generation...[/bold green]")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        
        try:
            # Create generator
            task1 = progress.add_task("Initializing generator...", total=100)
            generator = create_enhanced_generator(config)
            progress.update(task1, advance=15)
            
            # Generate sample data
            progress.update(task1, description="Generating sample data...")
            sample_data = generator.create_sample_data(num_orgs)
            progress.update(task1, advance=25)
            
            # Enhanced generation if requested
            if config.synthesizer_config.synthesizer_type != SynthesizerType.AUTO or config.enable_quality_validation:
                progress.update(task1, description="Enhancing with SDV...")
                try:
                    enhanced_data = generator.generate_synthetic_data_enhanced(sample_data)
                    sample_data = enhanced_data
                except Exception as e:
                    console.print(f"[yellow]Enhanced generation failed, using sample data: {e}[/yellow]")
                progress.update(task1, advance=25)
            
            # Generate tenant patterns
            if include_patterns:
                progress.update(task1, description="Generating tenant patterns...")
                pattern_generator = MultiTenantPatternGenerator()
                patterns = pattern_generator.generate_all_tenant_patterns(
                    sample_data['organizations'], 
                    sample_data['users']
                )
                sample_data.update(patterns)
                progress.update(task1, advance=25)
            
            # Save results
            progress.update(task1, description="Saving results...")
            _save_data_results(sample_data, config.output_dir, config.export_formats)
            progress.update(task1, advance=10)
            
        except Exception as e:
            console.print(f"[red]Generation failed: {e}[/red]")
            return
    
    _display_generation_results(sample_data, config.output_dir)

def _execute_tenant_patterns_generation(organizations: pd.DataFrame, users: pd.DataFrame, 
                                      num_days: int, output_dir: Path):
    """Execute tenant patterns generation"""
    console.print("\n[bold green]Generating multi-tenant patterns...[/bold green]")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        
        try:
            task1 = progress.add_task("Generating patterns...", total=100)
            
            generator = MultiTenantPatternGenerator()
            
            # Generate subscriptions
            progress.update(task1, description="Generating subscriptions...")
            subscriptions = generator.generate_subscriptions(organizations)
            progress.update(task1, advance=20)
            
            # Generate billing
            progress.update(task1, description="Generating billing records...")
            billing = generator.generate_billing_records(subscriptions)
            progress.update(task1, advance=20)
            
            # Generate API usage
            progress.update(task1, description="Generating API usage logs...")
            api_logs = generator.generate_api_usage_logs(organizations, users, subscriptions, num_days)
            progress.update(task1, advance=20)
            
            # Generate audit logs
            progress.update(task1, description="Generating audit logs...")
            audit_logs = generator.generate_audit_logs(organizations, users, subscriptions, api_logs, num_days)
            progress.update(task1, advance=20)
            
            # Generate feature usage
            progress.update(task1, description="Generating feature usage...")
            feature_usage = generator.generate_feature_usage(organizations, users, subscriptions, num_days)
            progress.update(task1, advance=20)
            
            # Save results
            patterns = {
                'organizations': organizations,
                'users': users,
                'subscriptions': subscriptions,
                'billing_records': billing,
                'api_usage_logs': api_logs,
                'audit_logs': audit_logs,
                'feature_usage': feature_usage
            }
            
            generator.save_patterns_to_files(patterns, output_dir)
            
        except Exception as e:
            console.print(f"[red]Pattern generation failed: {e}[/red]")
            return
    
    _display_generation_results(patterns, output_dir)

def _execute_quality_assessment(real_data: pd.DataFrame, synthetic_data: pd.DataFrame, 
                               table_name: str, output_dir: Path):
    """Execute quality assessment"""
    console.print("\n[bold green]Running quality assessment...[/bold green]")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        
        try:
            task1 = progress.add_task("Assessing quality...", total=100)
            
            validator = DataQualityValidator(output_dir)
            progress.update(task1, advance=20)
            
            report = validator.validate_single_table(real_data, synthetic_data, table_name)
            progress.update(task1, advance=80)
            
        except Exception as e:
            console.print(f"[red]Quality assessment failed: {e}[/red]")
            return
    
    _display_quality_results(report)

def _run_quality_validation(real_data: Dict[str, pd.DataFrame], synthetic_data: Dict[str, pd.DataFrame], 
                          output_dir: Path):
    """Run quality validation for multiple tables"""
    validator = DataQualityValidator(output_dir)
    
    for table_name in real_data.keys():
        if table_name in synthetic_data:
            try:
                validator.validate_single_table(
                    real_data[table_name], 
                    synthetic_data[table_name], 
                    table_name
                )
            except Exception as e:
                console.print(f"[yellow]Quality validation failed for {table_name}: {e}[/yellow]")

def _save_data_results(data: Dict[str, pd.DataFrame], output_dir: Path, formats: List[str]):
    """Save data results in multiple formats"""
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True, parents=True)
    
    for table_name, df in data.items():
        for format_type in formats:
            if format_type == 'csv':
                file_path = output_path / f"{table_name}.csv"
                df.to_csv(file_path, index=False)
            elif format_type == 'parquet':
                file_path = output_path / f"{table_name}.parquet"
                df.to_parquet(file_path, index=False)
            elif format_type == 'json':
                file_path = output_path / f"{table_name}.json"
                df.to_json(file_path, orient='records', indent=2)

def _display_generation_results(data: Dict[str, pd.DataFrame], output_dir: Path):
    """Display generation results"""
    console.print("\n[bold green]✅ Generation completed successfully![/bold green]")
    
    # Create results table
    table = Table(title="Generated Data Summary")
    table.add_column("Table", style="cyan", no_wrap=True)
    table.add_column("Records", style="magenta", justify="right")
    table.add_column("Columns", style="green", justify="right")
    table.add_column("Memory Usage", style="yellow", justify="right")
    
    total_records = 0
    for table_name, df in data.items():
        memory_mb = df.memory_usage(deep=True).sum() / (1024 * 1024)
        table.add_row(
            table_name,
            f"{len(df):,}",
            str(len(df.columns)),
            f"{memory_mb:.1f} MB"
        )
        total_records += len(df)
    
    table.add_row("", "", "", "", style="bold")
    table.add_row("TOTAL", f"{total_records:,}", "", "", style="bold green")
    
    console.print(table)
    console.print(f"\n📁 Files saved to: [bold cyan]{output_dir}[/bold cyan]")

def _display_quality_results(report):
    """Display quality assessment results"""
    console.print("\n[bold green]📊 Quality Assessment Results[/bold green]")
    
    # Overall score panel
    score_color = "green" if report.overall_score >= 0.8 else "yellow" if report.overall_score >= 0.6 else "red"
    score_panel = Panel(
        f"[bold {score_color}]{report.overall_score:.3f}[/bold {score_color}]",
        title="Overall Quality Score",
        title_align="center"
    )
    console.print(score_panel)
    
    # Metrics table
    table = Table(title="Quality Metrics Details")
    table.add_column("Metric", style="cyan")
    table.add_column("Score", style="magenta", justify="right")
    table.add_column("Status", style="bold")
    table.add_column("Threshold", style="dim", justify="right")
    
    for metric, score in report.metric_scores.items():
        status = "✅ PASS" if score.passed else "❌ FAIL"
        status_style = "green" if score.passed else "red"
        
        table.add_row(
            metric.value.replace('_', ' ').title(),
            f"{score.score:.3f}",
            f"[{status_style}]{status}[/{status_style}]",
            f"{score.threshold:.2f}"
        )
    
    console.print(table)
    
    # Privacy level
    privacy_color = {"safe": "green", "low_risk": "yellow", "medium_risk": "orange", "high_risk": "red"}
    privacy_panel = Panel(
        f"[bold {privacy_color.get(report.privacy_level.value, 'white')}]{report.privacy_level.value.upper()}[/bold {privacy_color.get(report.privacy_level.value, 'white')}]",
        title="Privacy Level",
        title_align="center"
    )
    console.print(privacy_panel)
    
    # Recommendations
    if report.recommendations:
        console.print("\n[bold yellow]💡 Recommendations:[/bold yellow]")
        for i, recommendation in enumerate(report.recommendations, 1):
            console.print(f"  {i}. {recommendation}")

@cli.command()
@click.option('--num-orgs', default=10, help='Number of organizations to generate')
@click.option('--synthesizer', default='auto', type=click.Choice(['auto', 'ctgan', 'tvae', 'copula_gan', 'gaussian_copula']), 
              help='Synthesizer type to use')
@click.option('--output-dir', default='generated_data', help='Output directory')
@click.option('--include-patterns/--no-patterns', default=True, help='Include multi-tenant patterns')
@click.option('--gpu/--no-gpu', default=True, help='Enable GPU acceleration')
@click.option('--quality-check/--no-quality-check', default=False, help='Run quality validation')
def generate(num_orgs, synthesizer, output_dir, include_patterns, gpu, quality_check):
    """🚀 Generate synthetic data (non-interactive)"""
    
    console.print(Panel.fit("🚀 Generating Synthetic Data", style="bold blue"))
    
    # Configuration
    config = EnhancedDataGeneratorConfig()
    config.synthesizer_config.synthesizer_type = SynthesizerType(synthesizer)
    config.output_dir = Path(output_dir)
    config.enable_gpu = gpu
    config.enable_quality_validation = quality_check
    
    # Execute generation
    _execute_sample_generation(config, num_orgs, include_patterns)

@cli.command()
@click.option('--real-data', required=True, help='Path to real data CSV file')
@click.option('--synthetic-data', required=True, help='Path to synthetic data CSV file')
@click.option('--table-name', default='data_table', help='Table name for report')
@click.option('--output-dir', default='quality_reports', help='Output directory for reports')
def validate(real_data, synthetic_data, table_name, output_dir):
    """📊 Validate synthetic data quality"""
    
    console.print(Panel.fit("📊 Validating Data Quality", style="bold blue"))
    
    try:
        real_df = pd.read_csv(real_data)
        synthetic_df = pd.read_csv(synthetic_data)
    except Exception as e:
        console.print(f"[red]Error loading data: {e}[/red]")
        return
    
    _execute_quality_assessment(real_df, synthetic_df, table_name, Path(output_dir))

@cli.command()
@click.option('--organizations', help='Path to organizations CSV file')
@click.option('--users', help='Path to users CSV file')
@click.option('--num-orgs', default=10, help='Number of organizations for sample data')
@click.option('--num-days', default=90, help='Number of days of historical data')
@click.option('--output-dir', default='tenant_patterns', help='Output directory')
def patterns(organizations, users, num_orgs, num_days, output_dir):
    """🏢 Generate multi-tenant patterns"""
    
    console.print(Panel.fit("🏢 Generating Multi-Tenant Patterns", style="bold blue"))
    
    if organizations and users:
        try:
            orgs_df = pd.read_csv(organizations)
            users_df = pd.read_csv(users)
        except Exception as e:
            console.print(f"[red]Error loading data: {e}[/red]")
            return
    else:
        console.print("Using sample data...")
        sample_data = create_sample_tenant_data(num_orgs)
        orgs_df = sample_data['organizations']
        users_df = sample_data['users']
    
    _execute_tenant_patterns_generation(orgs_df, users_df, num_days, Path(output_dir))

@cli.command()
def config():
    """⚙️  Manage CLI configuration"""
    
    console.print(Panel.fit("⚙️ CLI Configuration", style="bold blue"))
    
    # Display current config
    config_table = Table(title="Current Configuration")
    config_table.add_column("Setting", style="cyan")
    config_table.add_column("Value", style="magenta")
    
    for key, value in cli_config.config.items():
        config_table.add_row(key, str(value))
    
    console.print(config_table)
    
    # Modify config
    if Confirm.ask("\nModify configuration?"):
        for key in cli_config.config.keys():
            current_value = cli_config.get(key)
            new_value = Prompt.ask(f"{key}", default=str(current_value))
            
            # Type conversion
            if isinstance(current_value, bool):
                new_value = new_value.lower() in ['true', 'yes', '1', 'on']
            elif isinstance(current_value, int):
                try:
                    new_value = int(new_value)
                except ValueError:
                    continue
            elif isinstance(current_value, float):
                try:
                    new_value = float(new_value)
                except ValueError:
                    continue
            
            cli_config.set(key, new_value)
        
        console.print("[green]✅ Configuration updated![/green]")

@cli.command()
@click.option('--output-dir', default='generated_data', help='Directory to analyze')
def analyze(output_dir):
    """📈 Analyze generated data"""
    
    console.print(Panel.fit("📈 Analyzing Generated Data", style="bold blue"))
    
    output_path = Path(output_dir)
    
    if not output_path.exists():
        console.print(f"[red]Directory not found: {output_dir}[/red]")
        return
    
    # Find CSV files
    csv_files = list(output_path.glob("*.csv"))
    
    if not csv_files:
        console.print(f"[yellow]No CSV files found in {output_dir}[/yellow]")
        return
    
    # Analyze each file
    analysis_table = Table(title="Data Analysis Summary")
    analysis_table.add_column("File", style="cyan")
    analysis_table.add_column("Records", style="magenta", justify="right")
    analysis_table.add_column("Columns", style="green", justify="right")
    analysis_table.add_column("Size", style="yellow", justify="right")
    analysis_table.add_column("Modified", style="dim")
    
    for csv_file in sorted(csv_files):
        try:
            df = pd.read_csv(csv_file)
            file_size = csv_file.stat().st_size
            modified_time = datetime.fromtimestamp(csv_file.stat().st_mtime)
            
            if file_size < 1024:
                size_str = f"{file_size} B"
            elif file_size < 1024 * 1024:
                size_str = f"{file_size / 1024:.1f} KB"
            else:
                size_str = f"{file_size / (1024 * 1024):.1f} MB"
            
            analysis_table.add_row(
                csv_file.name,
                f"{len(df):,}",
                str(len(df.columns)),
                size_str,
                modified_time.strftime("%Y-%m-%d %H:%M")
            )
            
        except Exception as e:
            analysis_table.add_row(
                csv_file.name,
                "[red]Error[/red]",
                "[red]Error[/red]",
                "[red]Error[/red]",
                f"[red]{str(e)[:20]}...[/red]"
            )
    
    console.print(analysis_table)

@cli.command()
def benchmark():
    """🏁 Benchmark synthesizer performance"""
    
    console.print(Panel.fit("🏁 Synthesizer Benchmark", style="bold blue"))
    
    # Create sample data for benchmarking
    console.print("Creating sample data for benchmarking...")
    sample_data = create_sample_tenant_data(5)
    
    config = EnhancedDataGeneratorConfig()
    config.benchmark_synthesizers = True
    config.output_dir = Path(tempfile.mkdtemp())
    
    generator = create_enhanced_generator(config)
    
    console.print("Running benchmark...")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        
        task = progress.add_task("Benchmarking synthesizers...", total=100)
        
        # Run benchmark
        results = generator.benchmark_synthesizers(sample_data)
        progress.update(task, advance=100)
    
    # Display results
    if results:
        for table_name, table_results in results.items():
            console.print(f"\n[bold]Benchmark Results for {table_name}:[/bold]")
            
            benchmark_table = Table()
            benchmark_table.add_column("Synthesizer", style="cyan")
            benchmark_table.add_column("Training Time (min)", style="magenta", justify="right")
            benchmark_table.add_column("Memory Usage (MB)", style="green", justify="right")
            benchmark_table.add_column("Quality Score", style="yellow", justify="right")
            benchmark_table.add_column("Recommended", style="bold")
            
            for synth_name, synth_results in table_results.items():
                if 'error' in synth_results:
                    benchmark_table.add_row(
                        synth_name,
                        "[red]Error[/red]",
                        "[red]Error[/red]",
                        "[red]Error[/red]",
                        "[red]No[/red]"
                    )
                else:
                    recommended = "✅ Yes" if synth_results.get('recommended', False) else "❌ No"
                    benchmark_table.add_row(
                        synth_name,
                        f"{synth_results.get('training_time', 0):.2f}",
                        f"{synth_results.get('memory_usage', 0):.1f}",
                        f"{synth_results.get('quality_score', 0):.3f}",
                        recommended
                    )
            
            console.print(benchmark_table)
    
    # Cleanup
    import shutil
    shutil.rmtree(config.output_dir, ignore_errors=True)

if __name__ == "__main__":
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {e}[/red]")
        import traceback
        console.print("[dim]" + traceback.format_exc() + "[/dim]")