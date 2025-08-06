"""
Pydantic models for data generation UI components.

These models define the data structures used by the data generation
interface for real-time progress tracking and configuration.
"""

from typing import Optional, List, Dict, Any, Union, Literal
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, validator
from enum import Enum
import json


class GenerationMethod(str, Enum):
    """Available data generation methods."""
    FAKER = "faker"
    SDV_GAUSSIAN = "sdv_gaussian"
    SDV_COPULA = "sdv_copula"
    SDV_CTGAN = "sdv_ctgan"
    SDV_TABLEGAN = "sdv_tablegan"
    SDV_TVAE = "sdv_tvae"


class DataType(str, Enum):
    """Supported data types."""
    INTEGER = "integer"
    FLOAT = "float" 
    STRING = "string"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    EMAIL = "email"
    PHONE = "phone"
    ADDRESS = "address"
    NAME = "name"
    TEXT = "text"
    UUID = "uuid"
    JSON = "json"


class ProgressStage(str, Enum):
    """Generation progress stages."""
    INITIALIZING = "initializing"
    VALIDATING_SCHEMA = "validating_schema"
    PREPARING_DATA = "preparing_data"
    TRAINING_MODEL = "training_model"
    GENERATING_DATA = "generating_data"
    VALIDATING_OUTPUT = "validating_output"
    SAVING_RESULTS = "saving_results"
    COMPUTING_QUALITY = "computing_quality"
    COMPLETED = "completed"
    FAILED = "failed"


class ColumnConstraint(BaseModel):
    """Column constraint definition."""
    type: str = Field(description="Constraint type")
    value: Any = Field(description="Constraint value")
    message: Optional[str] = Field(None, description="Error message if constraint violated")


class ColumnDefinition(BaseModel):
    """Enhanced column definition with generation parameters."""
    name: str = Field(description="Column name")
    data_type: DataType = Field(description="Data type")
    nullable: bool = Field(default=True, description="Can contain null values")
    unique: bool = Field(default=False, description="Must be unique")
    primary_key: bool = Field(default=False, description="Is primary key")
    
    # Generation parameters
    generation_method: Optional[str] = Field(None, description="Specific generation method")
    distribution: Optional[Dict[str, Any]] = Field(None, description="Statistical distribution parameters")
    pattern: Optional[str] = Field(None, description="Regex pattern for string generation")
    min_value: Optional[Union[int, float]] = Field(None, description="Minimum value")
    max_value: Optional[Union[int, float]] = Field(None, description="Maximum value")
    choices: Optional[List[Any]] = Field(None, description="List of possible values")
    weights: Optional[List[float]] = Field(None, description="Weights for choices")
    format_string: Optional[str] = Field(None, description="Format string for generated values")
    
    # Relationships
    foreign_key: Optional[str] = Field(None, description="Foreign key reference")
    correlation_with: Optional[str] = Field(None, description="Correlated with column")
    correlation_strength: Optional[float] = Field(None, ge=-1.0, le=1.0, description="Correlation strength")
    
    # Constraints
    constraints: Optional[List[ColumnConstraint]] = Field(None, description="Data constraints")
    
    # Examples and training data
    examples: Optional[List[Any]] = Field(None, description="Example values")
    training_data_column: Optional[str] = Field(None, description="Reference column in training data")


class DataSchema(BaseModel):
    """Complete data schema definition."""
    table_name: str = Field(description="Target table name")
    columns: List[ColumnDefinition] = Field(description="Column definitions")
    
    # Table-level constraints
    unique_together: Optional[List[List[str]]] = Field(None, description="Composite unique constraints")
    relationships: Optional[List[Dict[str, Any]]] = Field(None, description="Inter-table relationships")
    
    # Generation settings
    generation_method: GenerationMethod = Field(default=GenerationMethod.FAKER, description="Primary generation method")
    use_training_data: bool = Field(default=False, description="Use training data for model-based generation")
    training_data_path: Optional[str] = Field(None, description="Path to training data")
    
    # Quality settings
    quality_threshold: float = Field(default=0.8, ge=0.0, le=1.0, description="Minimum quality threshold")
    max_retries: int = Field(default=3, ge=0, le=10, description="Maximum generation retries")
    
    # Metadata
    description: Optional[str] = Field(None, description="Schema description")
    tags: Optional[List[str]] = Field(None, description="Schema tags")
    version: str = Field(default="1.0", description="Schema version")
    created_by: Optional[str] = Field(None, description="Schema creator")
    
    @validator('columns')
    def validate_columns(cls, v):
        """Validate column definitions."""
        if not v:
            raise ValueError("At least one column is required")
        
        names = [col.name for col in v]
        if len(names) != len(set(names)):
            raise ValueError("Column names must be unique")
        
        # Check for primary key
        primary_keys = [col for col in v if col.primary_key]
        if len(primary_keys) > 1:
            raise ValueError("Only one primary key allowed")
        
        return v


class GenerationConfig(BaseModel):
    """Data generation configuration."""
    dataset_name: str = Field(min_length=1, max_length=100, description="Dataset name")
    num_rows: int = Field(ge=1, le=1000000, description="Number of rows to generate")
    schema: DataSchema = Field(description="Data schema")
    
    # Output settings
    output_format: Literal["csv", "json", "parquet", "xlsx", "sql"] = Field(default="csv", description="Output format")
    output_filename: Optional[str] = Field(None, description="Custom output filename")
    include_metadata: bool = Field(default=True, description="Include generation metadata")
    
    # Quality settings
    perform_quality_check: bool = Field(default=True, description="Perform quality assessment")
    quality_sample_size: Optional[int] = Field(None, description="Sample size for quality assessment")
    
    # Performance settings
    batch_size: int = Field(default=1000, ge=100, le=10000, description="Generation batch size")
    parallel_workers: int = Field(default=1, ge=1, le=8, description="Number of parallel workers")
    memory_limit_mb: Optional[int] = Field(None, description="Memory limit in MB")
    
    # Advanced settings
    seed: Optional[int] = Field(None, description="Random seed for reproducibility")
    privacy_level: Literal["none", "low", "medium", "high"] = Field(default="medium", description="Privacy protection level")
    
    @validator('num_rows')
    def validate_num_rows(cls, v, values):
        """Validate number of rows based on generation method."""
        if 'schema' in values:
            method = values['schema'].generation_method
            if method in [GenerationMethod.SDV_CTGAN, GenerationMethod.SDV_TABLEGAN, GenerationMethod.SDV_TVAE]:
                if v > 100000:
                    raise ValueError("Deep learning methods limited to 100,000 rows")
        return v


class GenerationProgress(BaseModel):
    """Real-time generation progress."""
    job_id: UUID
    stage: ProgressStage
    progress_percent: float = Field(ge=0.0, le=100.0)
    current_step: str
    total_steps: int
    current_step_number: int
    
    # Timing information
    started_at: datetime
    estimated_completion: Optional[datetime] = None
    elapsed_seconds: float = 0.0
    
    # Progress details
    rows_completed: int = 0
    rows_total: int
    current_batch: int = 0
    total_batches: int = 0
    
    # Status information
    status_message: str = ""
    warnings: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    
    # Performance metrics
    rows_per_second: Optional[float] = None
    memory_usage_mb: Optional[float] = None
    cpu_usage_percent: Optional[float] = None
    
    # Quality metrics (available during validation)
    quality_score: Optional[float] = None
    quality_metrics: Optional[Dict[str, float]] = None


class GenerationResult(BaseModel):
    """Generation job result."""
    job_id: UUID
    status: Literal["completed", "failed", "cancelled"]
    
    # File information
    output_file_path: Optional[str] = None
    output_file_size_mb: Optional[float] = None
    output_file_url: Optional[str] = None
    
    # Generation statistics  
    rows_generated: int = 0
    generation_time_seconds: float = 0.0
    average_rows_per_second: float = 0.0
    
    # Quality assessment
    quality_score: Optional[float] = None
    quality_report: Optional[Dict[str, Any]] = None
    quality_report_url: Optional[str] = None
    
    # Metadata
    metadata: Optional[Dict[str, Any]] = None
    warnings: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    
    # Resource usage
    peak_memory_mb: Optional[float] = None
    total_cpu_seconds: Optional[float] = None


class QualityMetrics(BaseModel):
    """Detailed quality assessment metrics."""
    overall_score: float = Field(ge=0.0, le=1.0)
    
    # Statistical metrics
    statistical_similarity: Optional[float] = Field(None, ge=0.0, le=1.0, description="Similarity to training data")
    distribution_match: Optional[float] = Field(None, ge=0.0, le=1.0, description="Distribution matching score")
    correlation_preservation: Optional[float] = Field(None, ge=0.0, le=1.0, description="Correlation preservation")
    
    # Data quality metrics
    completeness: float = Field(ge=0.0, le=1.0, description="Data completeness")
    validity: float = Field(ge=0.0, le=1.0, description="Data validity")
    consistency: float = Field(ge=0.0, le=1.0, description="Data consistency")
    uniqueness: float = Field(ge=0.0, le=1.0, description="Data uniqueness")
    accuracy: float = Field(ge=0.0, le=1.0, description="Data accuracy")
    
    # Column-level metrics
    column_metrics: Optional[Dict[str, Dict[str, float]]] = Field(None, description="Per-column quality metrics")
    
    # Constraint validation
    constraint_violations: Optional[List[Dict[str, Any]]] = Field(None, description="Constraint violations")
    constraint_pass_rate: float = Field(default=1.0, ge=0.0, le=1.0, description="Constraint pass rate")
    
    # Privacy metrics
    privacy_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Privacy protection score")
    identifiability_risk: Optional[float] = Field(None, ge=0.0, le=1.0, description="Re-identification risk")


class WebSocketMessage(BaseModel):
    """WebSocket message format."""
    type: Literal["progress", "error", "complete", "ping", "pong"]
    job_id: Optional[UUID] = None
    data: Optional[Union[GenerationProgress, GenerationResult, Dict[str, Any]]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    session_id: Optional[str] = None


class SchemaTemplate(BaseModel):
    """Predefined schema template."""
    id: str
    name: str
    description: str
    category: str
    schema: DataSchema
    
    # Template metadata
    difficulty_level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    estimated_rows: int = 1000
    estimated_generation_time_seconds: int = 60
    tags: List[str] = Field(default_factory=list)
    
    # Usage statistics
    usage_count: int = 0
    rating: Optional[float] = Field(None, ge=1.0, le=5.0)
    
    # Template content
    sample_data: Optional[List[Dict[str, Any]]] = None
    documentation: Optional[str] = None
    tutorial_url: Optional[str] = None


class GenerationJob(BaseModel):
    """Complete generation job information."""
    id: UUID
    user_id: UUID
    organization_id: UUID
    
    # Configuration
    config: GenerationConfig
    
    # Status and progress
    status: Literal["pending", "running", "completed", "failed", "cancelled"]
    progress: Optional[GenerationProgress] = None
    result: Optional[GenerationResult] = None
    
    # Timestamps
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Resource tracking
    assigned_worker: Optional[str] = None
    priority: int = Field(default=5, ge=1, le=10, description="Job priority (1=highest, 10=lowest)")
    
    class Config:
        from_attributes = True


class BatchGenerationRequest(BaseModel):
    """Batch generation request for multiple datasets."""
    name: str = Field(description="Batch name")
    jobs: List[GenerationConfig] = Field(description="Generation jobs")
    
    # Batch settings
    parallel_execution: bool = Field(default=False, description="Execute jobs in parallel")
    stop_on_error: bool = Field(default=True, description="Stop batch if any job fails")
    notification_email: Optional[str] = Field(None, description="Email for batch completion notification")
    
    # Scheduling
    schedule_at: Optional[datetime] = Field(None, description="Schedule batch for later execution")
    max_execution_time_minutes: int = Field(default=60, description="Maximum execution time")


class ValidationResult(BaseModel):
    """Schema validation result."""
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    estimated_generation_time: Optional[int] = Field(None, description="Estimated time in seconds")
    estimated_memory_usage: Optional[int] = Field(None, description="Estimated memory in MB")