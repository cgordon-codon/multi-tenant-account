#!/usr/bin/env python3
"""
Optimized startup script for Flask UI with proper development mode handling.
"""
import os
import sys
import logging
from werkzeug.serving import run_simple
from werkzeug._reloader import ReloaderLoop

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_optimized_reloader():
    """Create a reloader that excludes system libraries."""
    class OptimizedReloaderLoop(ReloaderLoop):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            
        def _iter_module_files(self):
            """Only watch application files, not system libraries."""
            for filename in super()._iter_module_files():
                # Skip system libraries and site-packages
                if '/usr/local/lib/' in filename or '/site-packages/' in filename:
                    continue
                # Skip __pycache__ directories
                if '__pycache__' in filename:
                    continue
                # Only watch files in the app directory
                if not filename.startswith('/app/'):
                    continue
                yield filename
    
    return OptimizedReloaderLoop

def main():
    """Start the Flask application with optimized settings."""
    try:
        # Import the Flask app
        from app import app
        
        # Clear problematic environment variables
        os.environ.pop('WERKZEUG_SERVER_FD', None)
        os.environ.pop('WERKZEUG_RUN_MAIN', None)
        
        # Development mode optimizations
        if os.getenv('ENVIRONMENT', 'development') == 'development':
            logger.info("Starting Flask UI in optimized development mode")
            
            # Start with basic Flask development server - no reloader to prevent port conflicts
            app.run(
                host='0.0.0.0',
                port=5000,
                debug=True,
                use_reloader=False,  # Disable reloader to prevent port conflicts
                threaded=True
            )
        else:
            # Production mode
            logger.info("Starting Flask UI in production mode")
            app.run(
                host='0.0.0.0',
                port=5000,
                debug=False,
                threaded=True
            )
            
    except Exception as e:
        logger.error(f"Failed to start Flask application: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()