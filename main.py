import os
from datetime import datetime, timedelta
import logging
import boto3
from fastapi import FastAPI, HTTPException, Query, Header, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
import jwt
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Booklib Download Manager",
    description="Secure digital book download service with JWT authentication",
    version="1.0.0"
)

# --- CONFIGURATION ---
WP_SECRET_KEY = os.getenv("WP_SECRET_KEY")
if not WP_SECRET_KEY:
    raise ValueError("WP_SECRET_KEY environment variable is required")

ADMIN_API_KEY = os.getenv("ADMIN_API_KEY")
if not ADMIN_API_KEY:
    raise ValueError("ADMIN_API_KEY environment variable is required")

ALGORITHM = "HS256"

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is required")

# S3/R2 Configuration
R2_ENDPOINT_URL = os.getenv("R2_ENDPOINT_URL")
R2_ACCESS_KEY = os.getenv("R2_ACCESS_KEY")
R2_SECRET_KEY = os.getenv("R2_SECRET_KEY")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")

if not all([R2_ENDPOINT_URL, R2_ACCESS_KEY, R2_SECRET_KEY, R2_BUCKET_NAME]):
    raise ValueError("All R2 configuration variables are required")

# Initialize S3/R2 client
s3_client = boto3.client(
    's3',
    endpoint_url=R2_ENDPOINT_URL,
    aws_access_key_id=R2_ACCESS_KEY,
    aws_secret_access_key=R2_SECRET_KEY,
    region_name=os.getenv("AWS_DEFAULT_REGION", "auto")
)

# --- DATABASE CONNECTION ---
@contextmanager
def get_db_connection():
    """Context manager for database connections"""
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

# --- MODELS ---
class BookCreate(BaseModel):
    product_id: str = Field(..., description="WordPress/WooCommerce product ID or ISBN")
    file_key: str = Field(..., description="S3/R2 object key (file path)")
    title: Optional[str] = Field(None, description="Book title for reference")
    release_date: Optional[datetime] = Field(None, description="When the book becomes available for download")
    active: bool = Field(True, description="Whether the book is active")

class BookUpdate(BaseModel):
    file_key: Optional[str] = None
    title: Optional[str] = None
    release_date: Optional[datetime] = None
    active: Optional[bool] = None

class BookResponse(BaseModel):
    id: int
    product_id: str
    file_key: str
    title: Optional[str]
    release_date: Optional[datetime]
    active: bool
    created_at: datetime
    updated_at: datetime

# --- AUTHENTICATION ---
def verify_admin_api_key(x_api_key: str = Header(...)):
    """Verify admin API key for protected endpoints"""
    if x_api_key != ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return True

# --- DATABASE LAYER ---
def get_file_key_for_product(wp_product_id: str):
    """
    Retrieves the S3 object key and release information for a given WordPress product ID.
    Returns: tuple (file_key, release_date, title) or (None, None, None) if not found
    """
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT file_key, release_date, title 
                FROM digital_assets 
                WHERE product_id = %s AND active = true
                """,
                (wp_product_id,)
            )
            result = cursor.fetchone()
            if result:
                return result['file_key'], result['release_date'], result['title']
            return None, None, None

# --- ADMIN ENDPOINTS ---

@app.post("/admin/books", response_model=BookResponse, tags=["Admin"])
def register_book(book: BookCreate, _: bool = Depends(verify_admin_api_key)):
    """
    Register a new book for download.
    Requires X-API-Key header for authentication.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    INSERT INTO digital_assets (product_id, file_key, title, release_date, active)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (book.product_id, book.file_key, book.title, book.release_date, book.active)
                )
                result = cursor.fetchone()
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
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("SELECT * FROM digital_assets ORDER BY created_at DESC")
                results = cursor.fetchall()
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
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    "SELECT * FROM digital_assets WHERE product_id = %s",
                    (product_id,)
                )
                result = cursor.fetchone()
                if not result:
                    raise HTTPException(status_code=404, detail="Book not found")
                return BookResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error retrieving book")

@app.put("/admin/books/{product_id}", response_model=BookResponse, tags=["Admin"])
def update_book(product_id: str, book_update: BookUpdate, _: bool = Depends(verify_admin_api_key)):
    """
    Update a book's information.
    Requires X-API-Key header for authentication.
    """
    try:
        # Build dynamic update query
        update_fields = []
        update_values = []
        
        if book_update.file_key is not None:
            update_fields.append("file_key = %s")
            update_values.append(book_update.file_key)
        if book_update.title is not None:
            update_fields.append("title = %s")
            update_values.append(book_update.title)
        if book_update.release_date is not None:
            update_fields.append("release_date = %s")
            update_values.append(book_update.release_date)
        if book_update.active is not None:
            update_fields.append("active = %s")
            update_values.append(book_update.active)
        
        if not update_fields:
            raise HTTPException(status_code=400, detail="No fields to update")
        
        update_values.append(product_id)
        
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                query = f"""
                    UPDATE digital_assets 
                    SET {', '.join(update_fields)}
                    WHERE product_id = %s
                    RETURNING *
                """
                cursor.execute(query, update_values)
                result = cursor.fetchone()
                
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
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE digital_assets SET active = false WHERE product_id = %s RETURNING product_id",
                    (product_id,)
                )
                result = cursor.fetchone()
                
                if not result:
                    raise HTTPException(status_code=404, detail="Book not found")
                
                logger.info(f"Deleted book: {product_id}")
                return {"message": "Book deleted successfully", "product_id": product_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting book: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error deleting book")
# --- ENDPOINTS ---

@app.get("/health")
def health_check():
    """Health check endpoint for monitoring and load balancers"""
    return {
        "status": "ok",
        "service": "booklib-download-manager",
        "version": "1.0.0"
    }

@app.get("/secure-download")
def generate_download_link(token: str = Query(..., description="JWT Token from WordPress")):
    """
    Generates a time-limited presigned URL for secure file downloads.
    
    Requires a valid JWT token containing:
    - sub: User ID
    - pid: Product ID
    """
    try:
        # 1. Validate JWT token signature
        payload = jwt.decode(token, WP_SECRET_KEY, algorithms=[ALGORITHM])
        
        user_id = payload.get("sub")
        product_id = payload.get("pid")
        
        if not product_id:
            logger.warning(f"Invalid token: missing product_id for user {user_id}")
            raise HTTPException(status_code=400, detail="Invalid token: missing product_id")

        # 2. Retrieve file from database with release date check
        file_key, release_date, title = get_file_key_for_product(product_id)
        
        if not file_key:
            logger.warning(f"File not found for product {product_id} (user: {user_id})")
            raise HTTPException(status_code=404, detail="File not found for this product")

        # 3. Check if the book is released (available for download)
        if release_date:
            now = datetime.utcnow()
            if release_date > now:
                time_until_release = release_date - now
                days_remaining = time_until_release.days
                
                if days_remaining == 0:
                    hours_remaining = time_until_release.seconds // 3600
                    message = f"This book is not yet available. It will be released in {hours_remaining} hours."
                elif days_remaining == 1:
                    message = "This book is not yet available. It will be released tomorrow."
                else:
                    release_date_str = release_date.strftime("%B %d, %Y")
                    message = f"This book is not yet available. It will be released on {release_date_str} ({days_remaining} days)."
                
                logger.info(f"Pre-order access denied for product {product_id} (user: {user_id}), release: {release_date}")
                
                # Return a JSON response with pre-order info
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": "not_yet_released",
                        "message": message,
                        "release_date": release_date.isoformat(),
                        "title": title
                    }
                )

        # 4. Generate presigned URL (valid for 1 hour)
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={'Bucket': R2_BUCKET_NAME, 'Key': file_key},
            ExpiresIn=3600
        )

        logger.info(f"Generated download URL for product {product_id} (user: {user_id})")
        
        return {
            "download_url": presigned_url,
            "expires_in": "1 hour",
            "file": file_key
        }

    except jwt.ExpiredSignatureError:
        logger.warning("Expired token received")
        raise HTTPException(status_code=401, detail="Download link has expired. Please return to your account.")
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {str(e)}")
        raise HTTPException(status_code=401, detail="Invalid token")
    except Exception as e:
        logger.error(f"Error processing download request: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error processing download request")