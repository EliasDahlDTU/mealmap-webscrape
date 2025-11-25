"""
Populate Reviews - Create 1500 reviews in Railway database
Loads generated_reviews.json, assigns users, queries meals, and creates reviews
"""

import json
import httpx
import asyncio
import os
import random
import requests
import io
from pathlib import Path
from time import time
from typing import Optional, Dict, List, Tuple
from dotenv import load_dotenv
from PIL import Image

load_dotenv()

# Configuration
BASE_URL = os.getenv("RAILWAY_API_URL", "https://mealmap-production.up.railway.app")
DEFAULT_PASSWORD = "password123"  # Same as in populate_users.py

# Rate limiting
MEAL_QUERY_RATE = 3  # requests per second
LOGIN_RATE = 2
REVIEW_CREATE_RATE = 2
TIMEOUT_SECONDS = 30.0

# File paths
GENERATED_REVIEWS_FILE = Path(__file__).parent / "generated_reviews.json"
USER_MAPPING_FILE = Path(__file__).parent / "user_id_mapping.json"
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
    return {"created_reviews": [], "failed_reviews": []}


def save_progress(progress: Dict):
    """Save progress to file"""
    with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump(progress, f, indent=2, ensure_ascii=False)


def flatten_reviews(reviews_by_meal: Dict) -> List[Dict]:
    """
    Convert {meal_name: [reviews]} to flat list with meal_name attached.
    """
    flattened = []
    for meal_name, reviews in reviews_by_meal.items():
        for review in reviews:
            review_with_meal = review.copy()
            review_with_meal["meal_name"] = meal_name
            flattened.append(review_with_meal)
    return flattened


def assign_users_to_reviews(reviews: List[Dict], user_ids: List[str]) -> Dict[str, List[Dict]]:
    """
    Assign users to reviews. Each user gets ~15 reviews (round-robin after shuffle).
    Returns: {user_id: [reviews]}
    """
    # Shuffle reviews for randomness
    shuffled_reviews = reviews.copy()
    random.shuffle(shuffled_reviews)
    
    # Assign round-robin
    reviews_by_user = {user_id: [] for user_id in user_ids}
    
    for i, review in enumerate(shuffled_reviews):
        user_index = i % len(user_ids)
        user_id = user_ids[user_index]
        reviews_by_user[user_id].append(review)
    
    return reviews_by_user


async def get_user_token(
    client: httpx.AsyncClient,
    email: str,
    rate_limiter: RateLimiter
) -> Optional[str]:
    """Login as user and get access token"""
    await rate_limiter.wait()
    
    try:
        # /auth/token expects JSON with email and password (TokenRequest model)
        response = await client.post(
            f"{BASE_URL}/auth/token",
            json={
                "email": email,
                "password": DEFAULT_PASSWORD
            },
            headers={"Content-Type": "application/json"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            data = response.json()
            return data.get("access_token")
        else:
            print(f"    ⚠ Login failed: {response.status_code} - {response.text}")
            return None
    
    except Exception as e:
        print(f"    ⚠ Login error: {e}")
        return None


async def find_meal_id(
    client: httpx.AsyncClient,
    meal_name: str,
    token: str,
    rate_limiter: RateLimiter
) -> Optional[str]:
    """
    Query DB for meal by name. Returns meal_id or None.
    """
    await rate_limiter.wait()
    
    try:
        response = await client.get(
            f"{BASE_URL}/meals",
            params={
                "name": meal_name,
                "page": 1,
                "page_size": 50
            },
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code != 200:
            return None
        
        data = response.json()
        meals = data.get("results", [])
        
        if not meals:
            return None
        
        # Try exact match first (case-insensitive)
        for meal in meals:
            if meal.get("name", "").lower() == meal_name.lower():
                return meal.get("id")
        
        # If no exact match, return first result
        return meals[0].get("id")
    
    except Exception as e:
        print(f"    ⚠ Meal query error: {e}")
        return None


def download_image(image_url: str) -> Optional[bytes]:
    """
    Download image from URL and convert to JPEG bytes.
    Handles WebP, PNG, JPEG, and other formats.
    Returns None if download fails.
    """
    try:
        # Add headers to accept various image formats including WebP
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        response = requests.get(image_url, timeout=10, stream=True, headers=headers)
        response.raise_for_status()
        
        # Read image
        img_bytes = response.content
        
        # Convert to JPEG using PIL (PIL handles WebP if pillow is installed with WebP support)
        img = Image.open(io.BytesIO(img_bytes))
        
        # Convert RGBA to RGB if needed
        if img.mode == 'RGBA':
            rgb_img = Image.new('RGB', img.size, (255, 255, 255))
            rgb_img.paste(img, mask=img.split()[3])
            img = rgb_img
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Save as JPEG to bytes
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=80, optimize=True, progressive=True)
        return output.getvalue()
    
    except Exception as e:
        print(f"    ⚠ Image download failed: {e}")
        return None


async def create_review(
    client: httpx.AsyncClient,
    review_data: Dict,
    meal_id: str,
    user_token: str,
    image_bytes: Optional[bytes],
    rate_limiter: RateLimiter
) -> Tuple[bool, Optional[str], str]:
    """
    Create a review via POST /reviews.
    Returns: (success, review_id, error_message)
    """
    await rate_limiter.wait()
    
    # Prepare form data
    files = {}
    data = {
        "rating": review_data.get("star_rating"),
        "meal_id": meal_id,
        "text": review_data.get("review_text", ""),
        "waiting_time_minutes": review_data.get("wait_time_minutes"),
        "is_vegan": review_data.get("tags", {}).get("is_vegan", "unspecified"),
        "is_halal": review_data.get("tags", {}).get("is_halal", "unspecified"),
        "is_vegetarian": review_data.get("tags", {}).get("is_vegetarian", "unspecified"),
        "is_spicy": review_data.get("tags", {}).get("is_spicy", "unspecified"),
        "is_gluten_free": review_data.get("tags", {}).get("is_gluten_free", "unspecified"),
        "is_dairy_free": review_data.get("tags", {}).get("is_dairy_free", "unspecified"),
        "is_nut_free": review_data.get("tags", {}).get("is_nut_free", "unspecified"),
    }
    
    # Add image if available
    if image_bytes:
        files["images"] = ("image.jpg", image_bytes, "image/jpeg")
    
    try:
        response = await client.post(
            f"{BASE_URL}/reviews",
            data=data,
            files=files if files else None,
            headers={"Authorization": f"Bearer {user_token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            result = response.json()
            review_id = result.get("id")
            return (True, review_id, "")
        else:
            error_msg = f"HTTP {response.status_code}: {response.text}"
            return (False, None, error_msg)
    
    except Exception as e:
        return (False, None, str(e))


async def process_user_reviews(
    client: httpx.AsyncClient,
    user_id: str,
    user_email: str,
    reviews: List[Dict],
    user_index: int,
    total_users: int,
    meal_query_limiter: RateLimiter,
    login_limiter: RateLimiter,
    review_create_limiter: RateLimiter,
    progress: Dict
) -> Tuple[int, int]:
    """
    Process all reviews for a single user.
    Returns: (success_count, fail_count)
    """
    print(f"\n[{user_index + 1}/{total_users}] Processing {len(reviews)} reviews for user {user_id}")
    
    # Login as user
    print(f"  Logging in as {user_email}...")
    token = await get_user_token(client, user_email, login_limiter)
    
    if not token:
        print(f"  ❌ Failed to login, skipping all reviews for this user")
        return (0, len(reviews))
    
    print(f"  ✓ Logged in successfully")
    
    success_count = 0
    fail_count = 0
    
    for i, review in enumerate(reviews):
        meal_name = review.get("meal_name", "Unknown")
        print(f"  [{i+1}/{len(reviews)}] Review for '{meal_name}'...")
        
        # Find meal_id
        meal_id = await find_meal_id(client, meal_name, token, meal_query_limiter)
        
        if not meal_id:
            print(f"    ⚠ Meal not found in DB, skipping")
            fail_count += 1
            continue
        
        print(f"    ✓ Found meal_id: {meal_id}")
        
        # Download image if available
        image_bytes = None
        image_url = review.get("image_url")
        if image_url:
            print(f"    Downloading image...")
            image_bytes = download_image(image_url)
            if image_bytes:
                print(f"    ✓ Downloaded image ({len(image_bytes)} bytes)")
            else:
                print(f"    ⚠ Image download failed, continuing without image")
        
        # Create review
        success, review_id, error = await create_review(
            client, review, meal_id, token, image_bytes, review_create_limiter
        )
        
        if success and review_id:
            print(f"    ✓ Review created (ID: {review_id})")
            success_count += 1
            # Track in progress - include image_url for later image addition
            progress["created_reviews"].append({
                "review_id": review_id,
                "meal_name": meal_name,
                "user_id": user_id,
                "image_url": review.get("image_url"),  # Save image URL for later
                "review_text_preview": review.get("review_text", "")[:50]  # For matching
            })
        else:
            print(f"    ⚠ Review creation failed: {error}")
            fail_count += 1
            progress["failed_reviews"].append({
                "meal_name": meal_name,
                "user_id": user_id,
                "error": error
            })
    
    return (success_count, fail_count)


async def main():
    """Main function"""
    print("=" * 60)
    print("REVIEW POPULATION - Railway Database")
    print("=" * 60)
    print(f"Base URL: {BASE_URL}")
    print()
    
    # Load generated reviews
    if not GENERATED_REVIEWS_FILE.exists():
        print(f"❌ Error: {GENERATED_REVIEWS_FILE} not found!")
        return
    
    print(f"Loading reviews from {GENERATED_REVIEWS_FILE}...")
    with open(GENERATED_REVIEWS_FILE, 'r', encoding='utf-8') as f:
        reviews_by_meal = json.load(f)
    
    # Flatten reviews
    all_reviews = flatten_reviews(reviews_by_meal)
    print(f"✓ Loaded {len(all_reviews)} reviews from {len(reviews_by_meal)} meals")
    print()
    
    # Load user mapping
    if not USER_MAPPING_FILE.exists():
        print(f"❌ Error: {USER_MAPPING_FILE} not found!")
        print("   Please run populate_users.py first!")
        return
    
    print(f"Loading user mapping from {USER_MAPPING_FILE}...")
    with open(USER_MAPPING_FILE, 'r', encoding='utf-8') as f:
        user_mapping = json.load(f)
    
    # Load user emails (need for login)
    with open(Path(__file__).parent / "fake_users.json", 'r', encoding='utf-8') as f:
        fake_users = json.load(f)
    
    # Create email mapping
    email_by_original_id = {user.get("id"): user.get("email") for user in fake_users}
    
    # Get list of backend user IDs
    user_ids = list(user_mapping.values())
    print(f"✓ Loaded {len(user_ids)} users")
    print()
    
    # Assign users to reviews
    print("Assigning users to reviews...")
    reviews_by_user = assign_users_to_reviews(all_reviews, user_ids)
    
    # Show distribution
    review_counts = [len(reviews) for reviews in reviews_by_user.values()]
    print(f"✓ Assigned reviews:")
    print(f"  Min: {min(review_counts)}, Max: {max(review_counts)}, Avg: {sum(review_counts)/len(review_counts):.1f}")
    print()
    
    # Load progress
    progress = load_progress()
    created_review_ids = {entry["review_id"] for entry in progress.get("created_reviews", [])}
    
    # Initialize rate limiters
    meal_query_limiter = RateLimiter(MEAL_QUERY_RATE)
    login_limiter = RateLimiter(LOGIN_RATE)
    review_create_limiter = RateLimiter(REVIEW_CREATE_RATE)
    
    # Process reviews by user
    total_success = 0
    total_fail = 0
    
    async with httpx.AsyncClient() as client:
        for i, (backend_user_id, reviews) in enumerate(reviews_by_user.items()):
            # Find original user ID and email
            original_user_id = None
            for orig_id, back_id in user_mapping.items():
                if back_id == backend_user_id:
                    original_user_id = orig_id
                    break
            
            user_email = email_by_original_id.get(original_user_id) if original_user_id else None
            
            if not user_email:
                print(f"⚠ Could not find email for user {backend_user_id}, skipping")
                total_fail += len(reviews)
                continue
            
            success, fail = await process_user_reviews(
                client, backend_user_id, user_email, reviews, i, len(reviews_by_user),
                meal_query_limiter, login_limiter, review_create_limiter, progress
            )
            
            total_success += success
            total_fail += fail
            
            # Save progress every 10 users
            if (i + 1) % 10 == 0:
                save_progress(progress)
                print(f"\n  Progress saved ({i + 1}/{len(reviews_by_user)} users)")
    
    # Final save
    save_progress(progress)
    
    # Print summary
    print()
    print("=" * 60)
    print("REVIEW POPULATION COMPLETE")
    print("=" * 60)
    print(f"Total reviews: {len(all_reviews)}")
    print(f"Successfully created: {total_success}")
    print(f"Failed: {total_fail}")
    print()
    print(f"✓ Progress saved to: {PROGRESS_FILE}")
    print()


if __name__ == "__main__":
    asyncio.run(main())

