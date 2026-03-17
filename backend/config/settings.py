"""
Configuration & Environment Settings
"""

import os
from typing import Optional

class Settings:
    """Application settings from environment variables"""
    
    # GCP
    GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID", "")
    GCP_REGION: str = os.getenv("GCP_REGION", "us-central1")
    FIRESTORE_DB_ID: str = os.getenv("FIRESTORE_DB_ID", "repair-sessions")
    GCS_BUCKET_NAME: str = os.getenv("GCS_BUCKET_NAME", "")
    
    # Gemini
    GEMINI_MODEL_ID: str = os.getenv("GEMINI_MODEL_ID", "gemini-2.0-flash")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8080
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Timeouts
    WEBSOCKET_TIMEOUT: int = 3600  # 1 hour
    GEMINI_RESPONSE_TIMEOUT: int = 30  # 30 seconds
    VAD_DETECTION_TIMEOUT: int = 10  # 10 seconds

settings = Settings()
