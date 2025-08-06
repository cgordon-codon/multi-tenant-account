#!/usr/bin/env python3
"""
Development server runner for Multi-Tenant SaaS API.

This script starts the FastAPI development server with uvicorn.
"""

import os
import sys
import subprocess
from pathlib import Path

def main():
    """Start the development server."""
    # Get the project root directory
    project_root = Path(__file__).parent
    backend_dir = project_root / "backend"
    
    # Change to backend directory
    os.chdir(backend_dir)
    
    # Add backend directory to Python path
    sys.path.insert(0, str(backend_dir))
    
    print("🚀 Starting Multi-Tenant SaaS API Server...")
    print(f"📁 Working directory: {backend_dir}")
    print("🌐 Server will be available at: http://localhost:8000")
    print("📚 API docs will be available at: http://localhost:8000/docs")
    print("🔧 ReDoc will be available at: http://localhost:8000/redoc")
    print("-" * 60)
    
    try:
        # Run uvicorn with the FastAPI app
        subprocess.run([
            "uvicorn",
            "app.main:app",
            "--host", "0.0.0.0",
            "--port", "8000",
            "--reload",
            "--reload-dir", "app",
            "--log-level", "info"
        ], check=True)
        
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Server failed to start: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
        sys.exit(0)
    except FileNotFoundError:
        print("\n❌ uvicorn not found. Please install requirements:")
        print("   pip install -r requirements.txt")
        sys.exit(1)

if __name__ == "__main__":
    main()