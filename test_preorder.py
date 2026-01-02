#!/usr/bin/env python3
"""Test script for pre-order functionality"""

import jwt
import requests
from datetime import datetime, timedelta

# Configuration
WP_SECRET_KEY = "dev_secret_key"
API_BASE_URL = "http://localhost:8000"
ADMIN_API_KEY = "dev_admin_key_change_in_production"

def create_token(user_id, product_id):
    """Create a JWT token for testing"""
    payload = {
        "sub": user_id,
        "pid": product_id,
        "exp": datetime.utcnow() + timedelta(minutes=5)
    }
    return jwt.encode(payload, WP_SECRET_KEY, algorithm="HS256")

def test_available_book():
    """Test downloading a book that's already available"""
    print("\n" + "="*60)
    print("TEST 1: Downloading an AVAILABLE book")
    print("="*60)
    
    # This book was released yesterday
    token = create_token("user123", "978-1-961788-38-1")
    
    response = requests.get(
        f"{API_BASE_URL}/secure-download",
        params={"token": token}
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 200:
        print("✅ SUCCESS: Book download URL generated")
    else:
        print("❌ FAILED: Expected 200 status code")

def test_preorder_book():
    """Test downloading a book that's not yet released"""
    print("\n" + "="*60)
    print("TEST 2: Downloading a PRE-ORDER book (not yet released)")
    print("="*60)
    
    # This book will be released in 30 days
    token = create_token("user456", "978-1-234567-89-0")
    
    response = requests.get(
        f"{API_BASE_URL}/secure-download",
        params={"token": token}
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 403:
        print("✅ SUCCESS: Pre-order correctly blocked with descriptive message")
    else:
        print("❌ FAILED: Expected 403 status code")

def test_register_new_preorder():
    """Test registering a new pre-order book via admin API"""
    print("\n" + "="*60)
    print("TEST 3: Registering a NEW pre-order book")
    print("="*60)
    
    # Register a book releasing in 7 days
    release_date = (datetime.utcnow() + timedelta(days=7)).isoformat()
    
    book_data = {
        "product_id": "978-1-999999-99-9",
        "file_key": "NewPreorderBook.epub",
        "title": "My Upcoming Release",
        "release_date": release_date,
        "active": True
    }
    
    response = requests.post(
        f"{API_BASE_URL}/admin/books",
        headers={"X-API-Key": ADMIN_API_KEY},
        json=book_data
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 200:
        print("✅ SUCCESS: Pre-order book registered")
        
        # Now try to download it
        print("\n  → Testing download of newly registered pre-order...")
        token = create_token("user789", "978-1-999999-99-9")
        
        download_response = requests.get(
            f"{API_BASE_URL}/secure-download",
            params={"token": token}
        )
        
        print(f"  Status Code: {download_response.status_code}")
        print(f"  Response: {download_response.json()}")
        
        if download_response.status_code == 403:
            print("  ✅ Download correctly blocked!")
    else:
        print("❌ FAILED: Could not register book")

def test_list_books():
    """List all registered books"""
    print("\n" + "="*60)
    print("TEST 4: Listing all registered books")
    print("="*60)
    
    response = requests.get(
        f"{API_BASE_URL}/admin/books",
        headers={"X-API-Key": ADMIN_API_KEY}
    )
    
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        books = response.json()
        print(f"\nTotal books: {len(books)}\n")
        for book in books:
            status = "🟢 AVAILABLE" if not book['release_date'] or datetime.fromisoformat(book['release_date'].replace('Z', '+00:00')) <= datetime.utcnow() else "🔴 PRE-ORDER"
            print(f"{status} | {book['product_id']} | {book['title']}")
            if book['release_date']:
                print(f"         Release: {book['release_date']}")

if __name__ == "__main__":
    print("\n🚀 Starting Pre-order System Tests")
    print(f"API: {API_BASE_URL}")
    print(f"Time: {datetime.utcnow().isoformat()}")
    
    try:
        # Check API health
        health = requests.get(f"{API_BASE_URL}/health")
        if health.status_code != 200:
            print("❌ API is not healthy!")
            exit(1)
        print("✅ API is healthy\n")
        
        test_available_book()
        test_preorder_book()
        test_register_new_preorder()
        test_list_books()
        
        print("\n" + "="*60)
        print("✅ All tests completed!")
        print("="*60 + "\n")
        
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API. Is it running?")
    except Exception as e:
        print(f"❌ Error: {e}")
