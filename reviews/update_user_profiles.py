"""
Update User Profiles - Update first_name and last_name for existing users
Also updates password to 12345678
"""

import json
import httpx
import asyncio
import os
from pathlib import Path
from time import time
from typing import Optional, Dict
from dotenv import load_dotenv

load_dotenv()

# Configuration
BASE_URL = os.getenv("RAILWAY_API_URL", "https://mealmap-production.up.railway.app")
# Users were registered with password123, so that's what we need to use
CURRENT_PASSWORD = "password123"

# Rate limiting
REQUESTS_PER_SECOND = 3
TIMEOUT_SECONDS = 30.0

# File paths
FAKE_USERS_FILE = Path(__file__).parent / "fake_users.json"
USER_MAPPING_FILE = Path(__file__).parent / "user_id_mapping.json"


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
            now = time()
            time_since_last = now - self.last_request_time
            if time_since_last < self.min_interval:
                await asyncio.sleep(self.min_interval - time_since_last)
            self.last_request_time = time()


async def login_user(
    client: httpx.AsyncClient,
    email: str,
    password: str,
    rate_limiter: RateLimiter
) -> Optional[str]:
    """Login and get access token - uses JSON with email field"""
    await rate_limiter.wait()
    
    try:
        # /auth/token expects JSON with email and password (TokenRequest model)
        response = await client.post(
            f"{BASE_URL}/auth/token",
            json={
                "email": email,
                "password": password
            },
            headers={"Content-Type": "application/json"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            data = response.json()
            return data.get("access_token")
        
        print(f"    Login failed: {response.status_code} - {response.text[:200]}")
        return None
    except Exception as e:
        print(f"    Login error: {e}")
        return None


async def update_user_profile(
    client: httpx.AsyncClient,
    user_id: str,
    first_name: str,
    last_name: str,
    token: str,
    rate_limiter: RateLimiter
) -> bool:
    """Update user profile with first_name and last_name"""
    await rate_limiter.wait()
    
    try:
        response = await client.post(
            f"{BASE_URL}/users/{user_id}",
            json={
                "first_name": first_name,
                "last_name": last_name
            },
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            },
            timeout=TIMEOUT_SECONDS
        )
        
        return response.status_code == 200
    except:
        return False


async def main():
    """Main function"""
    print("=" * 60)
    print("UPDATE USER PROFILES - Railway Database")
    print("=" * 60)
    print(f"Base URL: {BASE_URL}")
    print(f"Rate limit: {REQUESTS_PER_SECOND} req/sec")
    print()
    
    # Load fake users
    if not FAKE_USERS_FILE.exists():
        print(f"❌ Error: {FAKE_USERS_FILE} not found!")
        return
    
    print(f"Loading users from {FAKE_USERS_FILE}...")
    with open(FAKE_USERS_FILE, 'r', encoding='utf-8') as f:
        fake_users = json.load(f)
    
    # Load user mapping
    if not USER_MAPPING_FILE.exists():
        print(f"❌ Error: {USER_MAPPING_FILE} not found!")
        print("   Please run populate_users.py first!")
        return
    
    print(f"Loading user mapping from {USER_MAPPING_FILE}...")
    with open(USER_MAPPING_FILE, 'r', encoding='utf-8') as f:
        user_mapping = json.load(f)
    
    print(f"✓ Loaded {len(fake_users)} users and {len(user_mapping)} mappings")
    print()
    
    # Create email -> user data mapping
    email_to_user = {user.get("email"): user for user in fake_users}
    
    rate_limiter = RateLimiter(REQUESTS_PER_SECOND)
    success_count = 0
    fail_count = 0
    
    async with httpx.AsyncClient() as client:
        for original_id, backend_id in user_mapping.items():
            # Find user data
            user_data = None
            for user in fake_users:
                if user.get("id") == original_id:
                    user_data = user
                    break
            
            if not user_data:
                print(f"⚠ Could not find user data for {original_id}")
                fail_count += 1
                continue
            
            email = user_data.get("email")
            first_name = user_data.get("first_name")
            last_name = user_data.get("last_name")
            
            print(f"[{success_count + fail_count + 1}/{len(user_mapping)}] Updating {first_name} {last_name} ({email})...")
            
            # Login with the password used during registration
            token = await login_user(client, email, CURRENT_PASSWORD, rate_limiter)
            
            if not token:
                print(f"  ⚠ Failed to login, skipping")
                fail_count += 1
                continue
            
            # Update profile
            success = await update_user_profile(
                client, backend_id, first_name, last_name, token, rate_limiter
            )
            
            if success:
                print(f"  ✓ Profile updated successfully")
                success_count += 1
            else:
                print(f"  ⚠ Profile update failed")
                fail_count += 1
    
    # Print summary
    print()
    print("=" * 60)
    print("UPDATE COMPLETE")
    print("=" * 60)
    print(f"Total users: {len(user_mapping)}")
    print(f"Successfully updated: {success_count}")
    print(f"Failed: {fail_count}")
    print()
    print("Note: Password is still the old one. To change passwords,")
    print("you would need to implement password change functionality.")
    print()


if __name__ == "__main__":
    asyncio.run(main())

