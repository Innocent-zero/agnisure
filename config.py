"""
AgriInsure Configuration
Central configuration management for the platform
"""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    APP_NAME: str = "AgriInsure"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # API Configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api"
    
    # Security
    SECRET_KEY: str = "your-secret-key-here-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ALGORITHM: str = "HS256"
    
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/agrinsure"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    
    # Redis (for caching)
    REDIS_URL: Optional[str] = "redis://localhost:6379/0"
    CACHE_EXPIRE_SECONDS: int = 3600  # 1 hour
    
    # API Keys - Satellite Imagery
    SENTINEL_HUB_CLIENT_ID: Optional[str] = None
    SENTINEL_HUB_CLIENT_SECRET: Optional[str] = None
    SENTINEL_HUB_INSTANCE_ID: Optional[str] = None
    
    # API Keys - Weather
    OPENWEATHER_API_KEY: Optional[str] = None
    WEATHERAPI_KEY: Optional[str] = None
    
    # API Keys - Google Earth Engine
    GOOGLE_EARTH_ENGINE_PROJECT: Optional[str] = None
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    
    # AWS Configuration
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION: str = "ap-south-1"  # Mumbai
    AWS_S3_BUCKET: str = "agrinsure-data"
    
    # Directory Paths
    BASE_DIR: Path = Path(__file__).parent
    MODEL_DIR: Path = BASE_DIR / "models"
    DATA_DIR: Path = BASE_DIR / "data"
    REPORTS_DIR: Path = BASE_DIR / "reports"
    LOGS_DIR: Path = BASE_DIR / "logs"
    STATIC_DIR: Path = BASE_DIR / "static"
    
    # Model Configuration
    REGIONAL_RISK_MODEL_PATH: str = "models/regional_risk_model.pkl"
    FARM_LEVEL_MODEL_PATH: str = "models/farm_level_model.pkl"
    FRAUD_DETECTION_MODEL_PATH: str = "models/fraud_detection_model.pkl"
    
    # Data Collection Settings
    SATELLITE_DATA_DAYS: int = 365  # Historical data period
    WEATHER_DATA_DAYS: int = 90
    NDVI_THRESHOLD_HEALTHY: float = 0.6
    NDVI_THRESHOLD_AT_RISK: float = 0.3
    
    # Business Logic
    BASE_PREMIUM: float = 5000.0  # Base premium in INR
    FARM_SCORE_THRESHOLD_HIGH: float = 70.0
    FARM_SCORE_THRESHOLD_MEDIUM: float = 60.0
    DISCOUNT_HIGH: float = 15.0  # Percentage
    DISCOUNT_MEDIUM: float = 10.0
    CREDIT_SCORE_THRESHOLD: float = 55.0
    FRAUD_PROBABILITY_THRESHOLD: float = 0.4
    
    # Regional Weights
    REGIONAL_WEIGHT: float = 0.4
    FARM_WEIGHT: float = 0.6
    
    # Risk Factor Weights
    DROUGHT_WEIGHT: float = 0.3
    FLOOD_WEIGHT: float = 0.2
    PEST_WEIGHT: float = 0.2
    RAINFALL_WEIGHT: float = 0.15
    NDVI_WEIGHT: float = 0.15
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_PER_HOUR: int = 1000
    
    # Pagination
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    
    # CORS
    CORS_ORIGINS: list = [
        "http://localhost:3000",
        "http://localhost:8000",
        "https://agrinsure.io",
        "*"  # Remove in production
    ]
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


class ModelConfig:
    """ML Model hyperparameters"""
    
    # Regional Risk Model
    REGIONAL_MODEL_PARAMS = {
        'n_estimators': 200,
        'max_depth': 5,
        'learning_rate': 0.1,
        'random_state': 42
    }
    
    # Farm Level Model
    FARM_MODEL_PARAMS = {
        'n_estimators': 150,
        'max_depth': 10,
        'min_samples_split': 5,
        'random_state': 42
    }
    
    # Fraud Detection Model
    FRAUD_MODEL_PARAMS = {
        'contamination': 0.1,
        'random_state': 42
    }
    
    # Training Configuration
    TEST_SIZE: float = 0.2
    VALIDATION_SIZE: float = 0.1
    CROSS_VALIDATION_FOLDS: int = 5
    
    # Feature Engineering
    FEATURE_SELECTION_THRESHOLD: float = 0.01
    FEATURE_SCALING_METHOD: str = "standard"  # standard, minmax, robust


class DataSourceConfig:
    """Data source endpoints and configurations"""
    
    # Sentinel Hub
    SENTINEL_HUB_BASE_URL = "https://services.sentinel-hub.com"
    SENTINEL_HUB_API_VERSION = "v1"
    
    # OpenWeatherMap
    OPENWEATHER_BASE_URL = "http://api.openweathermap.org/data/2.5"
    OPENWEATHER_HISTORICAL_URL = "http://history.openweathermap.org/data/2.5"
    
    # SoilGrids
    SOILGRIDS_BASE_URL = "https://rest.isric.org/soilgrids/v2.0"
    
    # NASA
    NASA_EARTHDATA_URL = "https://earthdata.nasa.gov"
    NASA_SMAP_URL = "https://smap.jpl.nasa.gov"
    
    # Copernicus
    COPERNICUS_BASE_URL = "https://cds.climate.copernicus.eu/api/v2"
    
    # Default timeout for API calls (seconds)
    API_TIMEOUT: int = 30
    MAX_RETRIES: int = 3
    RETRY_DELAY: int = 5  # seconds


class CropDatabase:
    """Crop-specific information database"""
    
    CROPS = {
        'wheat': {
            'name': 'Wheat',
            'season': 'Rabi (Winter)',
            'typical_yield': 3000,  # kg/hectare
            'water_requirement': 450,  # mm
            'growth_duration': 120,  # days
            'optimal_temperature': (15, 25),  # °C
            'critical_growth_stages': ['tillering', 'flowering', 'grain_filling']
        },
        'rice': {
            'name': 'Rice',
            'season': 'Kharif (Monsoon)',
            'typical_yield': 4000,
            'water_requirement': 1200,
            'growth_duration': 150,
            'optimal_temperature': (20, 35),
            'critical_growth_stages': ['transplanting', 'tillering', 'panicle', 'flowering']
        },
        'cotton': {
            'name': 'Cotton',
            'season': 'Kharif (Monsoon)',
            'typical_yield': 2500,
            'water_requirement': 700,
            'growth_duration': 180,
            'optimal_temperature': (21, 30),
            'critical_growth_stages': ['germination', 'flowering', 'boll_formation']
        },
        'sugarcane': {
            'name': 'Sugarcane',
            'season': 'Year-round',
            'typical_yield': 70000,
            'water_requirement': 1500,
            'growth_duration': 365,
            'optimal_temperature': (20, 30),
            'critical_growth_stages': ['germination', 'tillering', 'grand_growth', 'maturity']
        },
        'maize': {
            'name': 'Maize',
            'season': 'Kharif (Monsoon)',
            'typical_yield': 3500,
            'water_requirement': 600,
            'growth_duration': 110,
            'optimal_temperature': (20, 30),
            'critical_growth_stages': ['germination', 'tasseling', 'silking', 'grain_filling']
        },
        'soybean': {
            'name': 'Soybean',
            'season': 'Kharif (Monsoon)',
            'typical_yield': 2000,
            'water_requirement': 500,
            'growth_duration': 100,
            'optimal_temperature': (20, 30),
            'critical_growth_stages': ['germination', 'flowering', 'pod_formation']
        }
    }


class RegionConfig:
    """Regional configuration for India"""
    
    REGIONS = {
        'north': {
            'states': ['Punjab', 'Haryana', 'Uttar Pradesh', 'Delhi'],
            'major_crops': ['wheat', 'rice', 'sugarcane'],
            'rainfall_range': (500, 1200),  # mm annually
            'temperature_range': (5, 45)  # °C
        },
        'south': {
            'states': ['Tamil Nadu', 'Karnataka', 'Andhra Pradesh', 'Kerala'],
            'major_crops': ['rice', 'cotton', 'sugarcane'],
            'rainfall_range': (800, 2500),
            'temperature_range': (15, 40)
        },
        'west': {
            'states': ['Maharashtra', 'Gujarat', 'Rajasthan'],
            'major_crops': ['cotton', 'wheat', 'sugarcane'],
            'rainfall_range': (400, 1500),
            'temperature_range': (10, 45)
        },
        'east': {
            'states': ['West Bengal', 'Bihar', 'Odisha'],
            'major_crops': ['rice', 'wheat', 'maize'],
            'rainfall_range': (1200, 2500),
            'temperature_range': (10, 40)
        },
        'central': {
            'states': ['Madhya Pradesh', 'Chhattisgarh'],
            'major_crops': ['wheat', 'rice', 'soybean'],
            'rainfall_range': (800, 1500),
            'temperature_range': (10, 42)
        }
    }


def setup_directories():
    """Create necessary directories if they don't exist"""
    settings = get_settings()
    
    directories = [
        settings.MODEL_DIR,
        settings.DATA_DIR,
        settings.REPORTS_DIR,
        settings.LOGS_DIR,
        settings.STATIC_DIR
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
    
    print("✓ Directories created successfully")


def validate_configuration():
    """Validate configuration settings"""
    settings = get_settings()
    
    issues = []
    
    # Check critical API keys
    if not settings.SENTINEL_HUB_CLIENT_ID and settings.DEBUG is False:
        issues.append("⚠ Sentinel Hub credentials not configured")
    
    if not settings.OPENWEATHER_API_KEY and settings.DEBUG is False:
        issues.append("⚠ OpenWeather API key not configured")
    
    # Check model files exist
    model_files = [
        settings.REGIONAL_RISK_MODEL_PATH,
        settings.FARM_LEVEL_MODEL_PATH,
        settings.FRAUD_DETECTION_MODEL_PATH
    ]
    
    for model_file in model_files:
        if not os.path.exists(model_file):
            issues.append(f"⚠ Model file not found: {model_file}")
    
    if issues:
        print("\n".join(issues))
        if not settings.DEBUG:
            raise RuntimeError("Configuration validation failed")
    else:
        print("✓ Configuration validated successfully")


if __name__ == "__main__":
    # Setup and validate configuration
    setup_directories()
    validate_configuration()
    
    # Print configuration summary
    settings = get_settings()
    print("\n" + "="*60)
    print("AgriInsure Configuration Summary")
    print("="*60)
    print(f"App Name: {settings.APP_NAME} v{settings.APP_VERSION}")
    print(f"Debug Mode: {settings.DEBUG}")
    print(f"API Host: {settings.API_HOST}:{settings.API_PORT}")
    print(f"Model Directory: {settings.MODEL_DIR}")
    print(f"Data Directory: {settings.DATA_DIR}")
    print("="*60)