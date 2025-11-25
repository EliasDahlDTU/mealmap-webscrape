"""
Clear All Reviews - Delete all reviews and their images from Railway database
Wipes all reviews created by the fake users (or all reviews if run as admin)
"""

import json
import httpx
import asyncio
import os
from pathlib import Path
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()

# Configuration
BASE_URL = os.getenv("RAILWAY_API_URL", "https://mealmap-production.up.railway.app")
DEFAULT_PASSWORD = "password123"  # Or "12345678" depending on what you used

# Rate limiting
DELETE_RATE = 2  # requests per second
TIMEOUT_SECONDS = 30.0

# File paths
USER_MAPPING_FILE = Path(__file__).parent / "user_id_mapping.json"
FAKE_USERS_FILE = Path(__file__).parent / "fake_users.json"
PROGRESS_FILE = Path(__file__).parent / "reviews_progress.json"


class RateLimiter:
    """Simple rate limiter"""
    def __init__(self, requests_per_second: float):
        self.requests_per_second = requests_per_second
        self.min_interval = 1.0 / requests_per_second
        self.last_request_time = 0.0
        self.lock = asyncio.Lock()
    
    async def wait(self):
        """Wait if necessary to maintain rate limit"""
        async with self.lock:
            from time import time
            now = time()
            time_since_last = now - self.last_request_time
            if time_since_last < self.min_interval:
                await asyncio.sleep(self.min_interval - time_since_last)
            self.last_request_time = time()


async def login_user(client: httpx.AsyncClient, email: str, password: str, limiter: RateLimiter) -> Optional[str]:
    """Login and get auth token"""
    await limiter.wait()
    
    try:
        response = await client.post(
            f"{BASE_URL}/auth/token",
            json={"email": email, "password": password},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            data = response.json()
            return data.get("access_token")
        else:
            print(f"  ⚠ Login failed: HTTP {response.status_code}")
            return None
    except Exception as e:
        print(f"  ⚠ Login error: {e}")
        return None


async def get_user_reviews(client: httpx.AsyncClient, user_id: str, token: str, limiter: RateLimiter) -> List[Dict]:
    """Get all reviews for a user"""
    await limiter.wait()
    
    all_reviews = []
    page = 1
    page_size = 50
    
    while True:
        try:
            response = await client.get(
                f"{BASE_URL}/reviews",
                params={
                    "user_id": user_id,
                    "page": page,
                    "page_size": page_size
                },
                headers={"Authorization": f"Bearer {token}"},
                timeout=TIMEOUT_SECONDS
            )
            
            if response.status_code != 200:
                break
            
            data = response.json()
            reviews = data.get("results", [])
            
            if not reviews:
                break
            
            all_reviews.extend(reviews)
            
            # Check if there are more pages
            total_items = data.get("total_items", 0)
            if len(all_reviews) >= total_items:
                break
            
            page += 1
            
        except Exception as e:
            print(f"    ⚠ Error fetching reviews: {e}")
            break
    
    return all_reviews


async def delete_review(client: httpx.AsyncClient, review_id: str, token: str, limiter: RateLimiter) -> bool:
    """Delete a review"""
    await limiter.wait()
    
    try:
        response = await client.delete(
            f"{BASE_URL}/reviews/{review_id}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 204:
            return True
        else:
            print(f"      ⚠ Delete failed: HTTP {response.status_code}")
            return False
    except Exception as e:
        print(f"      ⚠ Delete error: {e}")
        return False


async def clear_user_reviews(
    client: httpx.AsyncClient,
    user_id: str,
    user_email: str,
    user_index: int,
    total_users: int,
    login_limiter: RateLimiter,
    query_limiter: RateLimiter,
    delete_limiter: RateLimiter
) -> tuple[int, int]:
    """Clear all reviews for a single user"""
    print(f"\n[{user_index + 1}/{total_users}] Processing user {user_id} ({user_email})")
    
    # Login
    print(f"  Logging in...")
    token = await login_user(client, user_email, DEFAULT_PASSWORD, login_limiter)
    
    if not token:
        print(f"  ❌ Failed to login, skipping")
        return (0, 0)
    
    print(f"  ✓ Logged in")
    
    # Get all reviews
    print(f"  Fetching reviews...")
    reviews = await get_user_reviews(client, user_id, token, query_limiter)
    
    if not reviews:
        print(f"  ✓ No reviews to delete")
        return (0, 0)
    
    print(f"  Found {len(reviews)} review(s)")
    
    # Delete each review
    deleted = 0
    failed = 0
    
    for i, review in enumerate(reviews, 1):
        review_id = review.get("id")
        meal_name = review.get("meal_name", "Unknown")
        print(f"    [{i}/{len(reviews)}] Deleting review for '{meal_name}'...")
        
        success = await delete_review(client, review_id, token, delete_limiter)
        
        if success:
            deleted += 1
            print(f"      ✓ Deleted")
        else:
            failed += 1
    
    print(f"  ✓ Deleted {deleted}, Failed {failed}")
    return (deleted, failed)


async def main():
    """Main function"""
    print("=" * 60)
    print("CLEAR ALL REVIEWS - Railway Database")
    print("=" * 60)
    print(f"Base URL: {BASE_URL}")
    print()
    
    # Load user mapping
    if not USER_MAPPING_FILE.exists():
        print(f"❌ Error: {USER_MAPPING_FILE} not found!")
        print("   Please run populate_users.py first or manually provide user IDs")
        return
    
    print(f"Loading user mapping from {USER_MAPPING_FILE}...")
    with open(USER_MAPPING_FILE, 'r', encoding='utf-8') as f:
        user_mapping = json.load(f)
    
    # Load user emails
    if not FAKE_USERS_FILE.exists():
        print(f"❌ Error: {FAKE_USERS_FILE} not found!")
        return
    
    with open(FAKE_USERS_FILE, 'r', encoding='utf-8') as f:
        fake_users = json.load(f)
    
    # Create email mapping
    email_by_original_id = {user.get("id"): user.get("email") for user in fake_users}
    
    # Get list of backend user IDs
    user_ids = list(user_mapping.values())
    print(f"✓ Loaded {len(user_ids)} users")
    print()
    
    # Initialize rate limiters
    login_limiter = RateLimiter(2)
    query_limiter = RateLimiter(3)
    delete_limiter = RateLimiter(DELETE_RATE)
    
    # Process each user
    total_deleted = 0
    total_failed = 0
    
    async with httpx.AsyncClient() as client:
        for i, (original_user_id, backend_user_id) in enumerate(user_mapping.items()):
            user_email = email_by_original_id.get(original_user_id)
            
            if not user_email:
                print(f"⚠ Could not find email for user {backend_user_id}, skipping")
                continue
            
            deleted, failed = await clear_user_reviews(
                client, backend_user_id, user_email, i, len(user_mapping),
                login_limiter, query_limiter, delete_limiter
            )
            
            total_deleted += deleted
            total_failed += failed
            
            # Small delay between users
            await asyncio.sleep(0.5)
    
    # Print summary
    print()
    print("=" * 60)
    print("REVIEW CLEARING COMPLETE")
    print("=" * 60)
    print(f"Total deleted: {total_deleted}")
    print(f"Total failed: {total_failed}")
    print()
    
    # Optionally clear progress file
    if PROGRESS_FILE.exists():
        response = input("Clear reviews_progress.json? (y/n): ").strip().lower()
        if response == 'y':
            PROGRESS_FILE.unlink()
            print("✓ Progress file cleared")
    
    print()


if __name__ == "__main__":
    asyncio.run(main())

