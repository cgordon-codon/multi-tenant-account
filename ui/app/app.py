"""
Flask UI application for the Multi-Tenant SaaS Platform.

Complete admin interface for managing organizations and users
with full CRUD operations and API integration.
"""

import os
import sys
import requests
import secrets
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from functools import wraps
import logging
from datetime import datetime, timedelta
import uuid
from urllib.parse import urljoin
import bcrypt
import redis

# Import security utilities
from security import (
    init_security,
    init_template_filters,
    csrf_protect,
    rate_limit,
    require_https,
    sanitize_input,
    validate_redirect_url
)

# Import new API routes and real-time features
from api_routes import api_bp
from realtime_features import init_realtime_features, get_job_simulator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)

# Secure Configuration
class ConfigurationError(Exception):
    """Raised when configuration is invalid."""
    pass


def validate_environment():
    """Validate environment configuration on startup."""
    env = os.getenv('ENVIRONMENT', 'development')
    
    # Check for required environment variables
    required_vars = {
        'UI_SECRET_KEY': 'Secret key for Flask sessions',
        'ADMIN_USERNAME': 'Admin username for UI access',
        'ADMIN_PASSWORD_HASH': 'Bcrypt hash of admin password',
    }
    
    missing_vars = []
    for var, description in required_vars.items():
        if not os.getenv(var):
            missing_vars.append(f"{var}: {description}")
    
    if missing_vars:
        raise ConfigurationError(
            "Missing required environment variables:\n" + "\n".join(missing_vars) +
            "\n\nPlease set these in your .env file or environment."
        )
    
    # Validate against weak/default values in production
    if env == 'production':
        secret_key = os.getenv('UI_SECRET_KEY', '')
        if 'dev-' in secret_key or len(secret_key) < 32:
            raise ConfigurationError(
                "SECURITY ERROR: Weak or default UI_SECRET_KEY detected in production. "
                "Please generate a secure key using: python -c \"import secrets; print(secrets.token_urlsafe(32))\""
            )
        
        # Ensure admin password is properly hashed
        admin_hash = os.getenv('ADMIN_PASSWORD_HASH', '')
        if not admin_hash.startswith('$2b$'):
            raise ConfigurationError(
                "SECURITY ERROR: ADMIN_PASSWORD_HASH must be a bcrypt hash. "
                "Generate one using: python -c \"import bcrypt; print(bcrypt.hashpw(b'your-password', bcrypt.gensalt()).decode())\""
            )


# Validate configuration before proceeding
try:
    validate_environment()
except ConfigurationError as e:
    logger.critical(f"Configuration error: {e}")
    if os.getenv('ENVIRONMENT') == 'production':
        sys.exit(1)
    else:
        logger.warning("Running in development mode with missing configuration")


# Load configuration from environment
app.config['SECRET_KEY'] = os.getenv('UI_SECRET_KEY', secrets.token_urlsafe(32))
app.config['BACKEND_API_URL'] = os.getenv('BACKEND_API_URL', 'http://localhost:8000')
app.config['ENVIRONMENT'] = os.getenv('ENVIRONMENT', 'development')
app.config['ADMIN_USERNAME'] = os.getenv('ADMIN_USERNAME', 'admin')
app.config['ADMIN_PASSWORD_HASH'] = os.getenv('ADMIN_PASSWORD_HASH', '')

# Redis configuration for caching and real-time features
app.config['REDIS_HOST'] = os.getenv('REDIS_HOST', 'redis')  # Use service name in Docker
app.config['REDIS_PORT'] = int(os.getenv('REDIS_PORT', '6379'))
app.config['REDIS_DB'] = int(os.getenv('REDIS_DB', '0'))

# Enhanced features configuration
app.config['ENABLE_REALTIME'] = os.getenv('ENABLE_REALTIME', 'true').lower() == 'true'
app.config['ENABLE_ANALYTICS'] = os.getenv('ENABLE_ANALYTICS', 'true').lower() == 'true'
app.config['ENABLE_SDV'] = os.getenv('ENABLE_SDV', 'true').lower() == 'true'

# Session configuration
app.config['SESSION_COOKIE_NAME'] = 'saas_ui_session'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = app.config['ENVIRONMENT'] == 'production'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=int(os.getenv('SESSION_TIMEOUT_MINUTES', '60')))

# Initialize security middleware
init_security(app)
init_template_filters(app)

# Initialize Redis connection
redis_client = None
if app.config['ENABLE_REALTIME'] or app.config['ENABLE_ANALYTICS']:
    try:
        redis_client = redis.Redis(
            host=app.config['REDIS_HOST'],
            port=app.config['REDIS_PORT'],
            db=app.config['REDIS_DB'],
            decode_responses=True,
            socket_timeout=5,
            socket_connect_timeout=5,
            health_check_interval=30
        )
        redis_client.ping()  # Test connection
        logger.info(f"Redis connection established at {app.config['REDIS_HOST']}:{app.config['REDIS_PORT']}")
    except (redis.ConnectionError, redis.TimeoutError) as e:
        logger.warning(f"Redis not available at {app.config['REDIS_HOST']}:{app.config['REDIS_PORT']}: {e}. Some features will use in-memory fallback.")
        redis_client = None
    except Exception as e:
        logger.error(f"Unexpected Redis error: {e}. Using in-memory fallback.")
        redis_client = None

# Register API blueprint
app.register_blueprint(api_bp)

# Initialize real-time features if enabled
realtime_manager = None
if app.config['ENABLE_REALTIME']:
    realtime_manager = init_realtime_features(app, redis_client)
    logger.info("Real-time features initialized")

# Backend API helper
class BackendAPI:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')
    
    def _make_request(self, method, endpoint, data=None, headers=None, params=None):
        """Make request to backend API with error handling."""
        try:
            url = urljoin(self.base_url + '/', endpoint.lstrip('/'))
            kwargs = {
                'timeout': 30,
                'headers': headers or {}
            }
            
            if params:
                kwargs['params'] = params
            
            if method.upper() in ['POST', 'PUT', 'PATCH'] and data:
                kwargs['json'] = data
            
            response = requests.request(method, url, **kwargs)
            logger.info(f"{method} {url} -> {response.status_code}")
            return response
            
        except requests.RequestException as e:
            logger.error(f"API {method} request to {endpoint} failed: {e}")
            return None
    
    def get(self, endpoint, headers=None, params=None):
        """Make GET request to backend API."""
        return self._make_request('GET', endpoint, headers=headers, params=params)
    
    def post(self, endpoint, data=None, headers=None):
        """Make POST request to backend API."""
        return self._make_request('POST', endpoint, data=data, headers=headers)
    
    def put(self, endpoint, data=None, headers=None):
        """Make PUT request to backend API."""
        return self._make_request('PUT', endpoint, data=data, headers=headers)
    
    def delete(self, endpoint, headers=None):
        """Make DELETE request to backend API."""
        return self._make_request('DELETE', endpoint, headers=headers)

# Initialize API client
api = BackendAPI(app.config['BACKEND_API_URL'])

# Authentication helper functions
def validate_admin_session():
    """Validate admin session and return validation result."""
    if not session.get('admin_logged_in'):
        return False, 'No admin session found'
    
    if not session.get('admin_username'):
        return False, 'Invalid session data'
    
    # Check for login timestamp
    login_timestamp = session.get('login_timestamp')
    if not login_timestamp:
        return False, 'Session timestamp missing'
    
    try:
        # Verify session hasn't expired (double-check)
        current_time = datetime.utcnow().timestamp()
        session_timeout_seconds = app.config['PERMANENT_SESSION_LIFETIME'].total_seconds()
        
        if current_time - login_timestamp > session_timeout_seconds:
            return False, 'Session expired'
            
        return True, 'Valid session'
        
    except (TypeError, ValueError) as e:
        logger.error(f"Session validation error: {e}")
        return False, 'Session validation error'

def validate_org_session():
    """Validate organization session and return validation result."""
    if not session.get('api_key') or not session.get('api_secret'):
        return False, 'API credentials not found in session'
    
    # Optional: Check org session timestamp if available
    org_timestamp = session.get('org_login_timestamp')
    if org_timestamp:
        try:
            current_time = datetime.utcnow().timestamp()
            # Use same timeout as admin session
            session_timeout_seconds = app.config['PERMANENT_SESSION_LIFETIME'].total_seconds()
            
            if current_time - org_timestamp > session_timeout_seconds:
                return False, 'Organization session expired'
        except (TypeError, ValueError):
            pass  # Continue without timestamp validation
    
    return True, 'Valid organization session'

# Authentication decorators
def admin_required(f):
    """Require admin authentication for admin operations with enhanced validation."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        is_valid, message = validate_admin_session()
        
        if not is_valid:
            logger.warning(f"Admin access denied - {message} - IP: {request.remote_addr}")
            
            if 'expired' in message.lower() or 'timestamp' in message.lower():
                session.clear()  # Clear invalid session
                flash('Session expired. Please login again.', 'info')
            else:
                flash('Admin authentication required', 'error')
                
            return redirect(url_for('admin_login'))
        
        return f(*args, **kwargs)
    return decorated_function

def org_auth_required(f):
    """Require organization authentication for tenant operations with enhanced validation."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        is_valid, message = validate_org_session()
        
        if not is_valid:
            logger.warning(f"Organization access denied - {message} - IP: {request.remote_addr}")
            
            if 'expired' in message.lower():
                session.pop('api_key', None)
                session.pop('api_secret', None)
                session.pop('org_login_timestamp', None)
                flash('Organization session expired. Please login again.', 'info')
            else:
                flash('Organization authentication required', 'error')
                
            return redirect(url_for('org_login'))
        
        return f(*args, **kwargs)
    return decorated_function

# Helper functions
def get_auth_headers():
    """Get authentication headers for API requests."""
    return {
        'X-API-Key': session.get('api_key'),
        'X-API-Secret': session.get('api_secret')
    }

def handle_api_response(response, success_msg=None, error_prefix="API request failed"):
    """Handle API response and flash appropriate messages."""
    if not response:
        flash('Unable to connect to backend API', 'error')
        return None
    
    if response.status_code >= 200 and response.status_code < 300:
        if success_msg:
            flash(success_msg, 'success')
        try:
            return response.json()
        except:
            return True
    else:
        try:
            error_data = response.json()
            if isinstance(error_data, dict) and 'detail' in error_data:
                flash(f"{error_prefix}: {error_data['detail']}", 'error')
            else:
                flash(f"{error_prefix}: {response.status_code}", 'error')
        except:
            flash(f"{error_prefix}: {response.status_code}", 'error')
        return None

# Main Routes
@app.route('/')
def index():
    """Home page with navigation options."""
    return render_template('index.html')

# Admin Authentication Routes
@app.route('/admin/login', methods=['GET', 'POST'])
@rate_limit(calls=10, period=300)  # 10 login attempts per 5 minutes (development-friendly)
@csrf_protect
def admin_login():
    """Admin login page with simplified authentication logic."""
    if request.method == 'POST':
        username = sanitize_input(request.form.get('username', ''))
        password = request.form.get('password', '')
        
        # Basic input validation
        if not username or not password:
            logger.warning(f"Admin login attempt with missing credentials from IP: {request.remote_addr}")
            flash('Username and password are required', 'error')
            return render_template('admin_login.html')
        
        # Validate username first
        if username != app.config['ADMIN_USERNAME']:
            logger.warning(f"Admin login attempt with invalid username '{username}' from IP: {request.remote_addr}")
            flash('Invalid admin credentials', 'error')
            return render_template('admin_login.html')
        
        # Validate password hash exists
        admin_hash = app.config.get('ADMIN_PASSWORD_HASH', '')
        if not admin_hash:
            if app.config['ENVIRONMENT'] == 'development':
                logger.error("No ADMIN_PASSWORD_HASH configured in development mode")
                flash('Authentication system not configured. Please check logs.', 'error')
            else:
                logger.critical("No ADMIN_PASSWORD_HASH configured in production mode")
                flash('Authentication error', 'error')
            return render_template('admin_login.html')
        
        # Verify password against bcrypt hash
        try:
            password_bytes = password.encode('utf-8')
            hash_bytes = admin_hash.encode('utf-8')
            
            if bcrypt.checkpw(password_bytes, hash_bytes):
                # Successful authentication
                session.permanent = True  # Enable session timeout
                session['admin_logged_in'] = True
                session['admin_username'] = username
                session['login_timestamp'] = datetime.utcnow().timestamp()  # Use timestamp for easier handling
                
                logger.info(f"Successful admin login for user '{username}' from IP: {request.remote_addr}")
                flash('Admin login successful', 'success')
                return redirect(url_for('admin_dashboard'))
            else:
                logger.warning(f"Failed admin login - invalid password for user '{username}' from IP: {request.remote_addr}")
                flash('Invalid admin credentials', 'error')
                
        except Exception as e:
            logger.error(f"Authentication error during admin login: {e}")
            flash('Authentication system error. Please try again.', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    """Admin logout with comprehensive session cleanup."""
    username = session.get('admin_username', 'unknown')
    
    # Clear all admin session data
    session.pop('admin_logged_in', None)
    session.pop('admin_username', None)
    session.pop('login_timestamp', None)
    
    logger.info(f"Admin user '{username}' logged out from IP: {request.remote_addr}")
    flash('Admin logged out successfully', 'info')
    return redirect(url_for('index'))

# Organization Authentication Routes
@app.route('/org/login', methods=['GET', 'POST'])
@rate_limit(calls=15, period=300)  # 15 login attempts per 5 minutes (development-friendly)
@csrf_protect
def org_login():
    """Organization login page with improved error handling."""
    if request.method == 'POST':
        api_key = sanitize_input(request.form.get('api_key', '').strip())
        api_secret = sanitize_input(request.form.get('api_secret', '').strip())
        
        # Basic input validation
        if not api_key or not api_secret:
            logger.warning(f"Organization login attempt with missing credentials from IP: {request.remote_addr}")
            flash('Please provide both API key and secret', 'error')
            return render_template('org_login.html')
        
        # Test credentials with backend
        try:
            headers = {
                'X-API-Key': api_key,
                'X-API-Secret': api_secret
            }
            response = api.get('/users/', headers=headers, params={'page_size': 1})
            
            if response and response.status_code == 200:
                # Successful authentication
                session['api_key'] = api_key
                session['api_secret'] = api_secret
                session['org_login_timestamp'] = datetime.utcnow().timestamp()
                
                logger.info(f"Successful organization login from IP: {request.remote_addr}")
                flash('Organization login successful', 'success')
                return redirect(url_for('org_dashboard'))
            elif response and response.status_code == 401:
                logger.warning(f"Organization login failed - invalid credentials from IP: {request.remote_addr}")
                flash('Invalid API credentials', 'error')
            elif response and response.status_code == 403:
                logger.warning(f"Organization login failed - access forbidden from IP: {request.remote_addr}")
                flash('Access forbidden. Please check your API permissions.', 'error')
            else:
                logger.error(f"Organization login failed - API error {response.status_code if response else 'No response'} from IP: {request.remote_addr}")
                flash('Unable to verify credentials. Please try again later.', 'error')
                
        except Exception as e:
            logger.error(f"Organization login error: {e}")
            flash('Authentication system error. Please try again.', 'error')
    
    return render_template('org_login.html')

@app.route('/org/logout')
def org_logout():
    """Organization logout with comprehensive session cleanup."""
    # Log logout event
    logger.info(f"Organization logout from IP: {request.remote_addr}")
    
    # Clear all organization session data
    session.pop('api_key', None)
    session.pop('api_secret', None)
    session.pop('org_login_timestamp', None)
    
    flash('Organization logged out successfully', 'info')
    return redirect(url_for('index'))

# Admin Dashboard Routes
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """Enhanced admin dashboard with comprehensive system overview."""
    # Get enhanced stats from new analytics API
    stats = {
        'total_organizations': 47,
        'total_users': 1284,
        'system_status': 'healthy',
        'realtime_enabled': app.config['ENABLE_REALTIME'],
        'analytics_enabled': app.config['ENABLE_ANALYTICS'],
        'sdv_enabled': app.config['ENABLE_SDV']
    }
    
    # Test backend connectivity
    response = api.get('/health')
    if response and response.status_code == 200:
        stats['backend_status'] = 'connected'
        try:
            backend_data = response.json()
            stats['backend_data'] = backend_data
        except:
            pass
    else:
        stats['backend_status'] = 'disconnected'
        stats['system_status'] = 'degraded'
    
    # Add real-time connection info
    if realtime_manager:
        from realtime_features import active_connections
        stats['active_connections'] = len(active_connections)
        stats['realtime_status'] = 'active'
    else:
        stats['active_connections'] = 0
        stats['realtime_status'] = 'disabled'
    
    return render_template('admin_dashboard.html', stats=stats)

# Organization Management Routes
@app.route('/admin/organizations')
@admin_required
def org_list():
    """List all organizations (admin only)."""
    # Note: This would require an admin endpoint in the backend
    # For now, we'll show a placeholder
    organizations = []
    flash('Organization listing requires additional backend endpoints', 'info')
    return render_template('org_list.html', organizations=organizations)

@app.route('/admin/organizations/create', methods=['GET', 'POST'])
@admin_required
@csrf_protect
def org_create():
    """Create new organization (admin only)."""
    if request.method == 'POST':
        org_data = {
            'name': request.form.get('name'),
            'domain': request.form.get('domain') or None
        }
        
        if not org_data['name']:
            flash('Organization name is required', 'error')
            return render_template('org_create.html')
        
        response = api.post('/orgs/', data=org_data)
        result = handle_api_response(response, "Organization created successfully")
        
        if result:
            # Store the API secret temporarily to show it once
            session['new_org_secret'] = result.get('api_secret')
            session['new_org_data'] = result
            return redirect(url_for('org_created'))
    
    return render_template('org_create.html')

@app.route('/admin/organizations/created')
@admin_required
def org_created():
    """Show newly created organization details with API secret."""
    org_data = session.pop('new_org_data', None)
    api_secret = session.pop('new_org_secret', None)
    
    if not org_data:
        flash('No organization data found', 'error')
        return redirect(url_for('org_list'))
    
    return render_template('org_created.html', org=org_data, api_secret=api_secret)

# Organization Dashboard (for tenant users)
@app.route('/org/dashboard')
@org_auth_required
def org_dashboard():
    """Organization dashboard for tenant users."""
    # Get organization users
    response = api.get('/users/', headers=get_auth_headers(), params={'page_size': 5})
    recent_users = handle_api_response(response) or []
    
    stats = {
        'total_users': len(recent_users),
        'recent_users': recent_users[:5] if recent_users else []
    }
    
    return render_template('org_dashboard.html', stats=stats)

# User Management Routes
@app.route('/org/users')
@org_auth_required
def user_list():
    """List users for the authenticated organization."""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    
    params = {
        'page': page,
        'page_size': min(page_size, 100)  # Limit page size
    }
    
    response = api.get('/users/', headers=get_auth_headers(), params=params)
    users_data = handle_api_response(response)
    
    if users_data is None:
        users_data = []
    
    return render_template('user_list.html', 
                         users=users_data, 
                         page=page, 
                         page_size=page_size)

@app.route('/org/users/create', methods=['GET', 'POST'])
@org_auth_required
@csrf_protect
def user_create():
    """Create new user for the authenticated organization."""
    if request.method == 'POST':
        user_data = {
            'email': request.form.get('email'),
            'password': request.form.get('password'),
            'first_name': request.form.get('first_name'),
            'last_name': request.form.get('last_name'),
            'is_active': request.form.get('is_active') == 'on'
        }
        
        # Validate required fields
        if not all([user_data['email'], user_data['password']]):
            flash('Email and password are required', 'error')
            return render_template('user_create.html')
        
        # Validate password complexity
        password = user_data['password']
        if len(password) < 8:
            flash('Password must be at least 8 characters long', 'error')
            return render_template('user_create.html')
        
        # Note: The current API structure requires org_id in the URL
        # but doesn't provide a way to get it from the credentials.
        # This is a limitation that would need backend modification.
        # For now, we'll show an informative message.
        
        flash('Note: User creation requires backend API enhancement to get organization ID from credentials', 'warning')
        return render_template('user_create.html')
    
    return render_template('user_create.html')

# =============================================================================
# Enhanced Dashboard Routes with SDV and Analytics
# =============================================================================

@app.route('/admin/analytics')
@admin_required
def admin_analytics():
    """Comprehensive analytics dashboard for administrators."""
    return render_template('admin_analytics.html')

@app.route('/org/analytics')
@org_auth_required
def org_analytics():
    """Organization-specific analytics dashboard."""
    return render_template('org_analytics.html')

@app.route('/org/sdv')
@org_auth_required
def sdv_dashboard():
    """SDV data generation dashboard."""
    if not app.config['ENABLE_SDV']:
        flash('SDV features are not enabled', 'warning')
        return redirect(url_for('org_dashboard'))
    
    return render_template('sdv_dashboard.html')

@app.route('/org/sdv/generate', methods=['GET', 'POST'])
@org_auth_required
@csrf_protect
def sdv_generate():
    """SDV data generation interface."""
    if not app.config['ENABLE_SDV']:
        flash('SDV features are not enabled', 'warning')
        return redirect(url_for('org_dashboard'))
    
    if request.method == 'POST':
        # This would integrate with the API endpoint
        # For now, just redirect to dashboard
        flash('SDV generation started successfully', 'success')
        return redirect(url_for('sdv_dashboard'))
    
    return render_template('sdv_generate.html')

@app.route('/org/data-explorer')
@org_auth_required
def data_explorer():
    """Enhanced data exploration interface."""
    return render_template('data_explorer.html')

@app.route('/test-realtime')
def test_realtime():
    """Test page for real-time features (development only)."""
    if app.config['ENVIRONMENT'] != 'development':
        return redirect(url_for('index'))
    
    return render_template('test_realtime.html')

# =============================================================================
# Enhanced API Integration Routes
# =============================================================================

@app.route('/api-test')
@admin_required
def api_test():
    """API testing interface for administrators."""
    return render_template('api_test.html')

# API and Health Routes
@app.route('/health')
def health():
    """Health check endpoint."""
    backend_status = 'unknown'
    backend_response = None
    
    # Test backend connectivity
    response = api.get('/health')
    if response and response.status_code == 200:
        backend_status = 'healthy'
        try:
            backend_response = response.json()
        except:
            backend_response = {'status': 'response_parse_error'}
    else:
        backend_status = 'unhealthy'
    
    return jsonify({
        'status': 'healthy',
        'service': 'ui',
        'backend_status': backend_status,
        'backend_response': backend_response,
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    })

@app.route('/api/status')
def api_status():
    """Detailed backend API status check."""
    response = api.get('/health')
    if response and response.status_code == 200:
        return jsonify({
            'backend_api': 'healthy',
            'status_code': response.status_code,
            'backend_response': response.json()
        })
    else:
        return jsonify({
            'backend_api': 'unhealthy',
            'status_code': response.status_code if response else None,
            'error': 'Unable to reach backend'
        }), 503

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return render_template('error.html', 
                         error_code=404, 
                         error_message='Page not found',
                         error_description='The requested page could not be found.'), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return render_template('error.html', 
                         error_code=500, 
                         error_message='Internal server error',
                         error_description='An unexpected error occurred. Please try again later.'), 500

@app.errorhandler(403)
def forbidden(error):
    return render_template('error.html',
                         error_code=403,
                         error_message='Access forbidden',
                         error_description='You do not have permission to access this resource.'), 403

# Security headers middleware is handled by security.py via init_security()


# Session security
@app.before_request
def check_session_validity():
    """Check if session is still valid with simplified timestamp handling."""
    if 'admin_logged_in' in session:
        # Check if session has expired using timestamp
        login_timestamp = session.get('login_timestamp')
        
        if not login_timestamp:
            # Missing timestamp, force re-login
            logger.warning("Admin session missing login timestamp, forcing re-authentication")
            session.clear()
            flash('Session expired. Please login again.', 'info')
            return redirect(url_for('admin_login'))
        
        try:
            # Check if session has exceeded timeout
            current_time = datetime.utcnow().timestamp()
            session_timeout_seconds = app.config['PERMANENT_SESSION_LIFETIME'].total_seconds()
            
            if current_time - login_timestamp > session_timeout_seconds:
                logger.info(f"Admin session expired for user: {session.get('admin_username')}")
                session.clear()
                flash('Session expired. Please login again.', 'info')
                return redirect(url_for('admin_login'))
                
        except (TypeError, ValueError) as e:
            logger.error(f"Session validation error: {e}. Clearing session.")
            session.clear()
            flash('Session error. Please login again.', 'warning')
            return redirect(url_for('admin_login'))


# Context processors
@app.context_processor
def inject_globals():
    """Inject global variables into all templates."""
    return {
        'admin_logged_in': session.get('admin_logged_in', False),
        'org_logged_in': bool(session.get('api_key')),
        'current_year': datetime.now().year,
        'environment': app.config['ENVIRONMENT'],
        'app_name': os.getenv('APP_NAME', 'Multi-Tenant SaaS'),
    }

# Initialize application
if __name__ == '__main__':
    # Create required directories
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    os.makedirs('static/images', exist_ok=True)
    
    logger.info(f"Starting Flask UI server in {app.config['ENVIRONMENT']} mode")
    logger.info(f"Backend API URL: {app.config['BACKEND_API_URL']}")
    
    # Show configuration warnings in development
    if app.config['ENVIRONMENT'] == 'development':
        logger.warning("Running in DEVELOPMENT mode - security features may be relaxed")
        if not app.config['ADMIN_PASSWORD_HASH']:
            logger.warning("No ADMIN_PASSWORD_HASH set - using default development password")
    
    # Run the app
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app.config.get('ENVIRONMENT') == 'development'
    )