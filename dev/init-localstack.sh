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

# Create test EPUB file
echo "Creating test EPUB file..."
mkdir -p /tmp/books

cat > /tmp/books/TheAbandonedReincarnationSageVol02.epub << 'TESTFILE'
This is a test EPUB file for the Booklib Download Manager.

In a real scenario, this would be a properly formatted EPUB with:
- mimetype
- META-INF/container.xml
- OEBPS/ directory structure
- Content files

For now, this placeholder allows testing the download mechanism.

Title: The Abandoned Reincarnation Sage Vol. 02
ISBN: 978-1-961788-38-1
TESTFILE

# Upload test file to S3
echo "Uploading test EPUB file to S3..."
awslocal s3 cp /tmp/books/TheAbandonedReincarnationSageVol02.epub \
  s3://books/TheAbandonedReincarnationSageVol02.epub

# Verify bucket contents
echo "Verifying bucket contents..."
awslocal s3 ls s3://books/

echo "✅ LocalStack initialization completed"
