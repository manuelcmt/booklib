"""Application configuration management."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Application configuration."""
    
    # JWT Configuration
    wp_secret_key: str
    
    # Admin Configuration
    admin_api_key: str
    
    # Database Configuration
    database_url: str
    
    # S3/R2 Configuration
    r2_endpoint_url: str
    r2_access_key: str
    r2_secret_key: str
    r2_bucket_name: str
    
    # Optional fields with defaults must come after required fields
    jwt_algorithm: str = "HS256"
    aws_default_region: str = "auto"
    presigned_url_expiry_seconds: int = 3600  # 1 hour
    r2_public_endpoint_url: str = None  # Optional: Public-facing endpoint for presigned URLs
    
    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        required_vars = {
            "WP_SECRET_KEY": "WP_SECRET_KEY environment variable is required",
            "ADMIN_API_KEY": "ADMIN_API_KEY environment variable is required",
            "DATABASE_URL": "DATABASE_URL environment variable is required",
            "R2_ENDPOINT_URL": "R2_ENDPOINT_URL environment variable is required",
            "R2_ACCESS_KEY": "R2_ACCESS_KEY environment variable is required",
            "R2_SECRET_KEY": "R2_SECRET_KEY environment variable is required",
            "R2_BUCKET_NAME": "R2_BUCKET_NAME environment variable is required",
        }
        
        # Validate required environment variables
        for var, error_msg in required_vars.items():
            if not os.getenv(var):
                raise ValueError(error_msg)
        
        return cls(
            wp_secret_key=os.getenv("WP_SECRET_KEY"),
            admin_api_key=os.getenv("ADMIN_API_KEY"),
            database_url=os.getenv("DATABASE_URL"),
            r2_endpoint_url=os.getenv("R2_ENDPOINT_URL"),
            r2_access_key=os.getenv("R2_ACCESS_KEY"),
            r2_secret_key=os.getenv("R2_SECRET_KEY"),
            r2_bucket_name=os.getenv("R2_BUCKET_NAME"),
            aws_default_region=os.getenv("AWS_DEFAULT_REGION", "auto"),
            r2_public_endpoint_url=os.getenv("R2_PUBLIC_ENDPOINT_URL"),
        )


# Global configuration instance
config = Config.from_env()
