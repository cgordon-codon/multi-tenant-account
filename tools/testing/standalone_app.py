#!/usr/bin/env python3
"""
Standalone multi-tenant SaaS application
This is a completely self-contained version that doesn't depend on the complex modules
"""

import os
import secrets
import uuid
from typing import List, Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, Column, String, DateTime, ForeignKey, Boolean, text
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.dialects.postgresql import UUID
import bcrypt
import uvicorn

# Configuration from environment
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://saasuser:saaspass123@db:5432/saas_db")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

print(f"Starting application with DATABASE_URL: {DATABASE_URL[:50]}...")
print(f"Environment: {ENVIRONMENT}")

# Database setup
try:
    engine = create_engine(DATABASE_URL, echo=False)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base = declarative_base()
    print("✅ Database engine created successfully")
except Exception as e:
    print(f"❌ Database connection failed: {e}")
    exit(1)

# Simple models
class Organization(Base):
    __tablename__ = "organizations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, nullable=False, index=True)
    api_key = Column(String, unique=True, nullable=False, index=True)
    api_secret_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")

class User(Base):
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    organization = relationship("Organization", back_populates="users")

# Create tables
try:
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created successfully")
except Exception as e:
    print(f"❌ Failed to create tables: {e}")
    # Don't exit, maybe tables already exist

# FastAPI app
app = FastAPI(
    title="Multi-Tenant SaaS Platform",
    description="A secure multi-tenant SaaS platform with FastAPI and PostgreSQL",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5000", "http://localhost:3000", "http://localhost:5001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class OrgCreate(BaseModel):
    name: str

class OrgOut(BaseModel):
    id: str
    name: str
    api_key: str
    api_secret: Optional[str] = None

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: str
    email: str
    is_active: bool

# Utility functions
def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def generate_api_credentials():
    """Generate API key and secret"""
    api_key = secrets.token_urlsafe(32)
    api_secret = secrets.token_urlsafe(64)
    return api_key, api_secret

def hash_secret(secret: str) -> str:
    """Hash an API secret"""
    return hash_password(secret)

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Authentication dependency
def get_organization(
    x_api_key: str = Header(None, alias="X-API-Key"),
    x_api_secret: str = Header(None, alias="X-API-Secret"),
    db: Session = Depends(get_db)
) -> Organization:
    """Get organization from API credentials"""
    if not x_api_key or not x_api_secret:
        raise HTTPException(status_code=401, detail="API credentials required")
    
    org = db.query(Organization).filter(Organization.api_key == x_api_key).first()
    if not org:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    if not verify_password(x_api_secret, org.api_secret_hash):
        raise HTTPException(status_code=401, detail="Invalid API secret")
    
    return org

# Routes
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    db_status = "disconnected"
    
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"
    
    return {
        "status": "healthy" if db_status == "connected" else "unhealthy",
        "database": db_status,
        "environment": ENVIRONMENT,
        "message": "Multi-tenant SaaS API is running!"
    }

@app.post("/orgs/", response_model=OrgOut)
async def create_organization(org: OrgCreate, db: Session = Depends(get_db)):
    """Create a new organization"""
    # Check if organization name already exists
    existing = db.query(Organization).filter(Organization.name == org.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Organization name already exists")
    
    # Generate API credentials
    api_key, api_secret = generate_api_credentials()
    api_secret_hash = hash_secret(api_secret)
    
    # Create organization
    db_org = Organization(
        name=org.name,
        api_key=api_key,
        api_secret_hash=api_secret_hash
    )
    db.add(db_org)
    db.commit()
    db.refresh(db_org)
    
    return OrgOut(
        id=str(db_org.id),
        name=db_org.name,
        api_key=db_org.api_key,
        api_secret=api_secret  # Only returned on creation
    )

@app.post("/orgs/{org_id}/users/", response_model=UserOut)
async def create_user(
    org_id: str,
    user: UserCreate,
    organization: Organization = Depends(get_organization),
    db: Session = Depends(get_db)
):
    """Create a new user for an organization"""
    # Verify the org_id matches the authenticated organization
    if str(organization.id) != org_id:
        raise HTTPException(status_code=403, detail="Cannot create users for other organizations")
    
    # Check if user email already exists in this organization
    existing = db.query(User).filter(
        User.email == user.email,
        User.organization_id == organization.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="User already exists in this organization")
    
    # Create user
    password_hash = hash_password(user.password)
    db_user = User(
        email=user.email,
        password_hash=password_hash,
        organization_id=organization.id
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    return UserOut(
        id=str(db_user.id),
        email=db_user.email,
        is_active=db_user.is_active
    )

@app.get("/users/", response_model=List[UserOut])
async def list_users(
    organization: Organization = Depends(get_organization),
    db: Session = Depends(get_db)
):
    """List users for the authenticated organization"""
    users = db.query(User).filter(User.organization_id == organization.id).all()
    
    return [
        UserOut(
            id=str(user.id),
            email=user.email,
            is_active=user.is_active
        )
        for user in users
    ]

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Multi-tenant SaaS API is running!",
        "docs": "/docs",
        "health": "/health",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    print("🚀 Starting Multi-tenant SaaS API server...")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        reload=False  # Disable reload to avoid issues
    )