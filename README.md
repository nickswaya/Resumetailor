# AI-Powered Resume Tailoring System

A FastAPI-based backend system for automatically tailoring resumes to job descriptions using AI.

## Quick Start

### Prerequisites
- Python 3.11+
- Docker and Docker Compose (optional but recommended)

### Setup

1. **Automated Setup** (Recommended):
   ```bash
   chmod +x scripts/setup.sh
   ./scripts/setup.sh
   ```

2. **Manual Setup**:
   ```bash
   # Create and activate virtual environment
   python3 -m venv venv
   source venv/bin/activate
   
   # Install dependencies
   pip install -r requirements.txt
   
   # Copy environment configuration
   cp .env.example .env
   # Edit .env with your configuration
   
   # Start services with Docker (optional)
   docker-compose up -d postgres redis
   
   # Run database migrations (if Docker is running)
   alembic upgrade head
   ```

### Running the Application

#### With Docker (Full Environment):
```bash
docker-compose up --build
```

#### Without Docker (Development Mode):
```bash
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### API Documentation

Once running, access the interactive API documentation at:
- **Swagger UI**: http://localhost:8000/api/v1/docs
- **ReDoc**: http://localhost:8000/api/v1/redoc

### Health Check

Check application status at: http://localhost:8000/health

## Project Structure

```
├── app/
│   ├── core/           # Core configuration
│   ├── database/       # Database and Redis connections
│   ├── models/         # SQLAlchemy models
│   ├── routes/         # FastAPI routes (future)
│   ├── services/       # Business logic (future)
│   └── utils/          # Utility functions (future)
├── alembic/            # Database migrations
├── tests/              # Test suite
│   ├── unit/           # Unit tests
│   └── integration/    # Integration tests
├── scripts/            # Setup and utility scripts
├── docker-compose.yml  # Docker configuration
├── Dockerfile          # Application container
└── requirements.txt    # Python dependencies
```

## Database Models

- **Sessions**: Track resume tailoring sessions
- **ResumeVersions**: Store different versions of tailored resumes
- **Skills**: Manage skill classifications and mappings
- **CostLogs**: Track AI service usage and costs
- **Templates**: Resume templates and formats

## Testing

```bash
# Run all tests
python -m pytest

# Run specific test types
python -m pytest tests/unit/      # Unit tests
python -m pytest tests/integration/  # Integration tests

# Run with coverage
python -m pytest --cov=app
```

## Development

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

### Environment Variables

Key configuration variables in `.env`:

```bash
# Database
DATABASE_URL=postgresql://username:password@localhost:5432/resume_builder
POSTGRES_USER=username
POSTGRES_PASSWORD=password
POSTGRES_DB=resume_builder

# Redis
REDIS_URL=redis://localhost:6379/0

# Application
SECRET_KEY=your-secret-key-here
DEBUG=True
```

## Architecture

The system follows a modular FastAPI architecture with:

- **FastAPI**: Modern web framework with automatic OpenAPI documentation
- **SQLAlchemy**: ORM for database interactions
- **Alembic**: Database migration management
- **PostgreSQL**: Primary database for persistent storage
- **Redis**: Caching layer for performance optimization
- **Docker**: Containerized deployment

## Next Steps

This backend infrastructure is ready for:

1. **API Endpoints**: Resume processing, job analysis, user sessions
2. **AI Integration**: OpenAI/Anthropic APIs for resume analysis and generation
3. **Authentication**: User management and session handling
4. **File Processing**: PDF/DOCX resume parsing and generation
5. **Frontend Integration**: REST API for React/Vue.js frontend

## License

This project is part of the AI-Powered Resume Tailoring System.