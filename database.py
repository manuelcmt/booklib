"""Database access layer."""
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
from datetime import datetime

from config import config


@contextmanager
def get_db_connection():
    """Context manager for database connections."""
    conn = psycopg2.connect(config.database_url)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


class BookRepository:
    """Repository for book data access operations."""
    
    @staticmethod
    def get_by_product_id(product_id: str) -> Optional[Dict[str, Any]]:
        """
        Get book information by product ID.
        
        Args:
            product_id: The product/ISBN identifier
            
        Returns:
            Book data dictionary or None if not found
        """
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT file_key, release_date, title 
                    FROM digital_assets 
                    WHERE product_id = %s AND active = true
                    """,
                    (product_id,)
                )
                result = cursor.fetchone()
                return dict(result) if result else None
    
    @staticmethod
    def create(product_id: str, file_key: str, title: Optional[str] = None, 
               release_date: Optional[datetime] = None, active: bool = True) -> Dict[str, Any]:
        """Create a new book record."""
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    INSERT INTO digital_assets (product_id, file_key, title, release_date, active)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (product_id, file_key, title, release_date, active)
                )
                return dict(cursor.fetchone())
    
    @staticmethod
    def list_all() -> List[Dict[str, Any]]:
        """List all books ordered by creation date."""
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("SELECT * FROM digital_assets ORDER BY created_at DESC")
                return [dict(row) for row in cursor.fetchall()]
    
    @staticmethod
    def get_full_by_product_id(product_id: str) -> Optional[Dict[str, Any]]:
        """Get full book record by product ID."""
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    "SELECT * FROM digital_assets WHERE product_id = %s",
                    (product_id,)
                )
                result = cursor.fetchone()
                return dict(result) if result else None
    
    @staticmethod
    def update(product_id: str, **fields) -> Optional[Dict[str, Any]]:
        """
        Update book fields.
        
        Args:
            product_id: The product identifier
            **fields: Fields to update (file_key, title, release_date, active)
            
        Returns:
            Updated book data or None if not found
        """
        # Filter out None values
        update_data = {k: v for k, v in fields.items() if v is not None}
        
        if not update_data:
            return None
        
        update_fields = [f"{field} = %s" for field in update_data.keys()]
        update_values = list(update_data.values())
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
                return dict(result) if result else None
    
    @staticmethod
    def soft_delete(product_id: str) -> bool:
        """
        Soft delete a book by setting active=false.
        
        Returns:
            True if book was deleted, False if not found
        """
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE digital_assets SET active = false WHERE product_id = %s RETURNING product_id",
                    (product_id,)
                )
                return cursor.fetchone() is not None
