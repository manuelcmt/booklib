# Testing Guide with Postman

## Current Test Data

The system now has **generic text files** for testing both use cases:

### Available Book (Ready to Download)
- **Product ID**: `TEST-AVAILABLE-001`
- **File**: `available-book.txt`
- **Title**: Test Book - Available Now
- **Status**: Released (available immediately)

### Pre-order Book (Not Yet Released)
- **Product ID**: `TEST-PREORDER-001`
- **File**: `preorder-book.txt`
- **Title**: Test Book - Pre-order
- **Status**: Releases in 30 days (blocked until then)

---

## Testing Scenarios

### 1. Test Available Book Download

Create a JWT token for the available book:
```python
import jwt
from datetime import datetime, timedelta

token = jwt.encode({
    "sub": "test-user-123",
    "pid": "TEST-AVAILABLE-001",
    "exp": datetime.utcnow() + timedelta(minutes=5),
    "iat": datetime.utcnow()
}, "dev_secret_key", algorithm="HS256")

print(token)
```

Then use in Postman:
```
GET http://localhost:8000/secure-download?token={YOUR_TOKEN}
```

**Expected**: 200 OK with presigned download URL

---

### 2. Test Pre-order Book Blocking

Create a JWT token for the pre-order book:
```python
import jwt
from datetime import datetime, timedelta

token = jwt.encode({
    "sub": "test-user-456",
    "pid": "TEST-PREORDER-001",
    "exp": datetime.utcnow() + timedelta(minutes=5),
    "iat": datetime.utcnow()
}, "dev_secret_key", algorithm="HS256")

print(token)
```

Then use in Postman:
```
GET http://localhost:8000/secure-download?token={YOUR_TOKEN}
```

**Expected**: 403 Forbidden with message about release date

---

## Postman Collections

### Admin API - Upload Book (Simplified - Recommended!) 🆕

**POST** `http://localhost:8000/admin/upload`

**Headers:**
```
X-API-Key: dev_admin_key_change_in_production
```

**Body (form-data):**
- `file`: (Select file from your computer)
- `product_id`: MY-BOOK-001
- `title`: My Custom Book
- `release_date`: (optional, ISO format like 2026-02-15T00:00:00)
- `active`: true

**This uploads the file to S3 AND registers it in the database in ONE step!**

---

### Admin API - Register New Book (Manual)

**POST** `http://localhost:8000/admin/books`

**Headers:**
```
X-API-Key: dev_admin_key_change_in_production
Content-Type: application/json
```

**Body (JSON):**
```json
{
  "product_id": "MY-BOOK-001",
  "file_key": "my-custom-book.pdf",
  "title": "My Custom Book",
  "release_date": null,
  "active": true
}
```

**Note**: You need to upload `my-custom-book.pdf` to S3 separately! Use the `/admin/upload` endpoint instead for a simpler workflow.

---

### Admin API - List All Books

**GET** `http://localhost:8000/admin/books`

**Headers:**
```
X-API-Key: dev_admin_key_change_in_production
```

---

### Admin API - Update Book

**PUT** `http://localhost:8000/admin/books/TEST-AVAILABLE-001`

**Headers:**
```
X-API-Key: dev_admin_key_change_in_production
Content-Type: application/json
```

**Body (JSON):**
```json
{
  "title": "Updated Title",
  "file_key": "new-file.pdf"
}
```

---

### Admin API - Delete Book

**DELETE** `http://localhost:8000/admin/books/MY-BOOK-001`

**Headers:**
```
X-API-Key: dev_admin_key_change_in_production
```

---

## Uploading Files to S3/LocalStack

### Option 1: AWS CLI (for LocalStack)

```bash
# Upload a file
docker exec booklib_localstack awslocal s3 cp /tmp/mybook.pdf s3://books/mybook.pdf

# List files
docker exec booklib_localstack awslocal s3 ls s3://books/

# Download a file to verify
docker exec booklib_localstack awslocal s3 cp s3://books/available-book.txt /tmp/test.txt
docker exec booklib_localstack cat /tmp/test.txt
```

### Option 2: Direct Upload via Host

```bash
# Copy file into container
docker cp mybook.pdf booklib_localstack:/tmp/

# Upload from within container
docker exec booklib_localstack awslocal s3 cp /tmp/mybook.pdf s3://books/mybook.pdf
```

---

## Complete Workflow Example

### 1. Upload a new book file
```bash
echo "This is my book content" > mybook.txt
docker cp mybook.txt booklib_localstack:/tmp/
docker exec booklib_localstack awslocal s3 cp /tmp/mybook.txt s3://books/mybook.txt
```

### 2. Register the book via Postman
```
POST http://localhost:8000/admin/books
Headers: X-API-Key: dev_admin_key_change_in_production
Body:
{
  "product_id": "CUSTOM-BOOK-999",
  "file_key": "mybook.txt",
  "title": "My Custom Book",
  "release_date": null
}
```

### 3. Generate JWT token for testing
```python
import jwt
from datetime import datetime, timedelta

token = jwt.encode({
    "sub": "test-user",
    "pid": "978-1-961788-38-1",
    "exp": datetime.utcnow() + timedelta(minutes=5),
    "iat": datetime.utcnow()
}, "dev_secret_key", algorithm="HS256")

print(f"http://localhost:8000/secure-download?token={token}")
```

### 4. Test the download
Open the URL in browser or Postman - you should get a presigned URL!

---

## Quick Test Script

Save this as `test_flow.py`:

```python
#!/usr/bin/env python3
import jwt
import requests
from datetime import datetime, timedelta

API_BASE = "http://localhost:8000"
ADMIN_KEY = "dev_admin_key_change_in_production"
JWT_SECRET = "dev_secret_key"

def create_token(user_id, product_id):
    return jwt.encode({
        "sub": user_id,
        "pid": product_id,
        "exp": datetime.utcnow() + timedelta(minutes=5),
        "iat": datetime.utcnow()
    }, JWT_SECRET, algorithm="HS256")

# Test available book
print("Testing available book...")
token = create_token("user1", "TEST-AVAILABLE-001")
resp = requests.get(f"{API_BASE}/secure-download", params={"token": token})
print(f"Status: {resp.status_code}")
print(f"Response: {resp.json()}\n")

# Test pre-order book
print("Testing pre-order book...")
token = create_token("user2", "TEST-PREORDER-001")
resp = requests.get(f"{API_BASE}/secure-download", params={"token": token})
print(f"Status: {resp.status_code}")
print(f"Response: {resp.json()}")
```

Run with: `python3 test_flow.py`
