# Production Deployment Guide

## AI-Powered Resume Tailoring System

This guide provides comprehensive instructions for deploying the Resume Builder system in production environments.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Environment Setup](#environment-setup)
- [Docker Deployment](#docker-deployment)
- [Kubernetes Deployment](#kubernetes-deployment)
- [Database Setup](#database-setup)
- [Security Configuration](#security-configuration)
- [Monitoring Setup](#monitoring-setup)
- [Load Balancing](#load-balancing)
- [Backup and Recovery](#backup-and-recovery)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

**Minimum Production Requirements:**
- **CPU:** 4 cores (8 recommended)
- **RAM:** 8GB (16GB recommended)
- **Storage:** 100GB SSD (500GB recommended)
- **Network:** 1Gbps connection

**Operating System:**
- Ubuntu 20.04+ / CentOS 8+ / RHEL 8+
- Docker 20.10+
- Docker Compose 2.0+
- Kubernetes 1.20+ (if using K8s)

### Required Services
- PostgreSQL 14+
- Redis 6.2+
- Load Balancer (Nginx/HAProxy)
- SSL Certificate (Let's Encrypt or commercial)

## Environment Setup

### 1. Environment Variables

Create a production `.env` file:

```bash
# Application Settings
SECRET_KEY=your-super-secure-secret-key-change-in-production
DEBUG=false
API_V1_STR=/api/v1
PROJECT_NAME=Resume Builder API

# Database Configuration
DATABASE_URL=postgresql://username:password@db-server:5432/resume_builder
POSTGRES_USER=resume_builder_user
POSTGRES_PASSWORD=secure_database_password
POSTGRES_DB=resume_builder

# Redis Configuration
REDIS_URL=redis://redis-server:6379/0
REDIS_HOST=redis-server
REDIS_PORT=6379
REDIS_DB=0

# LLM Provider API Keys (Configure at least one)
OPENAI_API_KEY=sk-your-openai-api-key
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key
GOOGLE_API_KEY=your-google-api-key
XAI_API_KEY=xai-your-xai-api-key

# Security Settings
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=/var/log/resume-builder/app.log

# Performance Settings
MAX_UPLOAD_SIZE_MB=50
REQUEST_TIMEOUT_SECONDS=30
MAX_CONCURRENT_UPLOADS=10

# Email Configuration (Optional)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@company.com
SMTP_PASSWORD=your-app-password

# Monitoring (Optional)
SENTRY_DSN=https://your-sentry-dsn
```

### 2. Security Configuration

**Generate Secure Secret Key:**
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**File Permissions:**
```bash
chmod 600 .env
chown app:app .env
```

## Docker Deployment

### 1. Production Docker Compose

Create `docker-compose.prod.yml`:

```yaml
version: '3.8'

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile.prod
    container_name: resume-builder-app
    restart: unless-stopped
    env_file: .env
    ports:
      - "8000:8000"
    depends_on:
      - db
      - redis
    volumes:
      - ./uploads:/app/uploads
      - ./generated:/app/generated
      - ./logs:/app/logs
    networks:
      - resume-builder-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health/live"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  db:
    image: postgres:14-alpine
    container_name: resume-builder-db
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init.sql:/docker-entrypoint-initdb.d/init.sql
    networks:
      - resume-builder-network
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    container_name: resume-builder-redis
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    networks:
      - resume-builder-network
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 3

  nginx:
    image: nginx:alpine
    container_name: resume-builder-nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/ssl:/etc/nginx/ssl
      - ./frontend/build:/usr/share/nginx/html
    depends_on:
      - app
    networks:
      - resume-builder-network

volumes:
  postgres_data:
  redis_data:

networks:
  resume-builder-network:
    driver: bridge
```

### 2. Production Dockerfile

Create `Dockerfile.prod`:

```dockerfile
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DEBIAN_FRONTEND=noninteractive

# Create app user
RUN groupadd -r app && useradd -r -g app app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Set work directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY --chown=app:app . .

# Create necessary directories
RUN mkdir -p /app/uploads /app/generated /app/logs /app/temp
RUN chown -R app:app /app

# Switch to non-root user
USER app

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/health/live || exit 1

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### 3. Nginx Configuration

Create `nginx/nginx.conf`:

```nginx
events {
    worker_connections 1024;
}

http {
    upstream backend {
        server app:8000;
    }

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req_zone $binary_remote_addr zone=upload:10m rate=2r/s;

    server {
        listen 80;
        server_name your-domain.com;

        # Redirect to HTTPS
        return 301 https://$server_name$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name your-domain.com;

        # SSL Configuration
        ssl_certificate /etc/nginx/ssl/cert.pem;
        ssl_certificate_key /etc/nginx/ssl/key.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers ECDHE-RSA-AES128-GCM-SHA256:ECDHE-RSA-AES256-GCM-SHA384;
        ssl_prefer_server_ciphers off;

        # Security headers
        add_header X-Content-Type-Options nosniff;
        add_header X-Frame-Options DENY;
        add_header X-XSS-Protection "1; mode=block";
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";

        # Frontend
        location / {
            root /usr/share/nginx/html;
            index index.html index.htm;
            try_files $uri $uri/ /index.html;
        }

        # API endpoints
        location /api/ {
            limit_req zone=api burst=20 nodelay;
            
            proxy_pass http://backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            
            # Timeouts
            proxy_connect_timeout 60s;
            proxy_send_timeout 60s;
            proxy_read_timeout 60s;
        }

        # File upload endpoints (special handling)
        location /api/v1/sessions/*/upload-resume {
            limit_req zone=upload burst=5 nodelay;
            client_max_body_size 50M;
            
            proxy_pass http://backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            
            # Extended timeouts for uploads
            proxy_connect_timeout 120s;
            proxy_send_timeout 120s;
            proxy_read_timeout 120s;
        }

        # Health checks
        location /health {
            proxy_pass http://backend;
            access_log off;
        }

        # Static files caching
        location /static/ {
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
}
```

### 4. Deployment Commands

```bash
# Build and start services
docker-compose -f docker-compose.prod.yml build
docker-compose -f docker-compose.prod.yml up -d

# Check service status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f app

# Run database migrations
docker-compose -f docker-compose.prod.yml exec app alembic upgrade head
```

## Kubernetes Deployment

### 1. Kubernetes Manifests

Create `k8s/namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: resume-builder
```

Create `k8s/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: resume-builder-config
  namespace: resume-builder
data:
  API_V1_STR: "/api/v1"
  PROJECT_NAME: "Resume Builder API"
  LOG_LEVEL: "INFO"
  REDIS_HOST: "redis-service"
  REDIS_PORT: "6379"
  REDIS_DB: "0"
```

Create `k8s/secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: resume-builder-secrets
  namespace: resume-builder
type: Opaque
stringData:
  SECRET_KEY: "your-super-secure-secret-key"
  DATABASE_URL: "postgresql://user:pass@postgres-service:5432/resume_builder"
  OPENAI_API_KEY: "sk-your-openai-api-key"
  ANTHROPIC_API_KEY: "sk-ant-your-anthropic-key"
```

Create `k8s/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: resume-builder-app
  namespace: resume-builder
spec:
  replicas: 3
  selector:
    matchLabels:
      app: resume-builder-app
  template:
    metadata:
      labels:
        app: resume-builder-app
    spec:
      containers:
      - name: app
        image: your-registry/resume-builder:latest
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: resume-builder-config
        - secretRef:
            name: resume-builder-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health/live
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health/ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
        volumeMounts:
        - name: uploads-volume
          mountPath: /app/uploads
        - name: logs-volume
          mountPath: /app/logs
      volumes:
      - name: uploads-volume
        persistentVolumeClaim:
          claimName: uploads-pvc
      - name: logs-volume
        persistentVolumeClaim:
          claimName: logs-pvc
```

Create `k8s/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: resume-builder-service
  namespace: resume-builder
spec:
  selector:
    app: resume-builder-app
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: ClusterIP
```

Create `k8s/ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: resume-builder-ingress
  namespace: resume-builder
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/rate-limit: "100"
spec:
  tls:
  - hosts:
    - your-domain.com
    secretName: resume-builder-tls
  rules:
  - host: your-domain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: resume-builder-service
            port:
              number: 80
```

### 2. Deploy to Kubernetes

```bash
# Apply manifests
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml

# Check deployment status
kubectl get pods -n resume-builder
kubectl get services -n resume-builder

# Check logs
kubectl logs -n resume-builder deployment/resume-builder-app -f
```

## Database Setup

### 1. PostgreSQL Production Configuration

**postgresql.conf optimizations:**

```conf
# Memory settings
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 64MB
maintenance_work_mem = 256MB

# Checkpoint settings
wal_buffers = 16MB
checkpoint_completion_target = 0.9
checkpoint_timeout = 10min
max_wal_size = 2GB

# Connection settings
max_connections = 100
shared_preload_libraries = 'pg_stat_statements'

# Logging
log_statement = 'mod'
log_min_duration_statement = 1000
log_line_prefix = '%t [%p]: [%l-1] user=%u,db=%d,app=%a,client=%h '
```

### 2. Database Migration and Backup

```bash
# Run migrations
alembic upgrade head

# Create backup
pg_dump -h localhost -U username resume_builder > backup_$(date +%Y%m%d_%H%M%S).sql

# Automated backup script
cat > /usr/local/bin/backup_resume_db.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/var/backups/resume-builder"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
mkdir -p $BACKUP_DIR

pg_dump -h localhost -U resume_builder_user resume_builder | gzip > \
  $BACKUP_DIR/resume_builder_$TIMESTAMP.sql.gz

# Keep only last 7 days
find $BACKUP_DIR -name "*.sql.gz" -mtime +7 -delete
EOF

chmod +x /usr/local/bin/backup_resume_db.sh

# Add to crontab for daily backups
echo "0 2 * * * /usr/local/bin/backup_resume_db.sh" >> /etc/crontab
```

## Monitoring Setup

### 1. Health Monitoring Script

Create `monitoring/health_check.sh`:

```bash
#!/bin/bash

# Health monitoring script
ENDPOINT="https://your-domain.com"
ALERT_EMAIL="admin@company.com"

check_health() {
    local service_name=$1
    local url=$2
    local expected_status=$3
    
    response=$(curl -s -o /dev/null -w "%{http_code}" "$url")
    
    if [ "$response" -eq "$expected_status" ]; then
        echo "✅ $service_name is healthy (HTTP $response)"
        return 0
    else
        echo "❌ $service_name is unhealthy (HTTP $response)"
        echo "$service_name health check failed at $(date)" | \
          mail -s "Health Check Alert" $ALERT_EMAIL
        return 1
    fi
}

# Run health checks
check_health "API Liveness" "$ENDPOINT/health/live" 200
check_health "API Readiness" "$ENDPOINT/health/ready" 200
check_health "Comprehensive Health" "$ENDPOINT/health" 200

# Check database
if ! pg_isready -h localhost -p 5432 -U resume_builder_user; then
    echo "❌ Database connection failed"
    echo "Database connection failed at $(date)" | \
      mail -s "Database Alert" $ALERT_EMAIL
fi

# Check Redis
if ! redis-cli ping >/dev/null 2>&1; then
    echo "❌ Redis connection failed"
    echo "Redis connection failed at $(date)" | \
      mail -s "Redis Alert" $ALERT_EMAIL
fi
```

### 2. Log Monitoring with Logrotate

Create `/etc/logrotate.d/resume-builder`:

```conf
/var/log/resume-builder/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    copytruncate
    notifempty
    create 0644 app app
}
```

## Load Testing

### Performance Testing Script

```bash
#!/bin/bash

# Load testing script
cd load_tests

echo "Starting load testing suite..."

# Smoke test
echo "Running smoke test..."
python run_load_tests.py --scenario smoke --duration 2m

# Load test
echo "Running load test..."
python run_load_tests.py --scenario load --duration 5m

# Stress test
echo "Running stress test..."
python run_load_tests.py --scenario stress --duration 3m

echo "Load testing completed. Check load_test_results/ for detailed reports."
```

## Security Checklist

### Production Security Configuration

- [ ] Environment variables secured
- [ ] Database credentials rotated
- [ ] SSL/TLS certificates configured
- [ ] Security headers enabled
- [ ] Rate limiting configured
- [ ] File upload restrictions set
- [ ] CORS properly configured
- [ ] API authentication enabled
- [ ] Logs properly secured
- [ ] Firewall rules configured

### Security Commands

```bash
# Check SSL certificate
openssl s_client -connect your-domain.com:443 -servername your-domain.com

# Test security headers
curl -I https://your-domain.com

# Audit Docker image
docker scan your-image:latest

# Check file permissions
find /app -type f -perm /o+w
```

## Troubleshooting

### Common Issues

**1. Database Connection Issues**
```bash
# Check PostgreSQL status
systemctl status postgresql
docker-compose logs db

# Test connection
psql -h localhost -U resume_builder_user -d resume_builder -c "SELECT 1;"
```

**2. High Memory Usage**
```bash
# Check memory usage
docker stats
free -h

# Clear Redis cache
redis-cli FLUSHALL
```

**3. Application Errors**
```bash
# Check application logs
docker-compose logs -f app
tail -f /var/log/resume-builder/app.log

# Check system resources
htop
df -h
```

### Performance Issues

**Database Performance:**
```sql
-- Check slow queries
SELECT query, calls, total_time, mean_time 
FROM pg_stat_statements 
ORDER BY total_time DESC 
LIMIT 10;
```

**Cache Performance:**
```bash
# Redis memory usage
redis-cli INFO memory

# Cache hit rate
redis-cli INFO stats | grep keyspace
```

## Scaling Considerations

### Horizontal Scaling

1. **Load Balancing**: Use multiple application instances behind a load balancer
2. **Database Scaling**: Implement read replicas for PostgreSQL
3. **Cache Scaling**: Use Redis Cluster for distributed caching
4. **File Storage**: Move to object storage (S3/GCS) for uploads
5. **CDN**: Implement CDN for static assets

### Vertical Scaling

1. **CPU**: Monitor CPU usage and scale cores as needed
2. **Memory**: Increase RAM for better caching and processing
3. **Storage**: Use high-performance SSDs for database storage
4. **Network**: Ensure adequate bandwidth for file transfers

## Maintenance

### Regular Maintenance Tasks

```bash
# Weekly maintenance script
#!/bin/bash
echo "Starting weekly maintenance..."

# Database maintenance
psql -h localhost -U resume_builder_user -d resume_builder -c "VACUUM ANALYZE;"

# Clear old uploaded files (older than 30 days)
find /app/uploads -type f -mtime +30 -delete

# Clear old generated documents (older than 7 days)
find /app/generated -type f -mtime +7 -delete

# Update system packages (schedule during maintenance window)
apt update && apt upgrade -y

# Restart services if needed
docker-compose restart redis

echo "Maintenance completed."
```

This deployment guide provides comprehensive instructions for production deployment of the AI-Powered Resume Tailoring System. Follow the security checklist and monitoring setup to ensure a robust production environment.