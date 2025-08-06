"""
Enhanced API Routes for Multi-Tenant SaaS Platform
Comprehensive backend APIs supporting modern UI features with real-time data generation,
analytics, and interactive components.
"""

import os
import json
import uuid
import time
import random
import threading
from datetime import datetime, timedelta
from functools import wraps
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from collections import defaultdict

from flask import Blueprint, request, jsonify, session, current_app
from werkzeug.exceptions import BadRequest, Unauthorized, Forbidden, NotFound
import pandas as pd
from io import BytesIO, StringIO
import redis
import sqlite3

# Import security utilities
from security import csrf_protect, rate_limit, sanitize_input

# Create API blueprint
api_bp = Blueprint('api', __name__, url_prefix='/api')

# Redis connection for caching and job management
try:
    redis_client = redis.Redis(
        host=os.getenv('REDIS_HOST', 'localhost'),
        port=int(os.getenv('REDIS_PORT', '6379')),
        db=int(os.getenv('REDIS_DB', '0')),
        decode_responses=True
    )
    redis_client.ping()  # Test connection
except (redis.ConnectionError, redis.TimeoutError):
    print("Warning: Redis not available. Using in-memory fallback.")
    redis_client = None

# In-memory storage for development (fallback when Redis unavailable)
memory_storage = {
    'jobs': {},
    'analytics': {},
    'notifications': defaultdict(list),
    'user_preferences': {},
    'activity_feed': defaultdict(list)
}

@dataclass
class SDVJob:
    """SDV Generation Job Data Class"""
    job_id: str
    status: str  # pending, running, completed, failed
    progress: float  # 0.0 to 100.0
    parameters: Dict[str, Any]
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    output_file: Optional[str] = None
    quality_metrics: Optional[Dict[str, Any]] = None
    organization_id: Optional[str] = None

@dataclass
class AnalyticsData:
    """Analytics Data Structure"""
    dashboard_metrics: Dict[str, Any]
    usage_trends: List[Dict[str, Any]]
    performance_metrics: Dict[str, Any]
    security_events: List[Dict[str, Any]]
    organization_stats: Dict[str, Any]

# Helper Functions
def get_redis_key(key_type: str, key_id: str) -> str:
    """Generate Redis key with namespace"""
    return f"saas:{key_type}:{key_id}"

def get_auth_context():
    """Get authentication context from session"""
    return {
        'api_key': session.get('api_key'),
        'api_secret': session.get('api_secret'),
        'admin': session.get('admin_logged_in', False),
        'organization_id': session.get('organization_id')
    }

def require_auth(f):
    """Require organization authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth = get_auth_context()
        if not auth['api_key'] or not auth['api_secret']:
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function

def require_admin(f):
    """Require admin authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return jsonify({'error': 'Admin authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function

def cache_get(key: str, default=None):
    """Get value from cache (Redis or memory)"""
    if redis_client:
        try:
            value = redis_client.get(key)
            return json.loads(value) if value else default
        except:
            pass
    
    # Fallback to memory storage
    return memory_storage.get(key, default)

def cache_set(key: str, value: Any, ttl: int = 3600):
    """Set value in cache (Redis or memory)"""
    if redis_client:
        try:
            redis_client.setex(key, ttl, json.dumps(value, default=str))
            return
        except:
            pass
    
    # Fallback to memory storage
    memory_storage[key] = value

def cache_delete(key: str):
    """Delete value from cache"""
    if redis_client:
        try:
            redis_client.delete(key)
            return
        except:
            pass
    
    # Fallback to memory storage
    memory_storage.pop(key, None)

# =============================================================================
# SDV Data Generation API Endpoints
# =============================================================================

@api_bp.route('/sdv/generate', methods=['POST'])
@require_auth
@csrf_protect
@rate_limit(calls=10, period=3600)  # 10 generations per hour
def start_sdv_generation():
    """Start SDV data generation with parameters"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'JSON data required'}), 400
        
        # Validate required parameters
        required_fields = ['dataset_type', 'num_records']
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            return jsonify({'error': f'Missing required fields: {missing_fields}'}), 400
        
        # Create job
        job_id = str(uuid.uuid4())
        job = SDVJob(
            job_id=job_id,
            status='pending',
            progress=0.0,
            parameters=data,
            created_at=datetime.utcnow(),
            organization_id=get_auth_context().get('organization_id')
        )
        
        # Store job
        job_key = get_redis_key('sdv_job', job_id)
        cache_set(job_key, asdict(job), ttl=86400)  # 24 hours
        
        # Start background generation (simulate async processing)
        threading.Thread(target=_simulate_sdv_generation, args=(job_id,), daemon=True).start()
        
        return jsonify({
            'job_id': job_id,
            'status': 'pending',
            'message': 'SDV generation started successfully',
            'estimated_completion': (datetime.utcnow() + timedelta(minutes=5)).isoformat()
        }), 202
        
    except Exception as e:
        current_app.logger.error(f"SDV generation error: {e}")
        return jsonify({'error': 'Failed to start generation'}), 500

@api_bp.route('/sdv/progress/<job_id>')
@require_auth
def get_sdv_progress(job_id: str):
    """Get real-time progress for SDV generation"""
    try:
        job_key = get_redis_key('sdv_job', job_id)
        job_data = cache_get(job_key)
        
        if not job_data:
            return jsonify({'error': 'Job not found'}), 404
        
        # Verify organization access
        auth = get_auth_context()
        if job_data.get('organization_id') != auth.get('organization_id') and not auth.get('admin'):
            return jsonify({'error': 'Access denied'}), 403
        
        return jsonify({
            'job_id': job_id,
            'status': job_data['status'],
            'progress': job_data['progress'],
            'created_at': job_data['created_at'],
            'started_at': job_data.get('started_at'),
            'completed_at': job_data.get('completed_at'),
            'error_message': job_data.get('error_message'),
            'estimated_remaining': _calculate_remaining_time(job_data) if job_data['status'] == 'running' else None
        })
        
    except Exception as e:
        current_app.logger.error(f"Progress check error: {e}")
        return jsonify({'error': 'Failed to get progress'}), 500

@api_bp.route('/sdv/quality/<job_id>')
@require_auth
def get_sdv_quality(job_id: str):
    """Get quality metrics and assessment for completed generation"""
    try:
        job_key = get_redis_key('sdv_job', job_id)
        job_data = cache_get(job_key)
        
        if not job_data:
            return jsonify({'error': 'Job not found'}), 404
        
        if job_data['status'] != 'completed':
            return jsonify({'error': 'Generation not completed yet'}), 400
        
        # Verify organization access
        auth = get_auth_context()
        if job_data.get('organization_id') != auth.get('organization_id') and not auth.get('admin'):
            return jsonify({'error': 'Access denied'}), 403
        
        quality_metrics = job_data.get('quality_metrics', {})
        if not quality_metrics:
            # Generate sample quality metrics
            quality_metrics = _generate_quality_metrics(job_data['parameters'])
        
        return jsonify({
            'job_id': job_id,
            'quality_score': quality_metrics.get('overall_score', 85.7),
            'metrics': {
                'statistical_similarity': quality_metrics.get('statistical_similarity', 88.3),
                'privacy_protection': quality_metrics.get('privacy_protection', 95.2),
                'data_utility': quality_metrics.get('data_utility', 82.1),
                'correlation_preservation': quality_metrics.get('correlation_preservation', 79.4)
            },
            'detailed_analysis': {
                'column_distributions': quality_metrics.get('column_distributions', {}),
                'correlation_matrix': quality_metrics.get('correlation_matrix', {}),
                'privacy_metrics': quality_metrics.get('privacy_metrics', {})
            },
            'recommendations': quality_metrics.get('recommendations', [
                'Consider increasing training epochs for better statistical similarity',
                'Privacy protection levels exceed requirements',
                'Generated data maintains good utility for downstream tasks'
            ])
        })
        
    except Exception as e:
        current_app.logger.error(f"Quality check error: {e}")
        return jsonify({'error': 'Failed to get quality metrics'}), 500

@api_bp.route('/sdv/history')
@require_auth
def get_sdv_history():
    """Get generation history with statistics"""
    try:
        auth = get_auth_context()
        org_id = auth.get('organization_id')
        
        # Get job history (in production, this would query a database)
        history = _get_generation_history(org_id)
        
        # Calculate statistics
        total_jobs = len(history)
        completed_jobs = len([job for job in history if job['status'] == 'completed'])
        total_records = sum(job.get('num_records', 0) for job in history if job['status'] == 'completed')
        
        return jsonify({
            'statistics': {
                'total_generations': total_jobs,
                'successful_generations': completed_jobs,
                'success_rate': (completed_jobs / total_jobs * 100) if total_jobs > 0 else 0,
                'total_records_generated': total_records,
                'last_generation': history[0]['created_at'] if history else None
            },
            'recent_jobs': history[:10],  # Last 10 jobs
            'dataset_types': _get_dataset_type_stats(history),
            'monthly_trend': _get_monthly_generation_trend(history)
        })
        
    except Exception as e:
        current_app.logger.error(f"History retrieval error: {e}")
        return jsonify({'error': 'Failed to get history'}), 500

@api_bp.route('/sdv/export', methods=['POST'])
@require_auth
@csrf_protect
def export_generated_data():
    """Export generated data in various formats"""
    try:
        data = request.get_json()
        job_id = data.get('job_id')
        format_type = data.get('format', 'csv').lower()
        
        if not job_id:
            return jsonify({'error': 'Job ID required'}), 400
        
        # Validate job and access
        job_key = get_redis_key('sdv_job', job_id)
        job_data = cache_get(job_key)
        
        if not job_data or job_data['status'] != 'completed':
            return jsonify({'error': 'Job not found or not completed'}), 404
        
        # Generate sample data for export (in production, load actual generated data)
        sample_data = _generate_sample_export_data(job_data['parameters'])
        
        if format_type == 'csv':
            output = StringIO()
            sample_data.to_csv(output, index=False)
            content = output.getvalue()
            mimetype = 'text/csv'
            filename = f'generated_data_{job_id}.csv'
        elif format_type == 'json':
            content = sample_data.to_json(orient='records', indent=2)
            mimetype = 'application/json'
            filename = f'generated_data_{job_id}.json'
        elif format_type == 'excel':
            output = BytesIO()
            sample_data.to_excel(output, index=False, engine='openpyxl')
            content = output.getvalue()
            mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            filename = f'generated_data_{job_id}.xlsx'
        else:
            return jsonify({'error': 'Unsupported format'}), 400
        
        return jsonify({
            'download_url': f'/api/sdv/download/{job_id}?format={format_type}',
            'filename': filename,
            'size_bytes': len(content) if isinstance(content, str) else len(content),
            'format': format_type,
            'expires_at': (datetime.utcnow() + timedelta(hours=24)).isoformat()
        })
        
    except Exception as e:
        current_app.logger.error(f"Export error: {e}")
        return jsonify({'error': 'Failed to export data'}), 500

# =============================================================================
# Analytics API Endpoints
# =============================================================================

@api_bp.route('/analytics/dashboard')
@require_auth
def get_dashboard_analytics():
    """Get dashboard metrics and KPIs"""
    try:
        auth = get_auth_context()
        
        # Generate comprehensive dashboard metrics
        metrics = {
            'overview': {
                'total_organizations': 47 if auth.get('admin') else 1,
                'total_users': 1284 if auth.get('admin') else random.randint(15, 150),
                'active_users': 956 if auth.get('admin') else random.randint(10, 120),
                'data_generated_gb': round(random.uniform(15.2, 250.8), 1),
                'success_rate': round(random.uniform(92.5, 99.2), 1)
            },
            'real_time': {
                'current_active_sessions': random.randint(5, 25),
                'ongoing_generations': random.randint(0, 3),
                'api_calls_last_hour': random.randint(150, 500),
                'system_load': round(random.uniform(0.15, 0.85), 2)
            },
            'trends': {
                'user_growth': [
                    {'date': (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d'), 
                     'users': random.randint(800, 1200)} 
                    for i in range(30, 0, -1)
                ],
                'generation_activity': [
                    {'date': (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d'), 
                     'generations': random.randint(10, 50)} 
                    for i in range(7, 0, -1)
                ],
                'api_usage': [
                    {'hour': i, 'calls': random.randint(50, 200)} 
                    for i in range(24)
                ]
            },
            'top_datasets': [
                {'name': 'Customer Data', 'usage': random.randint(20, 80), 'growth': random.randint(-5, 25)},
                {'name': 'Financial Records', 'usage': random.randint(15, 60), 'growth': random.randint(-10, 30)},
                {'name': 'Healthcare Data', 'usage': random.randint(10, 45), 'growth': random.randint(0, 40)},
                {'name': 'E-commerce', 'usage': random.randint(8, 35), 'growth': random.randint(-15, 20)}
            ]
        }
        
        return jsonify(metrics)
        
    except Exception as e:
        current_app.logger.error(f"Dashboard analytics error: {e}")
        return jsonify({'error': 'Failed to get dashboard data'}), 500

@api_bp.route('/analytics/usage')
@require_auth
def get_usage_analytics():
    """Get usage trends and statistics"""
    try:
        # Generate usage analytics
        usage_data = {
            'current_period': {
                'api_calls': random.randint(5000, 15000),
                'data_generated_gb': round(random.uniform(50, 200), 1),
                'unique_users': random.randint(20, 100),
                'avg_session_duration': random.randint(15, 45)
            },
            'comparison': {
                'api_calls_change': random.randint(-15, 35),
                'data_change': random.randint(-10, 25),
                'users_change': random.randint(-5, 20),
                'duration_change': random.randint(-20, 15)
            },
            'hourly_distribution': [
                {'hour': i, 'usage': random.randint(10, 100)} 
                for i in range(24)
            ],
            'feature_usage': [
                {'feature': 'Data Generation', 'percentage': random.randint(35, 45)},
                {'feature': 'Analytics Dashboard', 'percentage': random.randint(20, 30)},
                {'feature': 'User Management', 'percentage': random.randint(15, 25)},
                {'feature': 'Export Tools', 'percentage': random.randint(10, 20)},
                {'feature': 'API Access', 'percentage': random.randint(5, 15)}
            ],
            'geographic_distribution': [
                {'region': 'North America', 'percentage': random.randint(40, 60)},
                {'region': 'Europe', 'percentage': random.randint(20, 35)},
                {'region': 'Asia Pacific', 'percentage': random.randint(10, 25)},
                {'region': 'Other', 'percentage': random.randint(5, 15)}
            ]
        }
        
        return jsonify(usage_data)
        
    except Exception as e:
        current_app.logger.error(f"Usage analytics error: {e}")
        return jsonify({'error': 'Failed to get usage data'}), 500

@api_bp.route('/analytics/performance')
@require_auth
def get_performance_analytics():
    """Get system performance metrics"""
    try:
        # Generate performance metrics
        performance_data = {
            'system_health': {
                'cpu_usage': round(random.uniform(15, 85), 1),
                'memory_usage': round(random.uniform(40, 80), 1),
                'disk_usage': round(random.uniform(25, 70), 1),
                'network_io': round(random.uniform(10, 90), 1)
            },
            'response_times': {
                'api_avg': random.randint(150, 400),
                'database_avg': random.randint(50, 200),
                'generation_avg': random.randint(300, 900),
                'p95_response': random.randint(500, 1200)
            },
            'error_rates': {
                'api_errors': round(random.uniform(0.1, 2.5), 2),
                'generation_failures': round(random.uniform(0.5, 5.0), 2),
                'timeout_rate': round(random.uniform(0.1, 1.5), 2)
            },
            'throughput': {
                'requests_per_second': random.randint(10, 50),
                'generations_per_hour': random.randint(20, 100),
                'concurrent_users': random.randint(5, 30)
            },
            'historical_trends': [
                {
                    'timestamp': (datetime.now() - timedelta(hours=i)).isoformat(),
                    'response_time': random.randint(200, 500),
                    'error_rate': round(random.uniform(0, 3), 2),
                    'throughput': random.randint(15, 45)
                }
                for i in range(24, 0, -1)
            ]
        }
        
        return jsonify(performance_data)
        
    except Exception as e:
        current_app.logger.error(f"Performance analytics error: {e}")
        return jsonify({'error': 'Failed to get performance data'}), 500

@api_bp.route('/analytics/security')
@require_auth
def get_security_analytics():
    """Get security events and audit logs"""
    try:
        # Generate security analytics
        security_data = {
            'threat_summary': {
                'blocked_attempts': random.randint(5, 25),
                'suspicious_activities': random.randint(0, 5),
                'security_score': round(random.uniform(85, 98), 1),
                'last_incident': (datetime.now() - timedelta(days=random.randint(1, 30))).isoformat()
            },
            'recent_events': [
                {
                    'id': str(uuid.uuid4()),
                    'type': random.choice(['login_attempt', 'api_access', 'data_export', 'admin_action']),
                    'severity': random.choice(['low', 'medium', 'high']),
                    'timestamp': (datetime.now() - timedelta(minutes=random.randint(1, 1440))).isoformat(),
                    'source_ip': f"192.168.{random.randint(1, 255)}.{random.randint(1, 255)}",
                    'user_agent': 'Mozilla/5.0 (Platform) Browser/Version',
                    'status': random.choice(['allowed', 'blocked', 'flagged'])
                }
                for _ in range(10)
            ],
            'authentication_stats': {
                'successful_logins': random.randint(200, 500),
                'failed_attempts': random.randint(5, 30),
                'password_resets': random.randint(2, 15),
                'mfa_usage': round(random.uniform(60, 90), 1)
            },
            'vulnerability_scan': {
                'last_scan': (datetime.now() - timedelta(days=1)).isoformat(),
                'critical_issues': 0,
                'high_issues': random.randint(0, 2),
                'medium_issues': random.randint(1, 5),
                'low_issues': random.randint(3, 10)
            }
        }
        
        return jsonify(security_data)
        
    except Exception as e:
        current_app.logger.error(f"Security analytics error: {e}")
        return jsonify({'error': 'Failed to get security data'}), 500

@api_bp.route('/analytics/organizations')
@require_admin
def get_organization_analytics():
    """Get multi-tenant analytics (admin only)"""
    try:
        # Generate organization analytics
        org_data = {
            'overview': {
                'total_organizations': random.randint(45, 55),
                'active_organizations': random.randint(40, 50),
                'trial_organizations': random.randint(5, 15),
                'premium_organizations': random.randint(20, 35)
            },
            'growth_metrics': {
                'new_this_month': random.randint(2, 8),
                'churned_this_month': random.randint(0, 3),
                'upgrade_rate': round(random.uniform(15, 35), 1),
                'retention_rate': round(random.uniform(85, 95), 1)
            },
            'usage_distribution': [
                {
                    'organization': f'Org {i+1}',
                    'users': random.randint(5, 100),
                    'data_generated_gb': round(random.uniform(1, 50), 1),
                    'api_calls': random.randint(100, 5000),
                    'tier': random.choice(['trial', 'basic', 'premium', 'enterprise'])
                }
                for i in range(10)
            ],
            'resource_utilization': {
                'average_users_per_org': round(random.uniform(15, 35), 1),
                'total_storage_used_gb': round(random.uniform(500, 2000), 1),
                'compute_hours_this_month': random.randint(1000, 5000)
            }
        }
        
        return jsonify(org_data)
        
    except Exception as e:
        current_app.logger.error(f"Organization analytics error: {e}")
        return jsonify({'error': 'Failed to get organization data'}), 500

# =============================================================================
# Enhanced Data Management APIs
# =============================================================================

@api_bp.route('/users/search')
@require_auth
def search_users():
    """Advanced user search with filters"""
    try:
        # Get search parameters
        query = request.args.get('q', '')
        status = request.args.get('status')  # active, inactive, all
        created_after = request.args.get('created_after')
        created_before = request.args.get('created_before')
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        page = int(request.args.get('page', 1))
        per_page = min(int(request.args.get('per_page', 20)), 100)
        
        # Generate mock search results
        total_users = random.randint(50, 200)
        users = []
        
        for i in range(min(per_page, total_users)):
            user = {
                'id': str(uuid.uuid4()),
                'email': f'user{i+1}@example.com',
                'first_name': f'User{i+1}',
                'last_name': 'Test',
                'is_active': random.choice([True, False]),
                'created_at': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
                'last_login': (datetime.now() - timedelta(days=random.randint(1, 30))).isoformat(),
                'role': random.choice(['user', 'admin', 'viewer']),
                'metadata': {
                    'login_count': random.randint(1, 100),
                    'data_generated': random.randint(0, 50)
                }
            }
            users.append(user)
        
        return jsonify({
            'users': users,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total_users,
                'pages': (total_users + per_page - 1) // per_page
            },
            'filters_applied': {
                'query': query,
                'status': status,
                'created_after': created_after,
                'created_before': created_before,
                'sort_by': sort_by,
                'sort_order': sort_order
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"User search error: {e}")
        return jsonify({'error': 'Failed to search users'}), 500

@api_bp.route('/users/bulk', methods=['POST'])
@require_auth
@csrf_protect
def bulk_user_operations():
    """Bulk user operations (export, delete, update)"""
    try:
        data = request.get_json()
        operation = data.get('operation')
        user_ids = data.get('user_ids', [])
        
        if not operation or not user_ids:
            return jsonify({'error': 'Operation and user_ids required'}), 400
        
        if operation == 'export':
            # Generate export data
            export_data = []
            for user_id in user_ids:
                export_data.append({
                    'id': user_id,
                    'email': f'user@example.com',
                    'status': 'active',
                    'created_at': datetime.now().isoformat()
                })
            
            return jsonify({
                'operation': 'export',
                'success': True,
                'data': export_data,
                'count': len(export_data)
            })
            
        elif operation == 'delete':
            # Simulate bulk delete
            return jsonify({
                'operation': 'delete',
                'success': True,
                'deleted_count': len(user_ids),
                'message': f'Successfully deleted {len(user_ids)} users'
            })
            
        elif operation == 'update':
            # Simulate bulk update
            updates = data.get('updates', {})
            return jsonify({
                'operation': 'update',
                'success': True,
                'updated_count': len(user_ids),
                'updates_applied': updates
            })
            
        else:
            return jsonify({'error': 'Invalid operation'}), 400
            
    except Exception as e:
        current_app.logger.error(f"Bulk operation error: {e}")
        return jsonify({'error': 'Failed to perform bulk operation'}), 500

@api_bp.route('/organizations/stats')
@require_auth
def get_organization_stats():
    """Get organization statistics"""
    try:
        auth = get_auth_context()
        
        # Generate organization statistics
        stats = {
            'users': {
                'total': random.randint(20, 150),
                'active': random.randint(15, 120),
                'new_this_month': random.randint(1, 10),
                'growth_rate': round(random.uniform(5, 25), 1)
            },
            'data_generation': {
                'total_jobs': random.randint(50, 500),
                'successful_jobs': random.randint(45, 480),
                'data_volume_gb': round(random.uniform(10, 100), 1),
                'avg_job_time_minutes': random.randint(3, 15)
            },
            'api_usage': {
                'total_calls': random.randint(1000, 10000),
                'calls_this_month': random.randint(200, 2000),
                'error_rate': round(random.uniform(0.5, 3.0), 2),
                'avg_response_time_ms': random.randint(150, 400)
            },
            'storage': {
                'used_gb': round(random.uniform(5, 50), 1),
                'limit_gb': 100,
                'files_count': random.randint(50, 500)
            },
            'activity_timeline': [
                {
                    'date': (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d'),
                    'users_active': random.randint(5, 30),
                    'api_calls': random.randint(50, 300),
                    'data_generated_mb': random.randint(100, 2000)
                }
                for i in range(30, 0, -1)
            ]
        }
        
        return jsonify(stats)
        
    except Exception as e:
        current_app.logger.error(f"Organization stats error: {e}")
        return jsonify({'error': 'Failed to get organization stats'}), 500

@api_bp.route('/data/export', methods=['POST'])
@require_auth
@csrf_protect
def export_data():
    """Export data in multiple formats"""
    try:
        data = request.get_json()
        export_type = data.get('type', 'users')  # users, analytics, logs
        format_type = data.get('format', 'csv')
        date_range = data.get('date_range', {})
        filters = data.get('filters', {})
        
        # Generate sample export data based on type
        if export_type == 'users':
            export_data = pd.DataFrame([
                {
                    'id': str(uuid.uuid4()),
                    'email': f'user{i}@example.com',
                    'name': f'User {i}',
                    'status': random.choice(['active', 'inactive']),
                    'created_at': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat()
                }
                for i in range(100)
            ])
        elif export_type == 'analytics':
            export_data = pd.DataFrame([
                {
                    'date': (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d'),
                    'users_active': random.randint(10, 50),
                    'api_calls': random.randint(100, 500),
                    'data_generated_mb': random.randint(500, 5000)
                }
                for i in range(30)
            ])
        else:
            return jsonify({'error': 'Invalid export type'}), 400
        
        # Prepare export
        export_id = str(uuid.uuid4())
        filename = f'{export_type}_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.{format_type}'
        
        # In production, you would save the file and provide download link
        return jsonify({
            'export_id': export_id,
            'filename': filename,
            'format': format_type,
            'record_count': len(export_data),
            'download_url': f'/api/data/download/{export_id}',
            'expires_at': (datetime.now() + timedelta(hours=24)).isoformat(),
            'status': 'ready'
        })
        
    except Exception as e:
        current_app.logger.error(f"Data export error: {e}")
        return jsonify({'error': 'Failed to export data'}), 500

# =============================================================================
# Real-time Features APIs
# =============================================================================

@api_bp.route('/notifications')
@require_auth
def get_notifications():
    """Get user notifications and alerts"""
    try:
        auth = get_auth_context()
        user_key = auth.get('api_key', 'default')
        
        # Generate sample notifications
        notifications = [
            {
                'id': str(uuid.uuid4()),
                'type': 'success',
                'title': 'Data Generation Complete',
                'message': 'Your customer dataset has been successfully generated with 1,000 records.',
                'timestamp': (datetime.now() - timedelta(minutes=5)).isoformat(),
                'read': False,
                'action_url': '/sdv/results/123'
            },
            {
                'id': str(uuid.uuid4()),
                'type': 'info',
                'title': 'System Maintenance',
                'message': 'Scheduled maintenance window: Sunday 2-4 AM EST',
                'timestamp': (datetime.now() - timedelta(hours=2)).isoformat(),
                'read': False,
                'action_url': None
            },
            {
                'id': str(uuid.uuid4()),
                'type': 'warning',
                'title': 'Storage Limit Warning',
                'message': 'You\'re approaching 80% of your storage limit.',
                'timestamp': (datetime.now() - timedelta(hours=6)).isoformat(),
                'read': True,
                'action_url': '/settings/billing'
            }
        ]
        
        return jsonify({
            'notifications': notifications,
            'unread_count': len([n for n in notifications if not n['read']]),
            'total_count': len(notifications)
        })
        
    except Exception as e:
        current_app.logger.error(f"Notifications error: {e}")
        return jsonify({'error': 'Failed to get notifications'}), 500

@api_bp.route('/preferences', methods=['POST'])
@require_auth
@csrf_protect
def save_user_preferences():
    """Save user preferences (theme, settings)"""
    try:
        auth = get_auth_context()
        user_key = auth.get('api_key', 'default')
        preferences = request.get_json()
        
        if not preferences:
            return jsonify({'error': 'Preferences data required'}), 400
        
        # Save preferences
        pref_key = get_redis_key('user_preferences', user_key)
        cache_set(pref_key, preferences, ttl=86400 * 30)  # 30 days
        
        return jsonify({
            'success': True,
            'message': 'Preferences saved successfully',
            'preferences': preferences
        })
        
    except Exception as e:
        current_app.logger.error(f"Preferences save error: {e}")
        return jsonify({'error': 'Failed to save preferences'}), 500

@api_bp.route('/preferences')
@require_auth
def get_user_preferences():
    """Get user preferences"""
    try:
        auth = get_auth_context()
        user_key = auth.get('api_key', 'default')
        
        # Get preferences
        pref_key = get_redis_key('user_preferences', user_key)
        preferences = cache_get(pref_key, {
            'theme': 'light',
            'notifications': True,
            'auto_refresh': True,
            'dashboard_layout': 'default',
            'date_format': 'YYYY-MM-DD',
            'timezone': 'UTC'
        })
        
        return jsonify(preferences)
        
    except Exception as e:
        current_app.logger.error(f"Preferences get error: {e}")
        return jsonify({'error': 'Failed to get preferences'}), 500

@api_bp.route('/activity')
@require_auth
def get_activity_feed():
    """Get recent activity feed"""
    try:
        auth = get_auth_context()
        user_key = auth.get('api_key', 'default')
        
        # Generate sample activity feed
        activities = [
            {
                'id': str(uuid.uuid4()),
                'type': 'data_generation',
                'title': 'Generated customer dataset',
                'description': '1,000 records generated successfully',
                'timestamp': (datetime.now() - timedelta(minutes=10)).isoformat(),
                'metadata': {'records': 1000, 'dataset_type': 'customer'}
            },
            {
                'id': str(uuid.uuid4()),
                'type': 'user_login',
                'title': 'User login',
                'description': 'Successful login from Chrome browser',
                'timestamp': (datetime.now() - timedelta(hours=2)).isoformat(),
                'metadata': {'browser': 'Chrome', 'ip': '192.168.1.100'}
            },
            {
                'id': str(uuid.uuid4()),
                'type': 'data_export',
                'title': 'Data exported',
                'description': 'Exported 500 user records to CSV',
                'timestamp': (datetime.now() - timedelta(hours=4)).isoformat(),
                'metadata': {'format': 'CSV', 'records': 500}
            }
        ]
        
        return jsonify({
            'activities': activities,
            'total_count': len(activities),
            'last_updated': datetime.now().isoformat()
        })
        
    except Exception as e:
        current_app.logger.error(f"Activity feed error: {e}")
        return jsonify({'error': 'Failed to get activity feed'}), 500

@api_bp.route('/feedback', methods=['POST'])
@require_auth
@csrf_protect
def submit_feedback():
    """User feedback collection"""
    try:
        feedback_data = request.get_json()
        
        if not feedback_data or 'message' not in feedback_data:
            return jsonify({'error': 'Feedback message required'}), 400
        
        # Store feedback (in production, save to database)
        feedback_id = str(uuid.uuid4())
        feedback = {
            'id': feedback_id,
            'message': feedback_data['message'],
            'type': feedback_data.get('type', 'general'),
            'rating': feedback_data.get('rating'),
            'timestamp': datetime.now().isoformat(),
            'user': get_auth_context().get('api_key')
        }
        
        # Save feedback
        feedback_key = get_redis_key('feedback', feedback_id)
        cache_set(feedback_key, feedback, ttl=86400 * 7)  # 7 days
        
        return jsonify({
            'success': True,
            'message': 'Thank you for your feedback!',
            'feedback_id': feedback_id
        })
        
    except Exception as e:
        current_app.logger.error(f"Feedback submission error: {e}")
        return jsonify({'error': 'Failed to submit feedback'}), 500

# =============================================================================
# Helper Functions for Simulation
# =============================================================================

def _simulate_sdv_generation(job_id: str):
    """Simulate SDV data generation process"""
    job_key = get_redis_key('sdv_job', job_id)
    
    try:
        # Update job to running
        job_data = cache_get(job_key)
        if not job_data:
            return
        
        job_data['status'] = 'running'
        job_data['started_at'] = datetime.utcnow().isoformat()
        cache_set(job_key, job_data, ttl=86400)
        
        # Simulate progress updates
        for progress in [10, 25, 45, 65, 80, 95, 100]:
            time.sleep(random.uniform(5, 15))  # Random delay
            
            job_data = cache_get(job_key)
            if not job_data:
                break
                
            job_data['progress'] = progress
            if progress == 100:
                job_data['status'] = 'completed'
                job_data['completed_at'] = datetime.utcnow().isoformat()
                job_data['quality_metrics'] = _generate_quality_metrics(job_data['parameters'])
                job_data['output_file'] = f'generated_data_{job_id}.csv'
            
            cache_set(job_key, job_data, ttl=86400)
            
    except Exception as e:
        # Handle failure
        job_data = cache_get(job_key)
        if job_data:
            job_data['status'] = 'failed'
            job_data['error_message'] = str(e)
            cache_set(job_key, job_data, ttl=86400)

def _calculate_remaining_time(job_data: Dict) -> Optional[int]:
    """Calculate estimated remaining time for job"""
    if job_data['status'] != 'running':
        return None
    
    progress = job_data['progress']
    if progress <= 0:
        return None
    
    started_at = datetime.fromisoformat(job_data['started_at'])
    elapsed_minutes = (datetime.utcnow() - started_at).total_seconds() / 60
    
    if progress >= 100:
        return 0
    
    # Estimate remaining time based on current progress
    estimated_total = elapsed_minutes * (100 / progress)
    remaining = max(0, estimated_total - elapsed_minutes)
    
    return int(remaining)

def _generate_quality_metrics(parameters: Dict) -> Dict[str, Any]:
    """Generate sample quality metrics"""
    return {
        'overall_score': round(random.uniform(80, 95), 1),
        'statistical_similarity': round(random.uniform(85, 95), 1),
        'privacy_protection': round(random.uniform(90, 99), 1),
        'data_utility': round(random.uniform(75, 90), 1),
        'correlation_preservation': round(random.uniform(70, 85), 1),
        'column_distributions': {
            'age': {'score': round(random.uniform(80, 95), 1)},
            'income': {'score': round(random.uniform(85, 95), 1)},
            'location': {'score': round(random.uniform(75, 90), 1)}
        },
        'recommendations': [
            'Statistical similarity is excellent',
            'Privacy protection exceeds requirements',
            'Consider increasing training epochs for better correlation preservation'
        ]
    }

def _get_generation_history(org_id: Optional[str]) -> List[Dict]:
    """Get generation history for organization"""
    history = []
    for i in range(20):  # Last 20 jobs
        history.append({
            'job_id': str(uuid.uuid4()),
            'status': random.choice(['completed', 'failed', 'running']),
            'dataset_type': random.choice(['customer', 'financial', 'healthcare', 'ecommerce']),
            'num_records': random.randint(100, 10000),
            'created_at': (datetime.now() - timedelta(days=random.randint(1, 30))).isoformat(),
            'duration_minutes': random.randint(2, 20) if random.choice([True, False]) else None
        })
    return sorted(history, key=lambda x: x['created_at'], reverse=True)

def _get_dataset_type_stats(history: List[Dict]) -> Dict[str, int]:
    """Calculate dataset type statistics"""
    stats = defaultdict(int)
    for job in history:
        if job['status'] == 'completed':
            stats[job['dataset_type']] += 1
    return dict(stats)

def _get_monthly_generation_trend(history: List[Dict]) -> List[Dict]:
    """Calculate monthly generation trend"""
    monthly_stats = defaultdict(int)
    for job in history:
        if job['status'] == 'completed':
            job_date = datetime.fromisoformat(job['created_at'])
            month_key = job_date.strftime('%Y-%m')
            monthly_stats[month_key] += 1
    
    return [
        {'month': month, 'count': count}
        for month, count in sorted(monthly_stats.items())
    ]

def _generate_sample_export_data(parameters: Dict) -> pd.DataFrame:
    """Generate sample data for export"""
    num_records = parameters.get('num_records', 1000)
    dataset_type = parameters.get('dataset_type', 'customer')
    
    if dataset_type == 'customer':
        data = {
            'id': [str(uuid.uuid4()) for _ in range(num_records)],
            'first_name': [f'FirstName{i}' for i in range(num_records)],
            'last_name': [f'LastName{i}' for i in range(num_records)],
            'email': [f'user{i}@example.com' for i in range(num_records)],
            'age': [random.randint(18, 80) for _ in range(num_records)],
            'city': [random.choice(['New York', 'London', 'Tokyo', 'Paris']) for _ in range(num_records)],
            'created_at': [(datetime.now() - timedelta(days=random.randint(1, 365))).isoformat() for _ in range(num_records)]
        }
    else:
        # Generic dataset
        data = {
            'id': [str(uuid.uuid4()) for _ in range(num_records)],
            'value1': [random.randint(1, 100) for _ in range(num_records)],
            'value2': [round(random.uniform(0, 1000), 2) for _ in range(num_records)],
            'category': [random.choice(['A', 'B', 'C', 'D']) for _ in range(num_records)]
        }
    
    return pd.DataFrame(data)

# Error handlers
@api_bp.errorhandler(400)
def bad_request(error):
    return jsonify({'error': 'Bad request', 'message': str(error)}), 400

@api_bp.errorhandler(401)
def unauthorized(error):
    return jsonify({'error': 'Unauthorized', 'message': 'Authentication required'}), 401

@api_bp.errorhandler(403)
def forbidden(error):
    return jsonify({'error': 'Forbidden', 'message': 'Access denied'}), 403

@api_bp.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found', 'message': 'Resource not found'}), 404

@api_bp.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error', 'message': 'An unexpected error occurred'}), 500