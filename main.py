"""Main FastAPI application."""
import logging
from typing import List, Optional

import jwt
from fastapi import FastAPI, HTTPException, Query, Header, Depends, UploadFile, File, Form
from fastapi.responses import JSONResponse
import psycopg2

from config import config
from database import BookRepository
from models import (
    BookCreate, BookUpdate, BookResponse, 
    DownloadResponse, PreOrderResponse
)
from services import BookService, PreOrderException, BookNotFoundError


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Booklib Download Manager",
    description="Secure digital book download service with JWT authentication",
    version="1.0.0"
)

# Initialize services
book_service = BookService()
book_repository = BookRepository()


# --- AUTHENTICATION ---

def verify_admin_api_key(x_api_key: str = Header(...)) -> bool:
    """Verify admin API key for protected endpoints."""
    if x_api_key != config.admin_api_key:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return True


def decode_jwt_token(token: str) -> dict:
    """
    Decode and validate JWT token.
    
    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
        return jwt.decode(token, config.wp_secret_key, algorithms=[config.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        logger.warning("Expired token received")
        raise HTTPException(
            status_code=401, 
            detail="Download link has expired. Please return to your account."
        )
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {str(e)}")
        raise HTTPException(status_code=401, detail="Invalid token")


# --- PUBLIC ENDPOINTS ---

@app.get("/health")
def health_check():
    """Health check endpoint for monitoring and load balancers."""
    return {
        "status": "ok",
        "service": "booklib-download-manager",
        "version": "1.0.0"
    }


@app.get("/secure-download", response_model=DownloadResponse)
def generate_download_link(token: str = Query(..., description="JWT Token from WordPress")):
    """
    Generate a time-limited presigned URL for secure file downloads.
    
    Requires a valid JWT token containing:
    - sub: User ID
    - pid: Product ID
    """
    try:
        payload = decode_jwt_token(token)
        
        user_id = payload.get("sub")
        product_id = payload.get("pid")
        
        if not product_id:
            logger.warning(f"Invalid token: missing product_id for user {user_id}")
            raise HTTPException(status_code=400, detail="Invalid token: missing product_id")
        
        # Generate download URL
        presigned_url, file_key = book_service.generate_download_url(product_id, user_id)
        
        logger.info(f"Generated download URL for product {product_id} (user: {user_id})")
        
        return DownloadResponse(
            download_url=presigned_url,
            expires_in="1 hour",
            file=file_key
        )
    
    except BookNotFoundError:
        logger.warning(f"File not found for product {product_id} (user: {user_id})")
        raise HTTPException(status_code=404, detail="File not found for this product")
    
    except PreOrderException as e:
        logger.info(f"Pre-order access denied for product {product_id} (user: {user_id}), release: {e.release_date}")
        return JSONResponse(
            status_code=403,
            content=PreOrderResponse(
                error="not_yet_released",
                message=e.message,
                release_date=e.release_date.isoformat(),
                title=e.title
            ).dict()
        )
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error processing download request: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error processing download request")


# --- ADMIN ENDPOINTS ---

@app.post("/admin/upload", response_model=BookResponse, tags=["Admin"])
async def upload_book(
    file: UploadFile = File(..., description="Book file to upload"),
    product_id: str = Form(..., description="Product/ISBN identifier"),
    title: Optional[str] = Form(None, description="Book title"),
    release_date: Optional[str] = Form(None, description="Release date (ISO format)"),
    active: bool = Form(True, description="Whether the book is active"),
    _: bool = Depends(verify_admin_api_key)
):
    """
    Upload a book file and register it in one step.
    
    This endpoint handles both:
    1. Uploading the file to S3/R2
    2. Registering the book in the database
    
    Requires X-API-Key header for authentication.
    """
    try:
        # Generate file key from filename
        file_key = file.filename
        
        # Upload file to S3
        logger.info(f"Uploading file {file_key} to S3...")
        await book_service.upload_file(file, file_key)
        
        # Parse release_date if provided
        parsed_release_date = None
        if release_date:
            from datetime import datetime
            parsed_release_date = datetime.fromisoformat(release_date.replace('Z', '+00:00'))
        
        # Register in database
        result = book_repository.create(
            product_id=product_id,
            file_key=file_key,
            title=title or file.filename,
            release_date=parsed_release_date,
            active=active
        )
        
        logger.info(f"Successfully uploaded and registered book: {product_id}")
        return BookResponse(**result)
    
    except psycopg2.IntegrityError:
        raise HTTPException(status_code=400, detail="Book with this product_id already exists")
    
    except Exception as e:
        logger.error(f"Error uploading book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error uploading book: {str(e)}")


@app.post("/admin/books", response_model=BookResponse, tags=["Admin"])
def register_book(book: BookCreate, _: bool = Depends(verify_admin_api_key)):
    """
    Register a new book for download.
    
    Requires X-API-Key header for authentication.
    """
    try:
        result = book_repository.create(
            product_id=book.product_id,
            file_key=book.file_key,
            title=book.title,
            release_date=book.release_date,
            active=book.active
        )
        logger.info(f"Registered new book: {book.product_id}")
        return BookResponse(**result)
    
    except psycopg2.IntegrityError:
        raise HTTPException(status_code=400, detail="Book with this product_id already exists")
    
    except Exception as e:
        logger.error(f"Error registering book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error registering book")


@app.get("/admin/books", response_model=List[BookResponse], tags=["Admin"])
def list_books(_: bool = Depends(verify_admin_api_key)):
    """
    List all registered books.
    
    Requires X-API-Key header for authentication.
    """
    try:
        results = book_repository.list_all()
        return [BookResponse(**row) for row in results]
    
    except Exception as e:
        logger.error(f"Error listing books: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error listing books")


@app.get("/admin/books/{product_id}", response_model=BookResponse, tags=["Admin"])
def get_book(product_id: str, _: bool = Depends(verify_admin_api_key)):
    """
    Get a specific book by product_id.
    
    Requires X-API-Key header for authentication.
    """
    try:
        result = book_repository.get_full_by_product_id(product_id)
        
        if not result:
            raise HTTPException(status_code=404, detail="Book not found")
        
        return BookResponse(**result)
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error retrieving book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error retrieving book")


@app.put("/admin/books/{product_id}", response_model=BookResponse, tags=["Admin"])
def update_book(
    product_id: str, 
    book_update: BookUpdate, 
    _: bool = Depends(verify_admin_api_key)
):
    """
    Update a book's information.
    
    Requires X-API-Key header for authentication.
    """
    try:
        result = book_repository.update(
            product_id=product_id,
            file_key=book_update.file_key,
            title=book_update.title,
            release_date=book_update.release_date,
            active=book_update.active
        )
        
        if result is None and not any([
            book_update.file_key, book_update.title, 
            book_update.release_date is not None, book_update.active is not None
        ]):
            raise HTTPException(status_code=400, detail="No fields to update")
        
        if not result:
            raise HTTPException(status_code=404, detail="Book not found")
        
        logger.info(f"Updated book: {product_id}")
        return BookResponse(**result)
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error updating book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error updating book")


@app.delete("/admin/books/{product_id}", tags=["Admin"])
def delete_book(product_id: str, _: bool = Depends(verify_admin_api_key)):
    """
    Soft delete a book (sets active=false).
    
    Requires X-API-Key header for authentication.
    """
    try:
        deleted = book_repository.soft_delete(product_id)
        
        if not deleted:
            raise HTTPException(status_code=404, detail="Book not found")
        
        logger.info(f"Deleted book: {product_id}")
        return {"message": "Book deleted successfully", "product_id": product_id}
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error deleting book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error deleting book")
