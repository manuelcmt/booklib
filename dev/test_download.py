#!/usr/bin/env python3
"""Test client for the Booklib Download Manager"""

import jwt
import requests
import json
from datetime import datetime, timedelta

# Configuration (must match main.py)
WP_SECRET_KEY = "dev_secret_key"
ALGORITHM = "HS256"
API_BASE_URL = "http://localhost:8000"

# The only available book
PRODUCT_ID = "978-1-961788-38-1"
USER_ID = "user-123"

def generate_token(user_id: str, product_id: str, expires_in_hours: int = 24):
    """Generate a JWT token like WordPress would"""
    payload = {
        "sub": user_id,
        "pid": product_id,
        "exp": datetime.utcnow() + timedelta(hours=expires_in_hours),
        "iat": datetime.utcnow()
    }
    token = jwt.encode(payload, WP_SECRET_KEY, algorithm=ALGORITHM)
    return token

def request_download(token: str):
    """Request the download link"""
    url = f"{API_BASE_URL}/secure-download"
    params = {"token": token}
    
    response = requests.get(url, params=params)
    return response

def main():
    print("🔐 Booklib Download Manager - Client Test")
    print("=" * 60)
    
    # Step 1: Generate token
    print(f"\n1️⃣  Generating JWT token...")
    print(f"   User ID: {USER_ID}")
    print(f"   Product ID: {PRODUCT_ID}")
    
    token = generate_token(USER_ID, PRODUCT_ID)
    print(f"   Token: {token[:50]}...")
    
    # Step 2: Check API health
    print(f"\n2️⃣  Checking API health...")
    try:
        health = requests.get(f"{API_BASE_URL}/health")
        print(f"   Status: {health.json()}")
    except Exception as e:
        print(f"   ❌ API not responding: {e}")
        return
    
    # Step 3: Request download link
    print(f"\n3️⃣  Requesting secure download link...")
    try:
        response = request_download(token)
        print(f"   HTTP Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"\n✅ SUCCESS!")
            print(f"\n📎 FULL DOWNLOAD URL (click or copy to browser):")
            print(f"{data['download_url']}")
            print(f"\n   Expires in: {data['expires_in']}")
            print(f"   File: {data['file']}")
            print(f"\n🎉 The presigned URL is ready to use!")
        else:
            print(f"   ❌ Error: {response.json()}")
    except Exception as e:
        print(f"   ❌ Request failed: {e}")

if __name__ == "__main__":
    main()
