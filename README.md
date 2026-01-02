# Booklib Download Manager

Secure digital book download service with JWT authentication and S3/R2 storage integration.

## Architecture

- **FastAPI**: REST API for secure download link generation
- **JWT Authentication**: Shared secret key with WordPress
- **S3/R2 Storage**: Presigned URLs for direct file downloads
- **Docker**: Containerized deployment

## Development Setup

### Prerequisites
- Docker & Docker Compose
- Python 3.11+

### Local Development with LocalStack

1. **Start the services:**
   ```bash
   docker compose up -d
   ```

2. **Initialize LocalStack (first time only):**
   ```bash
   docker cp init-localstack.sh booklib_localstack:/tmp/init-localstack.sh
   docker exec booklib_localstack bash /tmp/init-localstack.sh
   ```

3. **Test the API:**
   ```bash
   python3 test_download.py
   ```

4. **API will be available at:**
   - API: http://localhost:8000
   - LocalStack S3: http://localhost:4566

### Environment Variables

**Development (docker-compose.yml):**
- Uses hardcoded test values
- LocalStack for S3 simulation
- PostgreSQL with sample data

**Production (.env file required):**
```env
WP_SECRET_KEY=your_wordpress_shared_secret
R2_ENDPOINT_URL=https://your-account-id.r2.cloudflarestorage.com
R2_ACCESS_KEY=your_r2_access_key
R2_SECRET_KEY=your_r2_secret_key
R2_BUCKET_NAME=your-bucket-name
DATABASE_URL=postgresql://user:password@host:5432/booklib
ADMIN_API_KEY=your_secure_admin_api_key
```

## Production Deployment

1. **Create .env file** with production credentials

2. **Use production compose file:**
   ```bash
   docker compose -f docker-compose.prod.yml up -d
   ```

3. **Run database migrations:**
   ```bash
   docker exec booklib_postgres psql -U booklib -d booklib -f /path/to/init-db.sql
   ```

## API Endpoints

### Public Endpoints

#### `GET /health`
Health check endpoint

**Response:**
```json
{
  "status": "ok",
  "service": "booklib-download-manager",
  "version": "1.0.0"
}
```

#### `GET /secure-download?token={jwt_token}`
Generate presigned download URL

**Parameters:**
- `token`: JWT token from WordPress containing:
  - `sub`: User ID
  - `pid`: Product ID

**Response:**
```json
{
  "download_url": "https://...",
  "expires_in": "1 hour",
  "file": "filename.epub"
}
```

**Error Codes:**
- `400`: Invalid token (missing required fields)
- `401`: Expired or invalid token
- `403`: Book not yet released (pre-order)
- `404`: File not found
- `500`: Server error

**Pre-order Response (403):**
```json
{
  "error": "not_yet_released",
  "message": "This book is not yet available. It will be released on January 15, 2026 (14 days).",
  "release_date": "2026-01-15T00:00:00",
  "title": "My New Book"
}
```

### Admin Endpoints

All admin endpoints require `X-API-Key` header with a valid admin API key.

#### `POST /admin/books`
Register a new book

**Headers:**
```
X-API-Key: your_admin_api_key
```

**Request Body:**
```json
{
  "product_id": "978-1-234567-89-0",
  "file_key": "MyBook.epub",
  "title": "My Book Title",
  "release_date": "2026-02-01T00:00:00",
  "active": true
}
```

**Response:** `BookResponse` object

#### `GET /admin/books`
List all registered books

**Headers:**
```
X-API-Key: your_admin_api_key
```

**Response:** Array of `BookResponse` objects

#### `GET /admin/books/{product_id}`
Get a specific book

**Headers:**
```
X-API-Key: your_admin_api_key
```

**Response:** `BookResponse` object

#### `PUT /admin/books/{product_id}`
Update a book

**Headers:**
```
X-API-Key: your_admin_api_key
```

**Request Body (all fields optional):**
```json
{
  "file_key": "UpdatedBook.epub",
  "title": "Updated Title",
  "release_date": "2026-03-01T00:00:00",
  "active": true
}
```

**Response:** Updated `BookResponse` object

#### `DELETE /admin/books/{product_id}`
Soft delete a book (sets active=false)

**Headers:**
```
X-API-Key: your_admin_api_key
```

**Response:**
```json
{
  "message": "Book deleted successfully",
  "product_id": "978-1-234567-89-0"
}
```

## Managing Pre-orders

To register a book that's not yet available for download (pre-order):

1. **Set a future release_date** when registering:
   ```bash
   curl -X POST http://localhost:8000/admin/books \
     -H "X-API-Key: dev_admin_key_change_in_production" \
     -H "Content-Type: application/json" \
     -d '{
       "product_id": "978-1-999999-99-9",
       "file_key": "PreOrderBook.epub",
       "title": "My Pre-order Book",
       "release_date": "2026-02-15T00:00:00"
     }'
   ```

2. **Users who own the product** will see a descriptive message when attempting to download before the release date.

3. **After the release date passes**, downloads will work automatically - no manual intervention needed.

4. **To release a book early**, update the release_date:
   ```bash
   curl -X PUT http://localhost:8000/admin/books/978-1-999999-99-9 \
     -H "X-API-Key: dev_admin_key_change_in_production" \
     -H "Content-Type: application/json" \
     -d '{"release_date": null}'  # or set to a past date
   ```

## Database Schema

The `digital_assets` table stores book information:

| Column | Type | Description |
|--------|------|-------------|
| id | SERIAL | Primary key |
| product_id | VARCHAR(255) | WordPress/WooCommerce product ID (unique) |
| file_key | VARCHAR(500) | S3/R2 object key (file path) |
| title | VARCHAR(500) | Book title for reference |
| release_date | TIMESTAMP | When the book becomes available (NULL = available now) |
| active | BOOLEAN | Soft delete flag |
| created_at | TIMESTAMP | Record creation time |
| updated_at | TIMESTAMP | Last update time |

## Security Notes

- **Admin API Key**: Change `ADMIN_API_KEY` in production to a strong, random value
- **Database**: Use strong passwords and restrict network access
- **JWT Secret**: Ensure `WP_SECRET_KEY` matches your WordPress installation
- **S3/R2**: Use IAM policies to restrict bucket access

## WordPress Integration

To integrate with WordPress/WooCommerce:

1. **Generate JWT tokens** in WordPress when users access their downloads page
2. **Token payload** must include:
   - `sub`: User ID  
   - `pid`: Product ID (ISBN or WooCommerce product ID)
   - `exp`: Token expiration (recommended: 5 minutes)

3. **Example WordPress code**:
   ```php
   <?php
   use Firebase\JWT\JWT;
   
   $token = JWT::encode([
       'sub' => get_current_user_id(),
       'pid' => $product_id,
       'exp' => time() + 300  // 5 minutes
   ], WP_SECRET_KEY, 'HS256');
   
   $download_service_url = 'https://booklib.example.com/secure-download?token=' . $token;
   ?>
   ```

## TODO for Production

- [ ] Add rate limiting
- [ ] Set up HTTPS/TLS
- [ ] Configure proper logging aggregation
- [ ] Add monitoring and alerts
- [ ] Implement audit logging for downloads
- [ ] Add CORS configuration if needed
- [ ] Set up automated database backups

## File Structure

```
.
├── main.py                      # FastAPI application
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Container image
├── docker-compose.yml           # Development setup with LocalStack & PostgreSQL
├── docker-compose.prod.yml      # Production setup
├── dev/
│   ├── init-localstack.sh       # LocalStack initialization
│   ├── init-db.sql              # Database schema
│   ├── test_download.py         # Test client
│   └── README.md                # Development notes
└── README.md                    # This file
```

## License

Proprietary - All rights reserved
