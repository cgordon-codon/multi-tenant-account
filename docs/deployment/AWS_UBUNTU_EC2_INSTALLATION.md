# AWS Ubuntu EC2 Installation Guide

Complete guide for deploying the Multi-Tenant SaaS Platform on AWS Ubuntu EC2 with production-grade security and monitoring.

## 📋 Prerequisites

### AWS Requirements
- **AWS Account** with EC2 access
- **Domain Name** (for SSL certificates)
- **Basic AWS Knowledge** (EC2, Security Groups, Route 53)

### Local Requirements
- SSH client
- Domain DNS management access
- Git

## 🏗️ Infrastructure Setup

### 1. EC2 Instance Creation

#### Recommended Instance Configuration
```bash
# Instance Type: t3.medium or larger
# - vCPUs: 2
# - RAM: 4 GB  
# - Network: Up to 5 Gigabit
# - Cost: ~$30/month

# Storage: 20GB+ General Purpose SSD (gp3)
# - Root Volume: 20GB (minimum)
# - Additional: 10GB for databases (recommended)
```

#### Launch Instance
1. **Go to EC2 Console** → Launch Instance
2. **Choose AMI**: Ubuntu Server 22.04 LTS (64-bit x86)
3. **Instance Type**: t3.medium (or t3.large for high traffic)
4. **Key Pair**: Create new or use existing SSH key pair
5. **Storage**: 
   - Root: 20GB gp3
   - Additional: 10GB gp3 (mount as `/var/lib/docker`)
6. **Tags**: Name = "multi-tenant-saas-prod"

### 2. Security Group Configuration

Create security group with these inbound rules:

```bash
# SSH Access
Type: SSH
Protocol: TCP
Port: 22
Source: Your IP/32 (or 0.0.0.0/0 for global access - less secure)

# HTTP Traffic  
Type: HTTP
Protocol: TCP
Port: 80
Source: 0.0.0.0/0

# HTTPS Traffic
Type: HTTPS  
Protocol: TCP
Port: 443
Source: 0.0.0.0/0

# Application Ports (temporary, will be proxied via nginx)
Type: Custom TCP
Protocol: TCP
Port: 8000
Source: 0.0.0.0/0

Type: Custom TCP
Protocol: TCP
Port: 5001  
Source: 0.0.0.0/0
```

### 3. Elastic IP Assignment

1. **Allocate Elastic IP** in EC2 Console
2. **Associate** with your instance
3. **Update DNS** records to point your domain to the Elastic IP

## 🚀 Initial Server Setup

### 1. Connect to Instance

```bash
# Replace 'your-key.pem' and 'your-elastic-ip' with your values
ssh -i your-key.pem ubuntu@your-elastic-ip

# Optional: Create SSH alias in ~/.ssh/config
Host saas-prod
    HostName your-elastic-ip
    User ubuntu
    IdentityFile ~/.ssh/your-key.pem
    
# Then connect with: ssh saas-prod
```

### 2. System Updates & Dependencies

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install essential packages
sudo apt install -y \
    curl \
    wget \
    git \
    unzip \
    software-properties-common \
    apt-transport-https \
    ca-certificates \
    gnupg \
    lsb-release \
    ufw \
    fail2ban \
    htop \
    tree

# Install Docker
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg

echo "deb [arch=amd64 signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Add ubuntu user to docker group
sudo usermod -aG docker ubuntu

# Install nginx
sudo apt install -y nginx

# Install certbot for SSL
sudo apt install -y certbot python3-certbot-nginx
```

### 3. Firewall Configuration

```bash
# Configure UFW firewall
sudo ufw default deny incoming
sudo ufw default allow outgoing

# Allow essential services
sudo ufw allow ssh
sudo ufw allow 'Nginx Full'
sudo ufw allow 8000/tcp  # Temporary for setup
sudo ufw allow 5001/tcp  # Temporary for setup

# Enable firewall
sudo ufw --force enable

# Configure fail2ban for SSH protection
sudo cp /etc/fail2ban/jail.conf /etc/fail2ban/jail.local
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

## 🔧 Application Deployment

### 1. Clone Repository

```bash
# Clone the application (replace with your repository URL)
cd /home/ubuntu
git clone https://github.com/your-username/multi-tenant-accounts.git
cd multi-tenant-accounts

# Set proper permissions
sudo chown -R ubuntu:ubuntu /home/ubuntu/multi-tenant-accounts
```

### 2. Production Environment Configuration

```bash
# Copy production environment template
cp environments/production/.env.production .env

# Generate secure secrets (run this script)
cat > generate_production_secrets.sh << 'EOF'
#!/bin/bash

# Generate secure random keys
SECRET_KEY=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-43)
JWT_SECRET_KEY=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-43)
UI_SECRET_KEY=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-43)
DB_PASSWORD=$(openssl rand -base64 24 | tr -d "=+/" | cut -c1-32)

# Generate admin password hash
read -s -p "Enter admin password: " ADMIN_PASSWORD
echo
ADMIN_HASH=$(python3 -c "import bcrypt; print(bcrypt.hashpw('$ADMIN_PASSWORD'.encode(), bcrypt.gensalt()).decode())")

# Update .env file
sed -i "s/SECRET_KEY=.*/SECRET_KEY=$SECRET_KEY/" .env
sed -i "s/JWT_SECRET_KEY=.*/JWT_SECRET_KEY=$JWT_SECRET_KEY/" .env  
sed -i "s/UI_SECRET_KEY=.*/UI_SECRET_KEY=$UI_SECRET_KEY/" .env
sed -i "s/POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$DB_PASSWORD/" .env
sed -i "s|DATABASE_URL=.*|DATABASE_URL=postgresql+psycopg2://saasuser:$DB_PASSWORD@db:5432/saas_db|" .env
sed -i "s|ASYNC_DATABASE_URL=.*|ASYNC_DATABASE_URL=postgresql+asyncpg://saasuser:$DB_PASSWORD@db:5432/saas_db|" .env
sed -i "s/ADMIN_PASSWORD_HASH=.*/ADMIN_PASSWORD_HASH='$ADMIN_HASH'/" .env

# Set production environment
sed -i "s/ENVIRONMENT=development/ENVIRONMENT=production/" .env
sed -i "s/DEBUG=true/DEBUG=false/" .env

echo "✅ Production secrets generated and configured!"
echo "🔐 Database password: $DB_PASSWORD"
echo "🔑 Admin password hash: $ADMIN_HASH"
echo ""
echo "⚠️  IMPORTANT: Save these credentials securely!"
EOF

chmod +x generate_production_secrets.sh
./generate_production_secrets.sh

# Update domain configuration
read -p "Enter your domain (e.g., myapp.com): " DOMAIN
sed -i "s/localhost/$DOMAIN/g" .env
```

### 3. SSL Certificate Setup

```bash
# Get SSL certificate (replace yourdomain.com)
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Test automatic renewal
sudo certbot renew --dry-run
```

### 4. Nginx Configuration

```bash
# Create nginx configuration
sudo tee /etc/nginx/sites-available/multi-tenant-saas << EOF
# HTTP redirect to HTTPS
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    return 301 https://\$server_name\$request_uri;
}

# HTTPS configuration
server {
    listen 443 ssl http2;
    server_name yourdomain.com www.yourdomain.com;

    # SSL configuration (managed by certbot)
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    
    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin";
    
    # API proxy
    location /api/ {
        proxy_pass http://localhost:8000/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 30s;
        proxy_read_timeout 30s;
    }
    
    # Health check endpoint  
    location /health {
        proxy_pass http://localhost:8000/health;
        access_log off;
    }
    
    # Main application
    location / {
        proxy_pass http://localhost:5001/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 30s;
        proxy_read_timeout 30s;
    }
    
    # Static files caching
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg)$ {
        proxy_pass http://localhost:5001;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
EOF

# Replace yourdomain.com with your actual domain
sudo sed -i "s/yourdomain.com/$DOMAIN/g" /etc/nginx/sites-available/multi-tenant-saas

# Enable the site
sudo ln -s /etc/nginx/sites-available/multi-tenant-saas /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default

# Test nginx configuration
sudo nginx -t

# Reload nginx
sudo systemctl reload nginx
```

### 5. Deploy Application

```bash
# Use production Docker Compose file
docker-compose -f infrastructure/docker/docker-compose.yml up -d

# Wait for services to start
echo "Waiting for services to start..."
sleep 30

# Check service health
docker-compose -f infrastructure/docker/docker-compose.yml ps
curl -s http://localhost:8000/health | jq '.'
curl -s http://localhost:5001/health | jq '.'

# Test HTTPS access
curl -s https://$DOMAIN/health | jq '.'
```

## 🔐 Security Hardening

### 1. SSH Security

```bash
# Disable password authentication (SSH key only)
sudo sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo sed -i 's/#PubkeyAuthentication yes/PubkeyAuthentication yes/' /etc/ssh/sshd_config
sudo sed -i 's/#PermitRootLogin yes/PermitRootLogin no/' /etc/ssh/sshd_config

# Restart SSH service
sudo systemctl restart sshd
```

### 2. Database Security

```bash
# Create database backup script
cat > /home/ubuntu/backup_database.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/home/ubuntu/backups/database"
DATE=$(date +"%Y%m%d_%H%M%S")
CONTAINER="multi-tenant-accounts-db-1"

mkdir -p $BACKUP_DIR

# Create database backup
docker exec $CONTAINER pg_dumpall -U saasuser > "$BACKUP_DIR/backup_$DATE.sql"

# Keep only last 7 days of backups
find $BACKUP_DIR -name "backup_*.sql" -mtime +7 -delete

echo "Database backup completed: backup_$DATE.sql"
EOF

chmod +x /home/ubuntu/backup_database.sh

# Create daily backup cron job
echo "0 2 * * * /home/ubuntu/backup_database.sh" | crontab -
```

### 3. Log Monitoring

```bash
# Create log monitoring script
cat > /home/ubuntu/monitor_logs.sh << 'EOF'
#!/bin/bash
LOG_DIR="/home/ubuntu/multi-tenant-accounts/logs"
mkdir -p $LOG_DIR

# Monitor application logs
docker-compose -f infrastructure/docker/docker-compose.yml logs --tail=100 > "$LOG_DIR/app_$(date +%Y%m%d).log"

# Monitor nginx access logs
sudo tail -n 1000 /var/log/nginx/access.log > "$LOG_DIR/nginx_access_$(date +%Y%m%d).log"

# Monitor nginx error logs  
sudo tail -n 1000 /var/log/nginx/error.log > "$LOG_DIR/nginx_error_$(date +%Y%m%d).log"

# Clean old logs (keep 30 days)
find $LOG_DIR -name "*.log" -mtime +30 -delete
EOF

chmod +x /home/ubuntu/monitor_logs.sh

# Run log monitoring daily
echo "0 1 * * * /home/ubuntu/monitor_logs.sh" | crontab -l | { cat; echo "0 1 * * * /home/ubuntu/monitor_logs.sh"; } | crontab -
```

## 📊 Monitoring & Maintenance

### 1. Health Monitoring

```bash
# Create health check script
cat > /home/ubuntu/health_check.sh << 'EOF'
#!/bin/bash

echo "=== Multi-Tenant SaaS Health Check ===" 
echo "Date: $(date)"
echo ""

# Check Docker containers
echo "🐳 Docker Container Status:"
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""

# Check application health
echo "🔍 Application Health:"
API_HEALTH=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health)
UI_HEALTH=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:5001/health)

echo "Backend API: $API_HEALTH"
echo "Frontend UI: $UI_HEALTH"
echo ""

# Check disk usage
echo "💾 Disk Usage:"
df -h / /var/lib/docker
echo ""

# Check memory usage
echo "🧠 Memory Usage:"
free -h
echo ""

# Check SSL certificate expiry
echo "🔐 SSL Certificate:"
echo "Expires: $(echo | openssl s_client -servername $DOMAIN -connect $DOMAIN:443 2>/dev/null | openssl x509 -noout -dates | grep notAfter)"
echo ""

# Check recent errors
echo "⚠️  Recent Nginx Errors:"
sudo tail -n 5 /var/log/nginx/error.log 2>/dev/null || echo "No recent errors"
EOF

chmod +x /home/ubuntu/health_check.sh

# Run health check
./health_check.sh
```

### 2. Update Script

```bash
# Create update script
cat > /home/ubuntu/update_application.sh << 'EOF'
#!/bin/bash

echo "🚀 Starting application update..."
cd /home/ubuntu/multi-tenant-accounts

# Backup current version
echo "📦 Creating backup..."
docker-compose -f infrastructure/docker/docker-compose.yml down
cp -r . ../multi-tenant-accounts-backup-$(date +%Y%m%d_%H%M%S)

# Pull latest changes
echo "⬇️  Pulling latest changes..."
git pull origin main

# Backup database
echo "💾 Backing up database..."
./backup_database.sh

# Update and restart services
echo "🔄 Updating services..."
docker-compose -f infrastructure/docker/docker-compose.yml build --no-cache
docker-compose -f infrastructure/docker/docker-compose.yml up -d

# Wait for services
echo "⏳ Waiting for services to start..."
sleep 30

# Health check
echo "🏥 Running health check..."
./health_check.sh

echo "✅ Update completed!"
EOF

chmod +x /home/ubuntu/update_application.sh
```

## 🚨 Troubleshooting

### Common Issues

#### 1. Docker Permission Errors
```bash
# Fix docker permission issues
sudo usermod -aG docker ubuntu
newgrp docker
docker ps
```

#### 2. Port Already in Use
```bash
# Check what's using a port (e.g., port 80)
sudo netstat -tulnp | grep :80
sudo fuser -k 80/tcp  # Kill process using port 80
```

#### 3. SSL Certificate Issues
```bash
# Renew SSL certificate manually
sudo certbot renew
sudo nginx -t && sudo systemctl reload nginx
```

#### 4. Database Connection Issues
```bash
# Check database logs
docker-compose -f infrastructure/docker/docker-compose.yml logs db

# Reset database (⚠️ DATA LOSS!)
docker-compose -f infrastructure/docker/docker-compose.yml down -v
docker-compose -f infrastructure/docker/docker-compose.yml up -d
```

#### 5. Application Logs
```bash
# View real-time logs
docker-compose -f infrastructure/docker/docker-compose.yml logs -f

# View specific service logs
docker-compose -f infrastructure/docker/docker-compose.yml logs backend
docker-compose -f infrastructure/docker/docker-compose.yml logs ui
```

## 📈 Scaling & Performance

### 1. Vertical Scaling
- **t3.large**: 2 vCPU, 8GB RAM (~$60/month)
- **t3.xlarge**: 4 vCPU, 16GB RAM (~$120/month)

### 2. Horizontal Scaling Setup
```bash
# Load balancer configuration (requires multiple instances)
# Setup Application Load Balancer (ALB)
# Configure Auto Scaling Groups
# Use RDS for managed database
```

### 3. Performance Monitoring
```bash
# Monitor resource usage
htop
docker stats
```

## 🎯 Post-Deployment Checklist

- [ ] **SSL Certificate**: HTTPS working with valid certificate
- [ ] **Application Access**: Both admin and user interfaces accessible
- [ ] **Database**: Successfully connected and initialized
- [ ] **Backups**: Daily database backups configured
- [ ] **Security**: SSH key-only, firewall enabled, fail2ban active
- [ ] **Monitoring**: Health checks and log monitoring active
- [ ] **DNS**: Domain properly configured to point to Elastic IP
- [ ] **Performance**: Load testing completed
- [ ] **Documentation**: Credentials and access details documented securely

## 📞 Support

For issues or questions:
1. Check the troubleshooting section above
2. Review application logs: `docker-compose logs`
3. Check system resources: `htop`, `df -h`
4. Verify firewall settings: `sudo ufw status`

---

**🎉 Congratulations!** Your Multi-Tenant SaaS Platform is now running on AWS with production-grade security and monitoring.

**Access URLs:**
- **Admin Interface**: https://yourdomain.com/admin/login
- **API Documentation**: https://yourdomain.com/api/docs
- **Health Check**: https://yourdomain.com/health

**Default Admin Credentials**: As configured during setup