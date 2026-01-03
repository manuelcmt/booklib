"""Business logic for book download management."""
from datetime import datetime, timedelta
from typing import Optional, Tuple
import boto3

from config import config
from database import BookRepository


class PreOrderException(Exception):
    """Exception raised when attempting to download an unreleased book."""
    
    def __init__(self, message: str, release_date: datetime, title: Optional[str] = None):
        self.message = message
        self.release_date = release_date
        self.title = title
        super().__init__(message)


class BookNotFoundError(Exception):
    """Exception raised when a book is not found."""
    pass


class BookService:
    """Service layer for book business logic."""
    
    def __init__(self):
        self.repository = BookRepository()
        self.s3_client = boto3.client(
            's3',
            endpoint_url=config.r2_endpoint_url,
            aws_access_key_id=config.r2_access_key,
            aws_secret_access_key=config.r2_secret_key,
            region_name=config.aws_default_region
        )
    
    async def upload_file(self, file, file_key: str) -> None:
        """
        Upload a file to S3/R2.
        
        Args:
            file: UploadFile object from FastAPI
            file_key: The S3 object key (file path)
        """
        # Read file content
        content = await file.read()
        
        # Upload to S3
        self.s3_client.put_object(
            Bucket=config.r2_bucket_name,
            Key=file_key,
            Body=content,
            ContentType=file.content_type or 'application/octet-stream'
        )
    
    def generate_download_url(self, product_id: str, user_id: str) -> Tuple[str, str]:
        """
        Generate a presigned download URL for a book.
        
        Args:
            product_id: The product/ISBN identifier
            user_id: The requesting user's ID
            
        Returns:
            Tuple of (presigned_url, file_key)
            
        Raises:
            BookNotFoundError: If book is not found
            PreOrderException: If book is not yet released
        """
        book = self.repository.get_by_product_id(product_id)
        
        if not book:
            raise BookNotFoundError(f"Book not found for product {product_id}")
        
        # Check release date
        release_date = book.get('release_date')
        if release_date and self._is_not_yet_released(release_date):
            message = self._build_preorder_message(release_date)
            raise PreOrderException(message, release_date, book.get('title'))
        
        # Generate presigned URL
        file_key = book['file_key']
        presigned_url = self.s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': config.r2_bucket_name, 'Key': file_key},
            ExpiresIn=config.presigned_url_expiry_seconds
        )
        
        # Replace internal endpoint with public endpoint if configured
        # This is necessary for Docker environments where the internal hostname
        # (e.g., 'localstack') is not accessible from outside the Docker network
        if config.r2_public_endpoint_url and config.r2_endpoint_url in presigned_url:
            presigned_url = presigned_url.replace(
                config.r2_endpoint_url,
                config.r2_public_endpoint_url
            )
        
        return presigned_url, file_key
    
    @staticmethod
    def _is_not_yet_released(release_date: datetime) -> bool:
        """Check if a book's release date is in the future."""
        return release_date > datetime.utcnow()
    
    @staticmethod
    def _build_preorder_message(release_date: datetime) -> str:
        """
        Build a user-friendly message for pre-order books.
        
        Args:
            release_date: The book's release date
            
        Returns:
            Formatted message string
        """
        time_until_release = release_date - datetime.utcnow()
        days_remaining = time_until_release.days
        
        if days_remaining == 0:
            hours_remaining = time_until_release.seconds // 3600
            return f"This book is not yet available. It will be released in {hours_remaining} hours."
        elif days_remaining == 1:
            return "This book is not yet available. It will be released tomorrow."
        else:
            release_date_str = release_date.strftime("%B %d, %Y")
            return f"This book is not yet available. It will be released on {release_date_str} ({days_remaining} days)."
