"""
Script to clear/remove all images from places in the database.
Fetches all places, gets their image IDs, and removes them using PUT /places/{place_id}
"""

import httpx
import asyncio
import math
from time import time
from typing import Optional, Dict, List

# Configuration
BASE_URL = "https://mealmap-production.up.railway.app"
AUTH_EMAIL = "elias@t.com"
AUTH_PASSWORD = "1234567"

# Rate limiting
REQUESTS_PER_SECOND = 4
TIMEOUT_SECONDS = 30.0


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


async def get_auth_token(client: httpx.AsyncClient) -> str:
    """Login and get authentication token"""
    print("Logging in...")
    response = await client.post(
        f"{BASE_URL}/auth/token",
        json={"email": AUTH_EMAIL, "password": AUTH_PASSWORD},
        headers={"Content-Type": "application/json"},
        timeout=30.0
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"✓ Logged in successfully")
        return data["access_token"]
    else:
        raise Exception(f"Failed to authenticate: {response.text}")


async def fetch_all_places(client: httpx.AsyncClient, token: str) -> list[dict]:
    """
    Fetch all places from database API.
    Returns list of places with their image IDs.
    """
    print("Fetching all places from database...")
    all_places = []
    page = 1
    page_size = 50  # API maximum
    
    # Use a central location to get all places (KAIST area)
    lat, lng = 36.37, 127.35  # Approximate KAIST center
    radius = 50000  # 50km radius to get all places
    
    while True:
        response = await client.get(
            f"{BASE_URL}/places",
            params={
                "lat": lat,
                "long": lng,
                "radius_meters": radius,
                "page": page,
                "page_size": page_size
            },
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to fetch places: {response.status_code} - {response.text}")
        
        data = response.json()
        places = data.get("results", [])
        
        if not places:
            break
        
        all_places.extend(places)
        print(f"  Fetched {len(all_places)} places so far...")
        
        if page * page_size >= data.get("total_items", 0):
            break
        
        page += 1
    
    print(f"✓ Fetched {len(all_places)} total places from database")
    return all_places


async def get_place_details(client: httpx.AsyncClient, place_id: str, token: str) -> Optional[dict]:
    """
    Get detailed place information including image IDs.
    """
    response = await client.get(
        f"{BASE_URL}/places/{place_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT_SECONDS
    )
    
    if response.status_code == 200:
        return response.json()
    else:
        return None


async def remove_place_images(
    client: httpx.AsyncClient,
    place_id: str,
    image_ids: list[str],
    token: str,
    rate_limiter: RateLimiter
) -> tuple[bool, Optional[str]]:
    """
    Remove images from a place using PUT /places/{place_id} with remove_image_ids.
    """
    await rate_limiter.wait()
    
    if not image_ids:
        return (True, "No images to remove")
    
    try:
        # remove_image_ids should be a comma-separated string
        remove_ids_str = ",".join(str(img_id) for img_id in image_ids)
        
        # Use form data for PUT request
        data = {
            "remove_image_ids": remove_ids_str
        }
        
        response = await client.put(
            f"{BASE_URL}/places/{place_id}",
            data=data,
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            return True, None
        else:
            error_text = response.text[:300]
            return False, error_text
    except Exception as e:
        return False, str(e)


async def main():
    """Main function"""
    print("=" * 60)
    print("CLEAR ALL PLACE IMAGES FROM DATABASE")
    print("=" * 60)
    print("\n⚠ WARNING: This will remove ALL images from ALL places!")
    
    # Confirm before proceeding
    confirm = input("\nType 'YES' to confirm: ").strip()
    if confirm != "YES":
        print("Cancelled.")
        return
    
    # Initialize HTTP client
    async with httpx.AsyncClient() as client:
        # Authenticate
        token = await get_auth_token(client)
        
        # Fetch all places
        places = await fetch_all_places(client, token)
        
        # Filter to places that have images
        places_with_images = [p for p in places if p.get("image_count", 0) > 0]
        print(f"\nFound {len(places_with_images)} places with images (out of {len(places)} total)")
        
        if not places_with_images:
            print("No places with images to clear.")
            return
        
        # Create rate limiter
        rate_limiter = RateLimiter(REQUESTS_PER_SECOND)
        
        # Process each place
        processed = 0
        successful = 0
        failed = 0
        
        for idx, place in enumerate(places_with_images):
            place_id = place["id"]
            place_name = place["name"]
            image_count = place.get("image_count", 0)
            
            print(f"\n[{idx + 1}/{len(places_with_images)}] {place_name}")
            print(f"  Place ID: {place_id}")
            print(f"  Images to remove: {image_count}")
            
            # Get place details to get image IDs
            place_details = await get_place_details(client, place_id, token)
            
            if not place_details:
                print(f"  ⚠ Failed to get place details")
                failed += 1
                continue
            
            # Extract image IDs from the detailed response
            images = place_details.get("images", [])
            image_ids = [str(img["id"]) for img in images]
            
            if not image_ids:
                print(f"  ⏭ No images found (already cleared?)")
                processed += 1
                continue
            
            print(f"  Removing {len(image_ids)} images...")
            
            # Remove images
            success, error = await remove_place_images(
                client, place_id, image_ids, token, rate_limiter
            )
            
            processed += 1
            if success:
                print(f"  ✓ Images removed successfully")
                successful += 1
            else:
                print(f"  ⚠ Failed to remove images: {error}")
                failed += 1
        
        print(f"\n{'='*60}")
        print("FINAL RESULTS")
        print(f"{'='*60}")
        print(f"  Total processed: {processed}")
        print(f"  Successful: {successful}")
        print(f"  Failed: {failed}")
        print(f"{'='*60}")


if __name__ == "__main__":
    asyncio.run(main())

