import os
from datetime import datetime, timedelta
import logging
import boto3
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
import jwt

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

ALGORITHM = "HS256"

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

# --- DATABASE LAYER ---
# TODO: Replace with actual database queries
def get_file_key_for_product(wp_product_id: str):
    """
    Retrieves the S3 object key for a given WordPress product ID.
    
    In production, this should query your database table (e.g., digital_assets)
    to map product IDs to their corresponding file paths in S3.
    
    Example implementation with database:
    
    import psycopg2  # or your preferred database library
    
    conn = psycopg2.connect(os.getenv('DATABASE_URL'))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT file_key FROM digital_assets WHERE product_id = %s AND active = true",
        (wp_product_id,)
    )
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result[0] if result else None
    """
    # MOCK DATA - Replace with database query
    mock_db = {
        "978-1-961788-38-1": "TheAbandonedReincarnationSageVol02.epub"
    }
    return mock_db.get(wp_product_id)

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

        # 2. Retrieve file from database
        file_key = get_file_key_for_product(product_id)
        
        if not file_key:
            logger.warning(f"File not found for product {product_id} (user: {user_id})")
            raise HTTPException(status_code=404, detail="File not found for this product")

        # 3. Generate presigned URL (valid for 1 hour)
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