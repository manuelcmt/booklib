#!/bin/bash
# LocalStack initialization script for development/testing
# This script creates the S3 bucket and uploads test data

set -e

echo "Waiting for LocalStack to be ready..."
until awslocal s3 ls 2>/dev/null; do
  echo "LocalStack not ready yet, waiting..."
  sleep 2
done

echo "LocalStack is ready. Creating bucket 'books'..."

# Create bucket if it doesn't exist
if ! awslocal s3 ls s3://books 2>/dev/null; then
  awslocal s3 mb s3://books
  echo "✅ Bucket 'books' created successfully"
else
  echo "ℹ️  Bucket 'books' already exists"
fi

# Create test files for both use cases
echo "Creating test files..."
mkdir -p /tmp/books

# Available book test file
cat > /tmp/books/available-book.txt << 'TESTFILE'
======================================
Test Book - Available Now
======================================

Product ID: TEST-AVAILABLE-001
Status: Available for immediate download
File Type: Text file for testing

This is a generic test file that represents a book
that is currently available for download.

You can upload actual files via:
1. Postman to admin API endpoints
2. Direct S3/R2 upload with matching file_key

Generated: $(date)
TESTFILE

# Pre-order book test file
cat > /tmp/books/preorder-book.txt << 'TESTFILE'
======================================
Test Book - Pre-order
======================================

Product ID: TEST-PREORDER-001
Status: Pre-order (not yet released)
File Type: Text file for testing

This is a generic test file that represents a book
that is on pre-order and not yet available.

You can upload actual files via:
1. Postman to admin API endpoints
2. Direct S3/R2 upload with matching file_key

Generated: $(date)
TESTFILE

# Upload test files to S3
echo "Uploading test files to S3..."
awslocal s3 cp /tmp/books/available-book.txt s3://books/available-book.txt
awslocal s3 cp /tmp/books/preorder-book.txt s3://books/preorder-book.txt

# Verify bucket contents
echo "Verifying bucket contents..."
awslocal s3 ls s3://books/

echo "✅ LocalStack initialization completed"
