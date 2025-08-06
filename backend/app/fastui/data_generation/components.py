"""
Data generation UI components for FastUI.

This module provides specialized UI components for data generation,
including real-time progress tracking, quality metrics, and interactive forms.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from uuid import UUID
from fastui import AnyComponent
from fastui.components import (
    Page, Heading, Paragraph, Div, Card, Grid, Table, Button, Link,
    Form, Input, Select, Textarea, Checkbox, Modal, Toast, Badge,
    Chart, Progress, Spinner, Tabs, Tab, Details, Summary
)
from fastui.events import GoToEvent, BackEvent, PageEvent
from .models import (
    GenerationProgress, GenerationResult, QualityMetrics, DataSchema,
    ColumnDefinition, GenerationMethod, DataType, ProgressStage,
    SchemaTemplate, ValidationResult
)
from ..config import ui_settings


class DataGenerationComponents:
    """Factory class for data generation UI components."""
    
    @staticmethod
    def create_generation_form(templates: Optional[List[SchemaTemplate]] = None) -> List[AnyComponent]:
        """Create interactive data generation form."""
        return [
            Heading("Generate Synthetic Data", level=1, class_name="mb-6"),
            
            # Configuration tabs
            Tabs(
                tabs=[
                    Tab(
                        name="basic",
                        title="Basic Configuration",
                        content=DataGenerationComponents._create_basic_config_form()
                    ),
                    Tab(
                        name="schema",
                        title="Data Schema",
                        content=DataGenerationComponents._create_schema_editor()
                    ),
                    Tab(
                        name="advanced",
                        title="Advanced Settings", 
                        content=DataGenerationComponents._create_advanced_settings()
                    ),
                    Tab(
                        name="templates",
                        title="Templates",
                        content=DataGenerationComponents._create_template_gallery(templates or [])
                    )
                ]
            ),
            
            # Generation actions
            Card(
                class_name="mt-6 p-6 bg-gray-50",
                components=[
                    Div(
                        class_name="flex justify-between items-center",
                        components=[
                            Div(
                                components=[
                                    Heading("Ready to Generate?", level=3, class_name="mb-2"),
                                    Paragraph("Review your configuration and start the generation process.", 
                                            class_name="text-gray-600")
                                ]
                            ),
                            Div(
                                class_name="flex space-x-3",
                                components=[
                                    Button(
                                        "Validate Schema",
                                        on_click=PageEvent(name="validate-schema"),
                                        class_name="btn-outline"
                                    ),
                                    Button(
                                        "Preview Data",
                                        on_click=PageEvent(name="preview-data"),
                                        class_name="btn-secondary"
                                    ),
                                    Button(
                                        "Generate Data",
                                        on_click=PageEvent(name="start-generation"),
                                        class_name="btn-primary"
                                    )
                                ]
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def _create_basic_config_form() -> List[AnyComponent]:
        """Create basic configuration form."""
        return [
            Card(
                class_name="p-6",
                components=[
                    Grid(
                        columns=2,
                        gap=6,
                        components=[
                            Div(
                                components=[
                                    Input(
                                        name="dataset_name",
                                        title="Dataset Name",
                                        required=True,
                                        placeholder="e.g., Customer Database"
                                    ),
                                    Input(
                                        name="num_rows",
                                        title="Number of Rows",
                                        input_type="number",
                                        required=True,
                                        placeholder="1000",
                                        help_text="Maximum: 1,000,000 rows"
                                    ),
                                    Select(
                                        name="generation_method",
                                        title="Generation Method",
                                        options=[
                                            {"label": "Faker (Fast)", "value": "faker"},
                                            {"label": "SDV Gaussian (Balanced)", "value": "sdv_gaussian"},
                                            {"label": "SDV Copula (Advanced)", "value": "sdv_copula"},
                                            {"label": "CTGAN (Deep Learning)", "value": "sdv_ctgan"},
                                            {"label": "TableGAN (Deep Learning)", "value": "sdv_tablegan"},
                                            {"label": "TVAE (Deep Learning)", "value": "sdv_tvae"}
                                        ],
                                        initial="faker"
                                    )
                                ]
                            ),
                            Div(
                                components=[
                                    Select(
                                        name="output_format",
                                        title="Output Format",
                                        options=[
                                            {"label": "CSV", "value": "csv"},
                                            {"label": "JSON", "value": "json"},
                                            {"label": "Parquet", "value": "parquet"},
                                            {"label": "Excel", "value": "xlsx"},
                                            {"label": "SQL Insert", "value": "sql"}
                                        ],
                                        initial="csv"
                                    ),
                                    Input(
                                        name="output_filename",
                                        title="Custom Filename (Optional)",
                                        placeholder="Leave empty for auto-generated name"
                                    ),
                                    Div(
                                        class_name="space-y-2 mt-4",
                                        components=[
                                            Checkbox(
                                                name="include_metadata",
                                                title="Include generation metadata",
                                                initial=True
                                            ),
                                            Checkbox(
                                                name="perform_quality_check",
                                                title="Perform quality assessment",
                                                initial=True
                                            )
                                        ]
                                    )
                                ]
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def _create_schema_editor() -> List[AnyComponent]:
        """Create interactive schema editor."""
        return [
            Card(
                class_name="p-6",
                components=[
                    Div(
                        class_name="flex justify-between items-center mb-4",
                        components=[
                            Heading("Data Schema", level=3),
                            Button(
                                "Add Column",
                                on_click=PageEvent(name="add-column"),
                                class_name="btn-primary btn-sm"
                            )
                        ]
                    ),
                    
                    # Schema editor (in real implementation, this would be more interactive)
                    Div(
                        class_name="space-y-4",
                        components=[
                            Div(
                                class_name="p-4 border border-gray-200 rounded-md",
                                components=[
                                    Div(
                                        class_name="flex justify-between items-center mb-2",
                                        components=[
                                            Heading("id (Primary Key)", level=4),
                                            Button("Edit", class_name="btn-xs btn-outline")
                                        ]
                                    ),
                                    Paragraph("Type: Integer, Auto-increment, Not Null", 
                                            class_name="text-sm text-gray-600")
                                ]
                            ),
                            Div(
                                class_name="p-4 border border-gray-200 rounded-md",
                                components=[
                                    Div(
                                        class_name="flex justify-between items-center mb-2",
                                        components=[
                                            Heading("name", level=4),
                                            Button("Edit", class_name="btn-xs btn-outline")
                                        ]
                                    ),
                                    Paragraph("Type: String, Length: 100, Faker: name", 
                                            class_name="text-sm text-gray-600")
                                ]
                            ),
                            Div(
                                class_name="p-4 border border-gray-200 rounded-md",
                                components=[
                                    Div(
                                        class_name="flex justify-between items-center mb-2",
                                        components=[
                                            Heading("email", level=4),
                                            Button("Edit", class_name="btn-xs btn-outline")
                                        ]
                                    ),
                                    Paragraph("Type: Email, Unique: True, Faker: email", 
                                            class_name="text-sm text-gray-600")
                                ]
                            )
                        ]
                    ),
                    
                    # Raw JSON editor fallback
                    Details(
                        summary=Summary("Advanced: Edit Raw JSON Schema"),
                        open=False,
                        components=[
                            Textarea(
                                name="schema_json",
                                title="Schema JSON",
                                rows=15,
                                placeholder='{\n  "table_name": "users",\n  "columns": [\n    {\n      "name": "id",\n      "data_type": "integer",\n      "primary_key": true\n    }\n  ]\n}',
                                class_name="font-mono text-sm"
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def _create_advanced_settings() -> List[AnyComponent]:
        """Create advanced settings form."""
        return [
            Grid(
                columns=2,
                gap=6,
                components=[
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Performance Settings", level=3, class_name="mb-4"),
                            Input(
                                name="batch_size",
                                title="Batch Size",
                                input_type="number",
                                placeholder="1000",
                                help_text="Rows processed per batch"
                            ),
                            Input(
                                name="parallel_workers",
                                title="Parallel Workers",
                                input_type="number",
                                placeholder="1",
                                help_text="Number of parallel processing threads"
                            ),
                            Input(
                                name="memory_limit_mb",
                                title="Memory Limit (MB)",
                                input_type="number",
                                placeholder="512",
                                help_text="Maximum memory usage"
                            ),
                            Input(
                                name="seed",
                                title="Random Seed",
                                input_type="number",
                                placeholder="Leave empty for random",
                                help_text="For reproducible results"
                            )
                        ]
                    ),
                    Card(
                        class_name="p-6",
                        components=[
                            Heading("Quality & Privacy", level=3, class_name="mb-4"),
                            Select(
                                name="privacy_level",
                                title="Privacy Level",
                                options=[
                                    {"label": "None", "value": "none"},
                                    {"label": "Low", "value": "low"},
                                    {"label": "Medium", "value": "medium"},
                                    {"label": "High", "value": "high"}
                                ],
                                initial="medium"
                            ),
                            Input(
                                name="quality_threshold",
                                title="Quality Threshold",
                                input_type="number",
                                placeholder="0.8",
                                help_text="Minimum quality score (0.0-1.0)"
                            ),
                            Input(
                                name="max_retries",
                                title="Max Retries",
                                input_type="number",
                                placeholder="3",
                                help_text="Retry failed generations"
                            ),
                            Input(
                                name="quality_sample_size",
                                title="Quality Sample Size",
                                input_type="number",
                                placeholder="Leave empty for full dataset",
                                help_text="Rows to sample for quality assessment"
                            )
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def _create_template_gallery(templates: List[SchemaTemplate]) -> List[AnyComponent]:
        """Create template gallery."""
        template_cards = []
        
        if not templates:
            # Mock templates for demonstration
            templates = [
                {
                    "id": "customers",
                    "name": "Customer Database",
                    "description": "Typical customer information with demographics",
                    "category": "Business",
                    "difficulty_level": "beginner",
                    "estimated_rows": 1000,
                    "tags": ["customers", "demographics", "business"]
                },
                {
                    "id": "sales",
                    "name": "Sales Transactions",
                    "description": "E-commerce sales data with products and orders",
                    "category": "E-commerce",
                    "difficulty_level": "intermediate", 
                    "estimated_rows": 5000,
                    "tags": ["sales", "transactions", "e-commerce"]
                },
                {
                    "id": "financial",
                    "name": "Financial Records",
                    "description": "Banking and financial transaction data",
                    "category": "Finance",
                    "difficulty_level": "advanced",
                    "estimated_rows": 10000,
                    "tags": ["finance", "banking", "transactions"]
                }
            ]
        
        for template in templates:
            difficulty_colors = {
                "beginner": "bg-green-100 text-green-800",
                "intermediate": "bg-yellow-100 text-yellow-800", 
                "advanced": "bg-red-100 text-red-800"
            }
            
            template_cards.append(
                Card(
                    class_name="p-4 hover:shadow-md transition-shadow cursor-pointer",
                    components=[
                        Div(
                            class_name="flex justify-between items-start mb-2",
                            components=[
                                Heading(template["name"], level=4),
                                Badge(
                                    template["difficulty_level"].title(),
                                    class_name=difficulty_colors.get(template["difficulty_level"], "bg-gray-100 text-gray-800")
                                )
                            ]
                        ),
                        Paragraph(template["description"], class_name="text-sm text-gray-600 mb-3"),
                        Div(
                            class_name="flex justify-between items-center text-xs text-gray-500 mb-3",
                            components=[
                                Paragraph(f"~{template['estimated_rows']:,} rows"),
                                Paragraph(template["category"])
                            ]
                        ),
                        # Tags
                        Div(
                            class_name="flex flex-wrap gap-1 mb-3",
                            components=[
                                Badge(tag, class_name="bg-blue-100 text-blue-800 text-xs")
                                for tag in template.get("tags", [])[:3]
                            ]
                        ),
                        Button(
                            "Use Template",
                            on_click=PageEvent(name="load-template", data={"template_id": template["id"]}),
                            class_name="w-full btn-primary btn-sm"
                        )
                    ]
                )
            )
        
        return [
            Card(
                class_name="p-6",
                components=[
                    Heading("Schema Templates", level=3, class_name="mb-4"),
                    Paragraph(
                        "Choose from pre-built schemas to get started quickly.",
                        class_name="text-gray-600 mb-6"
                    ),
                    Grid(
                        columns=3,
                        gap=4,
                        components=template_cards
                    )
                ]
            )
        ]
    
    @staticmethod
    def create_real_time_progress(progress: GenerationProgress) -> AnyComponent:
        """Create real-time progress tracking component."""
        stage_colors = {
            ProgressStage.INITIALIZING: "text-blue-600",
            ProgressStage.VALIDATING_SCHEMA: "text-purple-600",
            ProgressStage.PREPARING_DATA: "text-yellow-600",
            ProgressStage.TRAINING_MODEL: "text-orange-600",
            ProgressStage.GENERATING_DATA: "text-blue-600",
            ProgressStage.VALIDATING_OUTPUT: "text-purple-600",
            ProgressStage.SAVING_RESULTS: "text-green-600",
            ProgressStage.COMPUTING_QUALITY: "text-indigo-600",
            ProgressStage.COMPLETED: "text-green-600",
            ProgressStage.FAILED: "text-red-600"
        }
        
        return Card(
            class_name="p-6",
            components=[
                # Header with status
                Div(
                    class_name="flex justify-between items-center mb-6",
                    components=[
                        Heading("Generation Progress", level=2),
                        Div(
                            class_name="flex items-center space-x-3",
                            components=[
                                Spinner() if progress.stage not in [ProgressStage.COMPLETED, ProgressStage.FAILED] else Div(),
                                Paragraph(
                                    progress.stage.value.replace("_", " ").title(),
                                    class_name=f"font-medium {stage_colors.get(progress.stage, 'text-gray-600')}"
                                )
                            ]
                        )
                    ]
                ),
                
                # Main progress bar
                Div(
                    class_name="mb-6",
                    components=[
                        Div(
                            class_name="flex justify-between text-sm text-gray-600 mb-2",
                            components=[
                                Paragraph(progress.current_step),
                                Paragraph(f"{progress.progress_percent:.1f}%")
                            ]
                        ),
                        Progress(
                            value=progress.progress_percent,
                            class_name="h-3"
                        ),
                        Div(
                            class_name="flex justify-between text-xs text-gray-500 mt-1",
                            components=[
                                Paragraph(f"Step {progress.current_step_number} of {progress.total_steps}"),
                                Paragraph(f"Elapsed: {progress.elapsed_seconds:.1f}s")
                            ]
                        )
                    ]
                ),
                
                # Progress details grid
                Grid(
                    columns=2,
                    gap=6,
                    components=[
                        # Data progress
                        Card(
                            class_name="p-4 bg-gray-50",
                            components=[
                                Heading("Data Progress", level=4, class_name="mb-3"),
                                Div(
                                    class_name="space-y-2",
                                    components=[
                                        Div(
                                            class_name="flex justify-between text-sm",
                                            components=[
                                                Paragraph("Rows Generated:"),
                                                Paragraph(f"{progress.rows_completed:,} / {progress.rows_total:,}")
                                            ]
                                        ),
                                        Progress(
                                            value=(progress.rows_completed / progress.rows_total * 100) if progress.rows_total > 0 else 0,
                                            class_name="h-2"
                                        ),
                                        Div(
                                            class_name="flex justify-between text-sm",
                                            components=[
                                                Paragraph("Batches:"),
                                                Paragraph(f"{progress.current_batch} / {progress.total_batches}")
                                            ]
                                        ),
                                        Div(
                                            class_name="flex justify-between text-sm",
                                            components=[
                                                Paragraph("Speed:"),
                                                Paragraph(f"{progress.rows_per_second:.1f} rows/sec" if progress.rows_per_second else "Calculating...")
                                            ]
                                        )
                                    ]
                                )
                            ]
                        ),
                        
                        # System metrics
                        Card(
                            class_name="p-4 bg-gray-50",
                            components=[
                                Heading("System Metrics", level=4, class_name="mb-3"),
                                Div(
                                    class_name="space-y-2",
                                    components=[
                                        Div(
                                            class_name="flex justify-between text-sm",
                                            components=[
                                                Paragraph("Memory Usage:"),
                                                Paragraph(f"{progress.memory_usage_mb:.1f} MB" if progress.memory_usage_mb else "N/A")
                                            ]
                                        ),
                                        Progress(
                                            value=min((progress.memory_usage_mb or 0) / 1024 * 100, 100),
                                            class_name="h-2"
                                        ) if progress.memory_usage_mb else Div(),
                                        Div(
                                            class_name="flex justify-between text-sm",
                                            components=[
                                                Paragraph("CPU Usage:"),
                                                Paragraph(f"{progress.cpu_usage_percent:.1f}%" if progress.cpu_usage_percent else "N/A")
                                            ]
                                        ),
                                        Div(
                                            class_name="flex justify-between text-sm",
                                            components=[
                                                Paragraph("ETA:"),
                                                Paragraph(
                                                    progress.estimated_completion.strftime("%H:%M:%S") 
                                                    if progress.estimated_completion else "Calculating..."
                                                )
                                            ]
                                        )
                                    ]
                                )
                            ]
                        )
                    ]
                ),
                
                # Status message and warnings
                Div(
                    class_name="mt-6",
                    components=[
                        Div(
                            class_name="p-3 bg-blue-50 border border-blue-200 rounded-md mb-3",
                            components=[
                                Paragraph(progress.status_message, class_name="text-blue-800 text-sm")
                            ]
                        ) if progress.status_message else Div(),
                        
                        # Warnings
                        Div(
                            class_name="space-y-2",
                            components=[
                                Div(
                                    class_name="p-3 bg-yellow-50 border border-yellow-200 rounded-md",
                                    components=[
                                        Paragraph(warning, class_name="text-yellow-800 text-sm")
                                    ]
                                )
                                for warning in progress.warnings
                            ]
                        ) if progress.warnings else Div(),
                        
                        # Error message
                        Div(
                            class_name="p-3 bg-red-50 border border-red-200 rounded-md",
                            components=[
                                Paragraph(progress.error_message, class_name="text-red-800 text-sm")
                            ]
                        ) if progress.error_message else Div()
                    ]
                ),
                
                # Quality metrics (if available)
                Div(
                    class_name="mt-6",
                    components=[
                        Card(
                            class_name="p-4 bg-green-50",
                            components=[
                                Heading("Quality Assessment", level=4, class_name="mb-3"),
                                Div(
                                    class_name="flex justify-between items-center",
                                    components=[
                                        Paragraph("Overall Score:"),
                                        Paragraph(
                                            f"{progress.quality_score:.1%}",
                                            class_name="text-2xl font-bold text-green-600"
                                        )
                                    ]
                                ),
                                Progress(
                                    value=progress.quality_score * 100,
                                    class_name="mt-2"
                                ) if progress.quality_score else Div()
                            ]
                        )
                    ]
                ) if progress.quality_score else Div()
            ]
        )
    
    @staticmethod
    def create_validation_results(validation: ValidationResult) -> AnyComponent:
        """Create schema validation results component."""
        return Card(
            class_name="p-6",
            components=[
                Div(
                    class_name="flex items-center space-x-3 mb-4",
                    components=[
                        Div(
                            class_name=f"w-6 h-6 rounded-full {'bg-green-500' if validation.is_valid else 'bg-red-500'}"
                        ),
                        Heading(
                            "Schema Validation Results" if validation.is_valid else "Schema Validation Failed",
                            level=3,
                            class_name=f"{'text-green-800' if validation.is_valid else 'text-red-800'}"
                        )
                    ]
                ),
                
                # Errors
                Div(
                    class_name="mb-4",
                    components=[
                        Heading("Errors", level=4, class_name="text-red-800 mb-2"),
                        Div(
                            class_name="space-y-1",
                            components=[
                                Div(
                                    class_name="p-2 bg-red-50 border border-red-200 rounded text-sm text-red-800",
                                    components=[Paragraph(error)]
                                )
                                for error in validation.errors
                            ]
                        )
                    ]
                ) if validation.errors else Div(),
                
                # Warnings
                Div(
                    class_name="mb-4",
                    components=[
                        Heading("Warnings", level=4, class_name="text-yellow-800 mb-2"),
                        Div(
                            class_name="space-y-1",
                            components=[
                                Div(
                                    class_name="p-2 bg-yellow-50 border border-yellow-200 rounded text-sm text-yellow-800",
                                    components=[Paragraph(warning)]
                                )
                                for warning in validation.warnings
                            ]
                        )
                    ]
                ) if validation.warnings else Div(),
                
                # Suggestions
                Div(
                    class_name="mb-4",
                    components=[
                        Heading("Suggestions", level=4, class_name="text-blue-800 mb-2"),
                        Div(
                            class_name="space-y-1",
                            components=[
                                Div(
                                    class_name="p-2 bg-blue-50 border border-blue-200 rounded text-sm text-blue-800",
                                    components=[Paragraph(suggestion)]
                                )
                                for suggestion in validation.suggestions
                            ]
                        )
                    ]
                ) if validation.suggestions else Div(),
                
                # Estimates
                Div(
                    class_name="mt-6 p-4 bg-gray-50 rounded-md",
                    components=[
                        Heading("Estimates", level=4, class_name="mb-3"),
                        Grid(
                            columns=2,
                            gap=4,
                            components=[
                                Div(
                                    components=[
                                        Paragraph("Generation Time:", class_name="text-sm font-medium"),
                                        Paragraph(
                                            f"{validation.estimated_generation_time} seconds" 
                                            if validation.estimated_generation_time else "Unable to estimate",
                                            class_name="text-lg text-gray-900"
                                        )
                                    ]
                                ),
                                Div(
                                    components=[
                                        Paragraph("Memory Usage:", class_name="text-sm font-medium"),
                                        Paragraph(
                                            f"{validation.estimated_memory_usage} MB" 
                                            if validation.estimated_memory_usage else "Unable to estimate",
                                            class_name="text-lg text-gray-900"
                                        )
                                    ]
                                )
                            ]
                        )
                    ]
                )
            ]
        )