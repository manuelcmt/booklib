# Development Helper Scripts

This directory contains scripts for local development and testing only.
**DO NOT deploy these to production.**

## Available Scripts

### `test_download.py`
Test client that simulates the complete download flow:
- Generates a JWT token
- Requests a download link from the API
- Displays the presigned URL

Usage:
```bash
python3 test_download.py
```

### `init-localstack.sh`
Initializes LocalStack with test S3 bucket and dummy files.
Only needed for local development with LocalStack.

Usage:
```bash
docker cp init-localstack.sh booklib_localstack:/tmp/init-localstack.sh
docker exec booklib_localstack bash /tmp/init-localstack.sh
```
