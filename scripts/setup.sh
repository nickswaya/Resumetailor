#!/bin/bash

# AI-Powered Resume Tailoring System Setup Script
set -e

echo "🚀 Setting up AI-Powered Resume Tailoring System..."

# Check if Python virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install Python dependencies
echo "Installing Python dependencies..."
pip install -r requirements.txt

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from example..."
    cp .env.example .env
    echo "⚠️  Please edit .env file with your actual configuration values"
fi

# Check if Docker is available
if command -v docker &> /dev/null && command -v docker-compose &> /dev/null || command -v docker &> /dev/null; then
    echo "🐳 Starting Docker services..."
    
    # Use docker compose if available, fallback to docker-compose
    if command -v docker-compose &> /dev/null; then
        DOCKER_COMPOSE_CMD="docker-compose"
    else
        DOCKER_COMPOSE_CMD="docker compose"
    fi
    
    # Start PostgreSQL and Redis
    $DOCKER_COMPOSE_CMD up -d postgres redis
    
    # Wait for services to be ready
    echo "Waiting for database to be ready..."
    sleep 10
    
    # Run database migrations
    echo "Running database migrations..."
    alembic upgrade head
    
    echo "✅ Database setup complete!"
else
    echo "⚠️  Docker not found. Please install Docker to run the full environment."
    echo "   You can still run tests and develop without Docker."
fi

# Run tests to verify setup
echo "Running tests to verify setup..."
python -m pytest -v

echo ""
echo "🎉 Setup complete!"
echo ""
echo "To start the development server:"
echo "  source venv/bin/activate"
echo "  uvicorn main:app --reload --host 0.0.0.0 --port 8000"
echo ""
echo "To start with Docker:"
echo "  docker-compose up --build"
echo ""
echo "API Documentation will be available at:"
echo "  http://localhost:8000/api/v1/docs"
echo ""
echo "Health check endpoint:"
echo "  http://localhost:8000/health"