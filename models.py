"""Pydantic models for API requests and responses."""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class BookCreate(BaseModel):
    """Model for creating a new book."""
    product_id: str = Field(..., description="WordPress/WooCommerce product ID or ISBN")
    file_key: str = Field(..., description="S3/R2 object key (file path)")
    title: Optional[str] = Field(None, description="Book title for reference")
    release_date: Optional[datetime] = Field(None, description="When the book becomes available for download")
    active: bool = Field(True, description="Whether the book is active")


class BookUpdate(BaseModel):
    """Model for updating book fields."""
    file_key: Optional[str] = None
    title: Optional[str] = None
    release_date: Optional[datetime] = None
    active: Optional[bool] = None


class BookResponse(BaseModel):
    """Model for book API responses."""
    id: int
    product_id: str
    file_key: str
    title: Optional[str]
    release_date: Optional[datetime]
    active: bool
    created_at: datetime
    updated_at: datetime


class DownloadResponse(BaseModel):
    """Model for download URL response."""
    download_url: str
    expires_in: str
    file: str


class PreOrderResponse(BaseModel):
    """Model for pre-order error response."""
    error: str
    message: str
    release_date: str
    title: Optional[str]


class ErrorResponse(BaseModel):
    """Model for error responses."""
    detail: str
