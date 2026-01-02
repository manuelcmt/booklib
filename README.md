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

**Production (.env file required):**
```env
WP_SECRET_KEY=your_wordpress_shared_secret
R2_ENDPOINT_URL=https://your-account-id.r2.cloudflarestorage.com
R2_ACCESS_KEY=your_r2_access_key
R2_SECRET_KEY=your_r2_secret_key
R2_BUCKET_NAME=your-bucket-name
```

## Production Deployment

1. **Create .env file** with production credentials

2. **Use production compose file:**
   ```bash
   docker compose -f docker-compose.prod.yml up -d
   ```

3. **Configure database:**
   - Update `get_file_key_for_product()` in `main.py`
   - Replace mock data with actual database queries

## API Endpoints

### `GET /health`
Health check endpoint

**Response:**
```json
{
  "status": "ok",
  "service": "booklib-download-manager",
  "version": "1.0.0"
}
```

### `GET /secure-download?token={jwt_token}`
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
- `401`: Expired or invalid JWT token
- `404`: File not found for product
- `500`: Server error

## Security Notes

- JWT tokens must be signed with shared `WP_SECRET_KEY`
- Presigned URLs expire after 1 hour
- All downloads are authenticated and logged
- Production requires secure environment variable management

## TODO for Production

- [ ] Implement database integration for `get_file_key_for_product()`
- [ ] Add rate limiting
- [ ] Set up HTTPS/TLS
- [ ] Configure proper logging aggregation
- [ ] Add monitoring and alerts
- [ ] Implement audit logging for downloads
- [ ] Add CORS configuration if needed
- [ ] Set up automated backups

## File Structure

```
.
├── main.py                      # FastAPI application
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Container image
├── docker-compose.yml           # Development setup with LocalStack
├── docker-compose.prod.yml      # Production setup
├── init-localstack.sh           # LocalStack initialization (dev only)
├── test_download.py             # Test client (dev only)
└── README.md                    # This file
```

## License

Proprietary - All rights reserved
