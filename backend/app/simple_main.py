#!/usr/bin/env python3
"""
Simplified main.py for starting the multi-tenant SaaS application
"""

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import uvicorn

# Simple configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://saasuser:saaspass123@db:5432/saas_db")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")

# FastAPI app
app = FastAPI(
    title="Multi-Tenant SaaS Platform",
    description="A secure multi-tenant SaaS platform with FastAPI and PostgreSQL",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple database setup
try:
    engine = create_engine(DATABASE_URL, echo=True)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
except Exception as e:
    print(f"Database connection failed: {e}")
    engine = None
    SessionLocal = None

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    db_status = "disconnected"
    
    if engine:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_status = "connected"
        except Exception as e:
            db_status = f"error: {str(e)}"
    
    return {
        "status": "healthy" if db_status == "connected" else "unhealthy",
        "database": db_status,
        "environment": os.getenv("ENVIRONMENT", "development")
    }

# Simple models
class OrgCreate(BaseModel):
    name: str

class OrgOut(BaseModel):
    id: str
    name: str
    api_key: str
    api_secret: str = None

# Simple organization creation (for testing)
@app.post("/orgs/", response_model=OrgOut)
async def create_organization(org: OrgCreate):
    """Create a new organization (simplified version)"""
    import uuid
    import secrets
    
    org_id = str(uuid.uuid4())
    api_key = secrets.token_urlsafe(32)
    api_secret = secrets.token_urlsafe(64)
    
    return OrgOut(
        id=org_id,
        name=org.name,
        api_key=api_key,
        api_secret=api_secret
    )

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        "simple_main:app",
        host="0.0.0.0",
        port=port,
        reload=os.getenv("ENABLE_RELOAD", "true").lower() == "true"
    )