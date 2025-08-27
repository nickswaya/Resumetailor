from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Application
    SECRET_KEY: str = "your-secret-key-change-in-production"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Resume Builder API"
    
    # Database
    DATABASE_URL: str = "postgresql://username:password@localhost:5432/resume_builder"
    POSTGRES_USER: str = "username"
    POSTGRES_PASSWORD: str = "password"
    POSTGRES_DB: str = "resume_builder"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    
    # AI Services (optional for initial setup)
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    GOOGLE_API_KEY: Optional[str] = None
    XAI_API_KEY: Optional[str] = None
    API_LAYER_KEY: Optional[str] = None
    
    # Email (for future implementation)
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: Optional[int] = None
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    
    # Security
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Testing
    TESTING: bool = False
    
    model_config = {"env_file": ".env", "case_sensitive": True}


settings = Settings()