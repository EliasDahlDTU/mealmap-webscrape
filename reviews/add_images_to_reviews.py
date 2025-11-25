"""
Add Images to Existing Reviews - Upload images to reviews that don't have them
Loads generated_reviews.json, finds reviews with image_url, and uploads them
"""

import json
import httpx
import asyncio
import os
import requests
import io
from pathlib import Path
from time import time
from typing import Optional, Dict, List
from dotenv import load_dotenv
from PIL import Image

load_dotenv()

# Configuration
BASE_URL = os.getenv("RAILWAY_API_URL", "https://mealmap-production.up.railway.app")
DEFAULT_PASSWORD = "12345678"

# Rate limiting
REVIEW_UPDATE_RATE = 2  # requests per second
IMAGE_DOWNLOAD_TIMEOUT = 10
TIMEOUT_SECONDS = 30.0

# File paths
GENERATED_REVIEWS_FILE = Path(__file__).parent / "generated_reviews.json"
USER_MAPPING_FILE = Path(__file__).parent / "user_id_mapping.json"
REVIEWS_PROGRESS_FILE = Path(__file__).parent / "reviews_progress.json"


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
    if REVIEWS_PROGRESS_FILE.exists():
        try:
            with open(REVIEWS_PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {"reviews_with_images": []}


def save_progress(progress: Dict):
    """Save progress to file"""
    with open(REVIEWS_PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump(progress, f, indent=2, ensure_ascii=False)


async def get_user_token(
    client: httpx.AsyncClient,
    email: str
) -> Optional[str]:
    """Login as user and get access token"""
    try:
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
        return None
    except:
        return None


def download_image(image_url: str) -> Optional[bytes]:
    """
    Download image from URL and convert to JPEG bytes.
    Returns None if download fails.
    """
    try:
        response = requests.get(image_url, timeout=IMAGE_DOWNLOAD_TIMEOUT, stream=True)
        response.raise_for_status()
        
        # Read image
        img_bytes = response.content
        
        # Convert to JPEG using PIL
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


async def add_image_to_review(
    client: httpx.AsyncClient,
    review_id: str,
    image_bytes: bytes,
    user_token: str,
    rate_limiter: RateLimiter
) -> bool:
    """
    Add image to existing review via PUT /reviews/{review_id}
    """
    await rate_limiter.wait()
    
    try:
        files = {
            "add_images": ("image.jpg", image_bytes, "image/jpeg")
        }
        
        response = await client.put(
            f"{BASE_URL}/reviews/{review_id}",
            files=files,
            headers={"Authorization": f"Bearer {user_token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        return response.status_code == 200
    except Exception as e:
        print(f"    ⚠ Error adding image: {e}")
        return False


async def find_review_id(
    client: httpx.AsyncClient,
    meal_name: str,
    user_id: str,
    token: str,
    review_text: str
) -> Optional[str]:
    """
    Find review ID by querying reviews and matching by meal_name, user_id, and text.
    """
    try:
        response = await client.get(
            f"{BASE_URL}/reviews",
            params={
                "meal_name": meal_name,
                "user_id": user_id,
                "page": 1,
                "page_size": 50
            },
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code != 200:
            return None
        
        data = response.json()
        reviews = data.get("results", [])
        
        # Try to match by text (first 50 chars for quick matching)
        text_prefix = review_text[:50].strip()
        for review in reviews:
            if review.get("text", "").startswith(text_prefix):
                return review.get("id")
        
        # If no match, return first review for this meal/user
        if reviews:
            return reviews[0].get("id")
        
        return None
    except:
        return None


async def main():
    """Main function"""
    print("=" * 60)
    print("ADD IMAGES TO EXISTING REVIEWS")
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
    
    # Load user mapping
    if not USER_MAPPING_FILE.exists():
        print(f"❌ Error: {USER_MAPPING_FILE} not found!")
        return
    
    with open(USER_MAPPING_FILE, 'r', encoding='utf-8') as f:
        user_mapping = json.load(f)
    
    # Load fake users for emails
    with open(Path(__file__).parent / "fake_users.json", 'r', encoding='utf-8') as f:
        fake_users = json.load(f)
    
    email_by_original_id = {user.get("id"): user.get("email") for user in fake_users}
    
    # Load progress
    progress = load_progress()
    processed_reviews = set(progress.get("reviews_with_images", []))
    
    # Flatten reviews and find ones with images
    reviews_with_images = []
    for meal_name, reviews in reviews_by_meal.items():
        for review in reviews:
            image_url = review.get("image_url")
            if image_url and image_url not in processed_reviews:
                reviews_with_images.append({
                    "meal_name": meal_name,
                    "review": review,
                    "image_url": image_url
                })
    
    print(f"✓ Found {len(reviews_with_images)} reviews with image URLs")
    print()
    
    if not reviews_with_images:
        print("No reviews with images to process!")
        return
    
    rate_limiter = RateLimiter(REVIEW_UPDATE_RATE)
    success_count = 0
    fail_count = 0
    
    async with httpx.AsyncClient() as client:
        for i, item in enumerate(reviews_with_images):
            meal_name = item["meal_name"]
            review = item["review"]
            image_url = item["image_url"]
            
            print(f"[{i+1}/{len(reviews_with_images)}] Processing review for '{meal_name}'...")
            
            # Find which user this review belongs to
            # We need to match this somehow - for now, we'll need to query all reviews
            # This is a bit complex, so we might need to track review_id during creation
            
            print(f"  ⚠ Note: Need review_id to add image. This requires matching review in database.")
            print(f"  ⚠ Skipping for now - would need review_id from populate_reviews.py")
            fail_count += 1
            
            # TODO: This would need review_id saved during review creation
            # For now, this script is a template that shows the approach
    
    print()
    print("=" * 60)
    print("IMAGE ADDITION COMPLETE")
    print("=" * 60)
    print(f"Total reviews with images: {len(reviews_with_images)}")
    print(f"Successfully added: {success_count}")
    print(f"Failed: {fail_count}")
    print()
    print("Note: To use this script, populate_reviews.py needs to save review_ids")
    print("when creating reviews, then we can match them back to add images.")
    print()


if __name__ == "__main__":
    asyncio.run(main())

