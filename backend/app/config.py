# Backend Configuration
# backend/app/config.py

import os
from typing import Optional
from pydantic_settings import BaseSettings
from datetime import timedelta

class Settings(BaseSettings):
    """Application configuration settings"""
    
    # API Configuration
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Restaurant Management System"
    PROJECT_DESCRIPTION: str = "Complete Restaurant & Hotel Management Platform"
    VERSION: str = "1.0.0"
    
    # Server Configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Database Configuration
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://rms_user:rms_password@localhost:5432/restaurant_management"
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_PRE_PING: bool = True
    
    # JWT Configuration
    SECRET_KEY: str = os.getenv(
        "SECRET_KEY",
        "your-secret-key-change-this-in-production"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Token Timedeltas
    ACCESS_TOKEN_EXPIRE_TIMEDELTA: timedelta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    REFRESH_TOKEN_EXPIRE_TIMEDELTA: timedelta = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    
    # Security
    BCRYPT_ROUNDS: int = 12
    CORS_ORIGINS: list = [
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:5173",
        "https://localhost",
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list = ["*"]
    CORS_ALLOW_HEADERS: list = ["*"]
    
    # WebSocket Configuration
    WEBSOCKET_MANAGER_ENABLED: bool = True
    WEBSOCKET_MESSAGE_QUEUE_SIZE: int = 100
    
    # Redis Configuration
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    REDIS_ENABLED: bool = os.getenv("REDIS_ENABLED", "False").lower() == "true"
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = "logs/app.log"
    
    # Email Configuration (for notifications)
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "noreply@restaurantms.com")
    
    # File Upload Configuration
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_IMAGE_EXTENSIONS: list = [".jpg", ".jpeg", ".png", ".gif", ".webp"]
    
    # Pagination
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    
    # PDF Generation
    PDF_FONT_PATH: str = "fonts/"
    PDF_TEMP_DIR: str = "temp/pdfs"
    
    # Business Logic
    TAX_PERCENTAGE: float = 13.0  # 13% VAT for Nepal
    INVOICE_PREFIX: str = "INV"
    ORDER_PREFIX: str = "ORD"
    
    # Session Configuration
    SESSION_COOKIE_SECURE: bool = not DEBUG
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "lax"
    
    # Audit Log Configuration
    AUDIT_LOG_ENABLED: bool = True
    AUDIT_LOG_RETENTION_DAYS: int = 365
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # Permits extra environment values without crashing

settings = Settings()

# Database URL configuration
def get_database_url() -> str:
    """Get the database URL, creating async version if needed"""
    url = settings.DATABASE_URL
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://")
    return url

# Application constants
PAGINATION = {
    "default_page": 1,
    "default_size": settings.DEFAULT_PAGE_SIZE,
    "max_size": settings.MAX_PAGE_SIZE,
}

RESPONSE_MESSAGES = {
    "SUCCESS": "Operation completed successfully",
    "CREATED": "Resource created successfully",
    "UPDATED": "Resource updated successfully",
    "DELETED": "Resource deleted successfully",
    "ERROR": "An error occurred",
    "UNAUTHORIZED": "Unauthorized access",
    "FORBIDDEN": "Access forbidden",
    "NOT_FOUND": "Resource not found",
    "CONFLICT": "Resource conflict",
    "VALIDATION_ERROR": "Validation error",
    "SERVER_ERROR": "Internal server error",
}

# Role Permissions (can be loaded from database in production)
ROLE_PERMISSIONS = {
    "super_admin": [
        "user.create", "user.edit", "user.delete", "user.view", "user.list",
        "menu.create", "menu.edit", "menu.delete", "menu.view",
        "order.create", "order.edit", "order.view", "order.delete",
        "kitchen.view", "kitchen.update_status",
        "cashier.process_payment", "cashier.view_bills",
        "inventory.view", "inventory.edit", "inventory.create_transaction",
        "reports.view", "reports.export",
        "audit.view"
    ],
    "manager": [
        "user.view", "user.list",
        "menu.view",
        "order.view",
        "kitchen.view",
        "cashier.view_bills",
        "inventory.view",
        "reports.view", "reports.export",
    ],
    "waiter": [
        "order.create", "order.edit", "order.view",
        "menu.view",
    ],
    "kitchen": [
        "kitchen.view", "kitchen.update_status",
        "order.view",
        "menu.view",
    ],
    "cashier": [
        "cashier.process_payment", "cashier.view_bills",
        "order.view",
        "menu.view",
    ],
}

# Table Status Choices
TABLE_STATUS_CHOICES = {
    "available": "Available",
    "occupied": "Occupied",
    "reserved": "Reserved",
    "cleaning": "Cleaning",
}

# Order Status Choices
ORDER_STATUS_CHOICES = {
    "pending": "Pending",
    "confirmed": "Confirmed",
    "preparing": "Preparing",
    "ready": "Ready",
    "served": "Served",
    "paid": "Paid",
    "cancelled": "Cancelled",
}

# Payment Method Choices
PAYMENT_METHOD_CHOICES = {
    "cash": "Cash",
    "card": "Card",
    "qr_payment": "QR Payment",
    "mobile_banking": "Mobile Banking",
}

# Payment Status Choices
PAYMENT_STATUS_CHOICES = {
    "pending": "Pending",
    "completed": "Completed",
    "failed": "Failed",
    "refunded": "Refunded",
}