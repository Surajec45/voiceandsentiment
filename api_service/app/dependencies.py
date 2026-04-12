from celery import Celery
from sqlalchemy.ext.asyncio import AsyncEngine
from app.config import settings, Settings
from app.celery_app import celery_app
from app.db.session import engine as sqlalchemy_engine
from app.notifications.notifications import notification_manager, user_notification_manager, SSENotificationManager, BatchingSSEManager

def get_settings() -> Settings:
    """Dependency provider for global settings."""
    return settings

def get_celery_app() -> Celery:
    """Dependency provider for the Celery application instance."""
    return celery_app

def get_notification_manager() -> SSENotificationManager:
    """Dependency provider for the single job SSE notification manager."""
    return notification_manager

def get_user_notification_manager() -> BatchingSSEManager:
    """Dependency provider for the user-scoped batching SSE manager."""
    return user_notification_manager

def get_engine() -> AsyncEngine:
    """Dependency provider for the SQLAlchemy engine."""
    return sqlalchemy_engine
