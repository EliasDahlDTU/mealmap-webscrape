"""
Populate Users - Register 100 fake users to Railway database
Loads fake_users.json and registers each user via POST /auth/register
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
DEFAULT_PASSWORD = "12345678"  # Default password for all fake users

# Rate limiting
REQUESTS_PER_SECOND = 3
TIMEOUT_SECONDS = 30.0

# File paths
FAKE_USERS_FILE = Path(__file__).parent / "fake_users.json"
USER_MAPPING_FILE = Path(__file__).parent / "user_id_mapping.json"
PROGRESS_FILE = Path(__file__).parent / "users_progress.json"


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


def load_progress() -> Dict:
    """Load progress from previous run"""
    if PROGRESS_FILE.exists():
        try:
            with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {"registered_users": [], "failed_users": []}


def save_progress(progress: Dict):
    """Save progress to file"""
    with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump(progress, f, indent=2, ensure_ascii=False)


async def register_user(
    client: httpx.AsyncClient,
    user_data: Dict,
    rate_limiter: RateLimiter,
    user_index: int,
    total_users: int
) -> tuple[bool, Optional[str], str]:
    """
    Register a single user.
    Returns: (success, backend_user_id, error_message)
    """
    email = user_data.get("email")
    first_name = user_data.get("first_name")
    last_name = user_data.get("last_name")
    original_id = user_data.get("id")
    
    print(f"[{user_index + 1}/{total_users}] Registering: {first_name} {last_name} ({email})")
    
    await rate_limiter.wait()
    
    try:
        # Register user - API expects JSON with only email, password, and optional test_id
        # Note: first_name and last_name are not part of registration endpoint
        response = await client.post(
            f"{BASE_URL}/auth/register",
            json={
                "email": email,
                "password": DEFAULT_PASSWORD
            },
            headers={"Content-Type": "application/json"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            result = response.json()
            # API returns LoginResponse with user_id, not id
            backend_id = result.get("user_id") or result.get("id")
            access_token = result.get("access_token")
            
            # Update user profile with first_name and last_name
            if access_token and backend_id:
                update_response = await client.post(
                    f"{BASE_URL}/users/{backend_id}",
                    json={
                        "first_name": first_name,
                        "last_name": last_name
                    },
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    timeout=TIMEOUT_SECONDS
                )
                
                if update_response.status_code == 200:
                    print(f"  ✓ Registered and updated profile (ID: {backend_id})")
                else:
                    print(f"  ✓ Registered (ID: {backend_id}), but profile update failed: {update_response.status_code}")
            else:
                print(f"  ✓ Registered successfully (ID: {backend_id})")
            
            return (True, backend_id, "")
        
        elif response.status_code == 400:
            # User already exists (API returns 400, not 409)
            error_text = response.text.lower()
            if "already exists" in error_text or "user" in error_text:
                print(f"  ⚠ User already exists, skipping")
                return (False, None, "User already exists")
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                print(f"  ⚠ Registration failed: {error_msg}")
                return (False, None, error_msg)
        
        else:
            error_msg = f"HTTP {response.status_code}: {response.text}"
            print(f"  ⚠ Registration failed: {error_msg}")
            return (False, None, error_msg)
    
    except httpx.TimeoutException:
        error_msg = "Request timeout"
        print(f"  ⚠ Timeout: {error_msg}")
        return (False, None, error_msg)
    
    except Exception as e:
        error_msg = str(e)
        print(f"  ⚠ Error: {error_msg}")
        return (False, None, error_msg)


async def main():
    """Main function"""
    print("=" * 60)
    print("USER REGISTRATION - Railway Database")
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
        users = json.load(f)
    
    print(f"✓ Loaded {len(users)} users")
    print()
    
    # Load progress
    progress = load_progress()
    registered_original_ids = {entry["original_id"] for entry in progress.get("registered_users", [])}
    
    # Filter out already registered users
    users_to_register = [
        user for user in users 
        if user.get("id") not in registered_original_ids
    ]
    
    if not users_to_register:
        print("✓ All users already registered!")
        return
    
    print(f"Users to register: {len(users_to_register)} (skipping {len(users) - len(users_to_register)} already registered)")
    print()
    
    # Initialize
    rate_limiter = RateLimiter(REQUESTS_PER_SECOND)
    user_mapping = {}
    
    async with httpx.AsyncClient() as client:
        for i, user in enumerate(users_to_register):
            success, backend_id, error = await register_user(
                client, user, rate_limiter, i, len(users_to_register)
            )
            
            original_id = user.get("id")
            
            if success and backend_id:
                user_mapping[original_id] = backend_id
                progress["registered_users"].append({
                    "original_id": original_id,
                    "backend_id": backend_id,
                    "email": user.get("email"),
                    "first_name": user.get("first_name"),
                    "last_name": user.get("last_name")
                })
            else:
                progress["failed_users"].append({
                    "original_id": original_id,
                    "email": user.get("email"),
                    "error": error
                })
            
            # Save progress every 10 users
            if (i + 1) % 10 == 0:
                save_progress(progress)
                print(f"  Progress saved ({i + 1}/{len(users_to_register)})")
    
    # Final save
    save_progress(progress)
    
    # Save user mapping
    with open(USER_MAPPING_FILE, 'w', encoding='utf-8') as f:
        json.dump(user_mapping, f, indent=2, ensure_ascii=False)
    
    # Print summary
    print()
    print("=" * 60)
    print("REGISTRATION COMPLETE")
    print("=" * 60)
    print(f"Total users: {len(users)}")
    print(f"Successfully registered: {len(progress['registered_users'])}")
    print(f"Failed: {len(progress['failed_users'])}")
    print()
    print(f"✓ User mapping saved to: {USER_MAPPING_FILE}")
    print(f"✓ Progress saved to: {PROGRESS_FILE}")
    print()


if __name__ == "__main__":
    asyncio.run(main())

