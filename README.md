# Multi-Tenant SaaS Platform

A production-ready multi-tenant SaaS application with FastAPI backend, Flask frontend, PostgreSQL database, and comprehensive security features.

## 🚀 Quick Start (3 Steps)

### 1. Prerequisites
- **Docker** and **Docker Compose** installed
- **Git** for cloning the repository

### 2. Start the Application
```bash
# Clone the repository
git clone <your-repository-url>
cd multi-tenant-accounts

# Start everything with one command
./start.sh
```

### 3. Access Your Application
- **🌐 Admin Interface**: http://localhost:5001/admin/login
- **👤 Credentials**: Username: `admin`, Password: `admin123`
- **📚 API Docs**: http://localhost:8000/docs

## 🎯 What You Get

### 🏢 Multi-Tenant Architecture
- **Organizations**: Each client gets their own isolated space
- **Users**: Multiple users per organization with role-based access
- **API Keys**: Secure API access per organization
- **Data Isolation**: Complete separation between tenants

### 🔐 Security Features
- **Row-Level Security**: Database-level tenant isolation
- **Authentication**: Secure login with bcrypt password hashing
- **API Security**: Key-based authentication with rate limiting
- **CSRF Protection**: Built-in security against cross-site attacks

### 📊 Administration
- **Admin Dashboard**: Manage organizations and users
- **User Management**: Create, update, and manage user accounts
- **API Documentation**: Interactive Swagger UI
- **Health Monitoring**: Built-in health checks and status pages

### 🛠️ Development Features
- **Hot Reload**: Automatic code reloading during development
- **Docker Compose**: Complete development environment
- **Database Migrations**: Automated schema management
- **Test Data**: Built-in test data generation tools

## 📱 Using Your Application

### Admin Interface
1. **Login**: Go to http://localhost:5001/admin/login
2. **Create Organizations**: Set up new client organizations
3. **Manage Users**: Add users to organizations
4. **Monitor**: Check system health and usage

### API Access
1. **Documentation**: Visit http://localhost:8000/docs
2. **Create Organization**: Use the admin interface or API
3. **Get API Keys**: Each organization gets unique API credentials
4. **Make Requests**: Use API keys for programmatic access

### Organization Portal
1. **Login**: http://localhost:5001/org/login
2. **Use API Keys**: From organization creation
3. **Manage Data**: Organization-specific data and users

## 🔧 Development

### Common Commands
```bash
# Start the application
./start.sh

# Stop the application  
./stop.sh

# View logs
docker-compose -f infrastructure/docker/docker-compose.yml logs -f

# Check service status
docker-compose -f infrastructure/docker/docker-compose.yml ps

# Reset database (fresh start)
./reset.sh
```

### Project Structure
```
multi-tenant-saas/
├── 📚 docs/                    # Documentation
├── 🔧 backend/                 # FastAPI backend
├── 🎨 ui/                      # Flask frontend  
├── 🏗️ infrastructure/          # Docker & deployment
├── 🛠️ tools/                   # Utilities & scripts
├── 🌍 environments/            # Config templates
├── start.sh                   # Quick start script
└── README.md                  # This file
```

### Environment Configuration
- **Development**: Automatically uses `environments/development/.env`
- **Production**: See `docs/deployment/AWS_UBUNTU_EC2_INSTALLATION.md`
- **Custom**: Copy and modify `.env` file as needed

## 🚀 Production Deployment

### AWS EC2 (Recommended)
```bash
# Automated deployment on Ubuntu EC2
./infrastructure/scripts/deploy.sh production

# Or follow the detailed guide
cat docs/deployment/AWS_UBUNTU_EC2_INSTALLATION.md
```

### Production Features
- **SSL/HTTPS**: Automatic Let's Encrypt certificates
- **Nginx Reverse Proxy**: Load balancing and security
- **Automated Backups**: Daily database backups
- **Monitoring**: Health checks and log management
- **Security Hardening**: Firewall, SSH keys, rate limiting

## 📖 Documentation

- **📋 [Quick Start Guide](docs/deployment/QUICK_START_GUIDE.md)** - Detailed setup instructions
- **🚀 [AWS Deployment](docs/deployment/AWS_UBUNTU_EC2_INSTALLATION.md)** - Production deployment on EC2
- **🔐 [Security Guide](docs/security/)** - Security features and best practices
- **📚 [API Reference](docs/api/)** - Complete API documentation
- **🛠️ [Development Guide](docs/development/)** - Development setup and contribution guide

## 🧪 Testing

### Generate Test Data
```bash
# Generate sample organizations and users
python tools/data-generation/demo_data_pipeline.py

# Validate the data pipeline
python tools/testing/validate_generated_data.py
```

### Run Tests
```bash
# All tests
./test.sh

# Backend tests only
cd backend && python -m pytest

# Frontend tests only  
cd ui && python -m pytest
```

## 🛟 Troubleshooting

### Common Issues

#### Services Won't Start
```bash
# Check Docker is running
docker info

# Check for port conflicts
sudo lsof -i :8000
sudo lsof -i :5001

# Reset everything
./reset.sh
```

#### Database Connection Issues
```bash
# Check database health
docker-compose -f infrastructure/docker/docker-compose.yml exec db pg_isready

# View database logs
docker-compose -f infrastructure/docker/docker-compose.yml logs db
```

#### Permission Issues
```bash
# Add user to docker group (Linux/Mac)
sudo usermod -aG docker $USER
newgrp docker

# Or run with sudo (not recommended)
sudo ./start.sh
```

### Getting Help

1. **Check the logs**: `docker-compose -f infrastructure/docker/docker-compose.yml logs`
2. **Verify services**: `docker-compose -f infrastructure/docker/docker-compose.yml ps`
3. **Check documentation**: Files in `docs/` directory
4. **Reset and retry**: `./reset.sh` then `./start.sh`

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes and test thoroughly
4. Commit: `git commit -m 'Add amazing feature'`
5. Push: `git push origin feature/amazing-feature`
6. Create a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🎉 Success Checklist

After running `./start.sh`, verify:

- [ ] **✅ Services Running**: All containers show "Up" status
- [ ] **✅ Admin Access**: Can login at http://localhost:5001/admin/login
- [ ] **✅ API Working**: http://localhost:8000/docs loads successfully  
- [ ] **✅ Database Connected**: Can create organizations and users
- [ ] **✅ Health Checks**: Both `/health` endpoints respond

**🚀 You now have a fully functional multi-tenant SaaS platform!**

---

**Need help?** Check the `docs/` directory for detailed guides or run `./start.sh` and follow the on-screen instructions.