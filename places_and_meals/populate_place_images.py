"""
Script to populate place images from Kakao Maps API.
1. Fetches all places from Railway database
2. Matches by exact coordinates with places_translated.json
3. Gets Kakao place_id from JSON
4. Fetches first photo from Kakao Maps API
5. Uploads image to database using PUT /places/{place_id}
"""

import json
import httpx
import asyncio
import requests
import math
import io
from pathlib import Path
from time import time
from typing import Optional
from urllib.parse import urlparse
from PIL import Image, ImageOps

# Configuration
BASE_URL = "https://mealmap-production.up.railway.app"
AUTH_EMAIL = "elias@t.com"
AUTH_PASSWORD = "1234567"

# File paths
PLACES_TRANSLATED_FILE = "places_translated.json"  # Has place_id (Kakao ID) and coordinates

# Rate limiting
REQUESTS_PER_SECOND = 2  # Conservative rate for Kakao API
TIMEOUT_SECONDS = 30.0

# Kakao API headers
KAKAO_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://place.map.kakao.com",
    "Referer": "https://place.map.kakao.com/",
    "pf": "web",
    "appversion": "6.6.0",
}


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


async def fetch_place_by_coordinates(
    client: httpx.AsyncClient, 
    token: str, 
    lat: float, 
    lng: float
) -> Optional[dict]:
    """
    Fetch a single place from database by exact coordinates (1:1 matching).
    Uses a small radius search and finds the closest match.
    """
    radius = 100  # 100 meters - should only match the exact place
    
    response = await client.get(
        f"{BASE_URL}/places",
        params={
            "lat": lat,
            "long": lng,
            "radius_meters": radius,
            "page": 1,
            "page_size": 50
        },
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT_SECONDS
    )
    
    if response.status_code != 200:
        return None
    
    data = response.json()
    places = data.get("results", [])
    
    if not places:
        return None
    
    # Find the closest match by distance
    closest_place = None
    min_distance = float('inf')
    
    for place in places:
        place_lat = place["latitude"]
        place_lng = place["longitude"]
        # Calculate distance in meters (simplified)
        distance = math.sqrt(
            (place_lat - lat) ** 2 + (place_lng - lng) ** 2
        ) * 111000  # Rough conversion to meters
        
        if distance < min_distance:
            min_distance = distance
            closest_place = place
    
    if closest_place and min_distance < 50:  # Within 50 meters
        return {
            "id": closest_place["id"],
            "name": closest_place["name"],
            "latitude": closest_place["latitude"],
            "longitude": closest_place["longitude"],
            "image_count": closest_place.get("image_count", 0)
        }
    
    return None


def select_main_photo_url(data: dict) -> Optional[str]:
    """
    From the JSON returned by /places/tab/photos/{place_id}?page=1,
    pick the 'main' photo as the one with the smallest photo_id.
    """
    photos = data.get("photos", [])
    
    # If Kakao ever returns a dict here, normalize to list
    if isinstance(photos, dict):
        photos = list(photos.values())
    
    if not photos:
        return None
    
    # Filter to entries that actually have a numeric photo_id
    with_ids = [p for p in photos if isinstance(p.get("photo_id"), int)]
    
    if with_ids:
        # smallest photo_id = oldest/main
        chosen = min(with_ids, key=lambda p: p["photo_id"])
    else:
        # fallback: just first photo
        chosen = photos[0]
    
    return chosen.get("url")


def fetch_kakao_photo_url(kakao_place_id: str) -> Optional[str]:
    """
    Fetch first photo URL from Kakao Maps API for a place.
    """
    url = f"https://place-api.map.kakao.com/places/tab/photos/{kakao_place_id}?page=1"
    
    try:
        resp = requests.get(url, headers=KAKAO_HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return select_main_photo_url(data)
    except Exception as e:
        print(f"    ⚠ Kakao API error: {e}")
        return None


def convert_to_jpeg(image_bytes: bytes) -> bytes:
    """
    Convert any image format (including PNG) to JPEG using PIL/Pillow.
    Handles transparency by using white background.
    """
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            # Normalize orientation based on EXIF
            img = ImageOps.exif_transpose(img)
            
            # Convert to RGB (PIL handles transparency automatically with convert)
            if img.mode in ("RGBA", "LA", "P"):
                # Create white background for transparent images
                if img.mode == "P":
                    img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
                img = bg
            else:
                # Convert other modes to RGB
                img = img.convert("RGB")
            
            # Save as JPEG with optimized compression (minimal quality loss)
            # quality=80: Good balance - minimal visible loss, ~15-20% smaller than quality=85
            # optimize=True: Optimizes Huffman tables for better compression
            # progressive=True: Creates progressive JPEG (better compression, loads faster)
            output = io.BytesIO()
            img.save(
                output, 
                format="JPEG", 
                quality=80,  # 80 provides excellent quality with better compression than 85
                optimize=True,  # Optimize Huffman tables for better compression
                progressive=True  # Progressive JPEG for better compression and faster perceived loading
            )
            return output.getvalue()
    except Exception as e:
        raise Exception(f"Failed to convert image to JPEG: {e}")


def download_image_bytes(image_url: str) -> Optional[bytes]:
    """
    Download image from URL, convert to JPEG, and return bytes.
    
    Uses curl-like headers to ensure we get the actual image instead of HTML redirect pages.
    """
    session = requests.Session()
    # Use curl-like headers to match what curl sends
    session.headers.update({
        "User-Agent": "curl/7.68.0",  # Match curl's user agent
        "Accept": "*/*",  # curl's default accept header
    })
    
    try:
        # First attempt: get the URL directly with curl-like headers
        response = session.get(
            image_url,
            timeout=10,
            stream=True,
            allow_redirects=True
        )
        response.raise_for_status()

        raw_bytes = response.content
        
        # Check if we got a PNG by magic bytes (PNG starts with \x89PNG\r\n\x1a\n)
        if len(raw_bytes) >= 8 and raw_bytes[:8] == b'\x89PNG\r\n\x1a\n':
            # We got a PNG directly! Convert it.
            try:
                jpeg_bytes = convert_to_jpeg(raw_bytes)
                print(f"    ✓ Converted PNG to JPEG ({len(jpeg_bytes)} bytes)")
                return jpeg_bytes
            except Exception as e:
                print(f"    ⚠ Failed to convert PNG to JPEG: {e}")
                return None
        
        # Check if we got a JPEG by magic bytes (JPEG starts with \xff\xd8\xff)
        if len(raw_bytes) >= 3 and raw_bytes[:3] == b'\xff\xd8\xff':
            # We got a JPEG directly!
            try:
                jpeg_bytes = convert_to_jpeg(raw_bytes)
                print(f"    ✓ Processed JPEG ({len(jpeg_bytes)} bytes)")
                return jpeg_bytes
            except Exception as e:
                print(f"    ⚠ Failed to process JPEG: {e}")
                return None

        # If we got HTML (likely a redirect page), try with browser-like headers
        content_type = response.headers.get("content-type", "").lower()
        if not content_type.startswith("image/") and len(raw_bytes) < 2000:
            print(f"    ⚠ Got HTML instead of image, trying with browser headers...")
            
            # Try again with browser-like headers (sometimes servers check this)
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://place.map.kakao.com/",
            })
            
            response = session.get(
                image_url,
                timeout=10,
                stream=True,
                allow_redirects=True
            )
            response.raise_for_status()
            raw_bytes = response.content
            
            # Check again if we got an image
            if len(raw_bytes) >= 8 and raw_bytes[:8] == b'\x89PNG\r\n\x1a\n':
                try:
                    jpeg_bytes = convert_to_jpeg(raw_bytes)
                    print(f"    ✓ Converted PNG to JPEG ({len(jpeg_bytes)} bytes)")
                    return jpeg_bytes
                except Exception as e:
                    print(f"    ⚠ Failed to convert PNG to JPEG: {e}")
                    return None

        # Try to convert whatever we got (might be an image with wrong content-type)
        try:
            jpeg_bytes = convert_to_jpeg(raw_bytes)
            print(f"    ✓ Converted to JPEG ({len(jpeg_bytes)} bytes)")
            return jpeg_bytes
        except Exception as e:
            # If conversion fails, log details
            content_type = response.headers.get("content-type", "").lower()
            print(f"    ⚠ Failed to convert image: {e}")
            print(f"      URL: {image_url}")
            print(f"      Content-Type: {content_type or '(not set)'}")
            print(f"      Content-Length: {len(raw_bytes)}")
            
            # Show preview for debugging
            preview = raw_bytes[:200]
            try:
                text_preview = preview.decode("utf-8", errors="ignore")
                if text_preview.strip():
                    print(f"      Content preview: {text_preview[:100]}...")
            except Exception:
                print(f"      Content preview: (binary, {len(raw_bytes)} bytes)")
            
            return None

    except Exception as e:
        print(f"    ⚠ Image download error: {e}")
        print(f"      URL: {image_url}")
        return None
    finally:
        session.close()


async def upload_place_image(
    client: httpx.AsyncClient,
    place_uuid: str,
    image_bytes: bytes,
    token: str,
    rate_limiter: RateLimiter
) -> tuple[bool, Optional[str]]:
    """Upload image to place using PUT /places/{place_id} endpoint"""
    await rate_limiter.wait()
    
    try:
        # httpx multipart form data for file upload
        files = {
            "add_images": ("image.jpg", image_bytes, "image/jpeg")
        }
        
        response = await client.put(
            f"{BASE_URL}/places/{place_uuid}",
            files=files,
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


async def process_place(
    client: httpx.AsyncClient,
    original_place: dict,
    db_place: dict,
    token: str,
    rate_limiter: RateLimiter,
    place_index: int,
    total_places: int
) -> tuple[bool, str]:
    """
    Process a single place: fetch photo from Kakao, download, and upload to database.
    """
    korean_name = original_place["name"]
    db_name = db_place["name"]
    place_uuid = db_place["id"]
    kakao_place_id = original_place.get("place_id")
    
    print(f"\n[{place_index + 1}/{total_places}] {korean_name}")
    print(f"  DB: {db_name} (UUID: {place_uuid})")
    print(f"  Current images: {db_place.get('image_count', 0)}")
    
    # Skip if already has images
    if db_place.get("image_count", 0) > 0:
        return (True, "Skipped (already has images)")
    
    # Check if we have Kakao place_id
    if not kakao_place_id:
        return (False, "No Kakao place_id in JSON")
    
    # Fetch photo URL from Kakao
    print(f"  Fetching photo from Kakao (place_id: {kakao_place_id})...")
    photo_url = fetch_kakao_photo_url(kakao_place_id)
    
    if not photo_url:
        return (False, "No photo found on Kakao Maps")
    
    print(f"  ✓ Found photo URL")
    
    # Download image
    print(f"  Downloading image...")
    image_bytes = download_image_bytes(photo_url)
    
    if not image_bytes:
        return (False, "Failed to download image")
    
    print(f"  ✓ Downloaded {len(image_bytes)} bytes")
    
    # Upload to database
    print(f"  Uploading to database...")
    success, error = await upload_place_image(client, place_uuid, image_bytes, token, rate_limiter)
    
    if success:
        print(f"  ✓ Image uploaded successfully")
        return (True, "Image uploaded successfully")
    else:
        print(f"  ⚠ Upload failed: {error}")
        return (False, f"Upload failed: {error}")


async def main():
    """Main function"""
    print("=" * 60)
    print("POPULATE PLACE IMAGES FROM KAKAO MAPS")
    print("=" * 60)
    
    # Load places_translated.json
    print(f"\nLoading {PLACES_TRANSLATED_FILE}...")
    with open(PLACES_TRANSLATED_FILE, "r", encoding="utf-8") as f:
        all_original_places = json.load(f)
    print(f"✓ Loaded {len(all_original_places)} places from JSON")
    
    # Create mapping from coordinates to original place data
    original_places_map = {}
    for place in all_original_places:
        key = (
            round(place["latitude"], 6),
            round(place["longitude"], 6)
        )
        original_places_map[key] = place
    
    # Initialize HTTP client
    async with httpx.AsyncClient() as client:
        # Authenticate
        token = await get_auth_token(client)
        
        # Create rate limiter
        rate_limiter = RateLimiter(REQUESTS_PER_SECOND)
        
        # Process each place
        processed = 0
        successful = 0
        skipped = 0
        failed = 0
        
        for idx, (coord_key, original_place) in enumerate(original_places_map.items()):
            # Fetch the exact place by coordinates (1:1 match)
            db_place = await fetch_place_by_coordinates(
                client, 
                token, 
                original_place["latitude"], 
                original_place["longitude"]
            )
            
            if not db_place:
                print(f"\n[{idx + 1}/{len(original_places_map)}] ⚠ Place not found in database: {original_place['name']}")
                failed += 1
                continue
            
            success, message = await process_place(
                client,
                original_place,
                db_place,
                token,
                rate_limiter,
                idx,
                len(original_places_map)
            )
            
            processed += 1
            if "Skipped" in message:
                skipped += 1
            elif success:
                successful += 1
            else:
                failed += 1
        
        print(f"\n{'='*60}")
        print("FINAL RESULTS")
        print(f"{'='*60}")
        print(f"  Total processed: {processed}")
        print(f"  Successful: {successful}")
        print(f"  Skipped: {skipped}")
        print(f"  Failed: {failed}")
        print(f"{'='*60}")


if __name__ == "__main__":
    asyncio.run(main())

