"""
Script to populate the database with places and meals from places_classified.json and meals.json
Processes one place at a time with all its meals to handle UUID mapping correctly.
Uses async requests for better performance.
"""

import json
import httpx
import asyncio
from collections import defaultdict
from pathlib import Path
from time import time

# Configuration
BASE_URL = "https://mealmap-production.up.railway.app"
AUTH_EMAIL = "elias@t.com"  # Use existing test user or create new one
AUTH_PASSWORD = "1234567"

# File paths
PLACES_FILE = "places_classified.json"
MEALS_FILE = "meals_translated.json"

# Rate limiting settings
REQUESTS_PER_SECOND = 4  # Maximum requests per second (rate limiter)
MAX_CONCURRENT_MEALS = 7  # Number of meals to create concurrently per place
TIMEOUT_SECONDS = 30.0  # Request timeout (reasonable timeout)


class RateLimiter:
    """Simple rate limiter to ensure we don't exceed requests per second"""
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


async def get_auth_token(client: httpx.AsyncClient, email: str, password: str) -> str:
    """Login and get authentication token"""
    print(f"Logging in as {email}...")
    response = await client.post(
        f"{BASE_URL}/auth/token",
        json={"email": email, "password": password},
        headers={"Content-Type": "application/json"},
        timeout=30.0
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"✓ Logged in successfully (user_id: {data['user_id']})")
        return data["access_token"]
    else:
        # Try to register if login fails
        print(f"Login failed ({response.status_code}), attempting to register...")
        register_response = await client.post(
            f"{BASE_URL}/auth/register",
            json={
                "email": email,
                "password": password,
                "send_email": False
            },
            headers={"Content-Type": "application/json"},
            timeout=30.0
        )
        
        if register_response.status_code == 200:
            print(f"✓ Registered new user")
            # Now login
            login_response = await client.post(
                f"{BASE_URL}/auth/token",
                json={"email": email, "password": password},
                headers={"Content-Type": "application/json"},
                timeout=30.0
            )
            if login_response.status_code == 200:
                data = login_response.json()
                print(f"✓ Logged in successfully (user_id: {data['user_id']})")
                return data["access_token"]
        
        raise Exception(f"Failed to authenticate: {register_response.text if register_response.status_code != 200 else login_response.text}")


async def create_place(client: httpx.AsyncClient, place_data: dict, token: str, rate_limiter: RateLimiter) -> str:
    """Create a place and return its UUID"""
    form_data = {
        "name": place_data["name"],
        "latitude": str(place_data["latitude"]),
        "longitude": str(place_data["longitude"]),
    }
    
    if place_data.get("address"):
        form_data["address"] = place_data["address"]
    
    if place_data.get("cuisine") and place_data["cuisine"] != "TODO":
        form_data["cuisine"] = place_data["cuisine"]
    
    if place_data.get("test_id"):
        form_data["test_id"] = place_data["test_id"]
    
    # Note: images are not included in the current data, but can be added later
    
    # Rate limit
    await rate_limiter.wait()
    
    try:
        response = await client.post(
            f"{BASE_URL}/places",
            data=form_data,
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            result = response.json()
            return result["id"]
        else:
            error_msg = response.text[:200] if response.text else "No error message"
            raise Exception(f"Failed to create place '{place_data['name']}': {response.status_code} - {error_msg}")
    except httpx.TimeoutException:
        raise Exception(f"Timeout creating place '{place_data['name']}'")
    except httpx.RequestError as e:
        raise Exception(f"Request error creating place '{place_data['name']}': {str(e)}")


async def create_meal(client: httpx.AsyncClient, meal_data: dict, place_uuid: str, token: str, rate_limiter: RateLimiter) -> tuple[str, bool, str]:
    """Create a meal and return (meal_name, success, error_message)"""
    form_data = {
        "name": meal_data["meal_name"],
        "place_id": place_uuid,
    }
    
    if meal_data.get("price") is not None and meal_data["price"] is not None:
        form_data["price"] = str(meal_data["price"])
    
    if meal_data.get("test_id"):
        form_data["test_id"] = meal_data["test_id"]
    
    # Rate limit
    await rate_limiter.wait()
    
    try:
        response = await client.post(
            f"{BASE_URL}/meals",
            data=form_data,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/x-www-form-urlencoded"
            },
            timeout=TIMEOUT_SECONDS
        )
        
        if response.status_code == 200:
            return (meal_data["meal_name"], True, "")
        else:
            error_msg = response.text[:200] if response.text else "No error message"
            return (meal_data["meal_name"], False, f"{response.status_code}: {error_msg}")
    except httpx.TimeoutException:
        return (meal_data["meal_name"], False, "Timeout")
    except httpx.RequestError as e:
        return (meal_data["meal_name"], False, f"Request error: {str(e)[:100]}")
    except Exception as e:
        return (meal_data["meal_name"], False, f"Error: {str(e)[:100]}")


async def create_meals_batch(client: httpx.AsyncClient, meals: list, place_uuid: str, token: str, rate_limiter: RateLimiter, max_concurrent: int = 3):
    """Create meals in batches concurrently with rate limiting"""
    results = []
    
    async def create_meal_wrapper(meal_data):
        """Wrapper to create meal with rate limiter"""
        return await create_meal(client, meal_data, place_uuid, token, rate_limiter)
    
    # Process in batches
    for i in range(0, len(meals), max_concurrent):
        batch = meals[i:i + max_concurrent]
        tasks = [create_meal_wrapper(meal) for meal in batch]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in batch_results:
            if isinstance(result, Exception):
                results.append((None, False, f"Exception: {str(result)[:100]}"))
            else:
                results.append(result)
    
    return results


async def main():
    print("=" * 70)
    print("Database Population Script (Async)")
    print("=" * 70)
    
    # Load data
    print(f"\nLoading {PLACES_FILE}...")
    with open(PLACES_FILE, 'r', encoding='utf-8') as f:
        places = json.load(f)
    print(f"✓ Loaded {len(places)} places")
    
    print(f"\nLoading {MEALS_FILE}...")
    with open(MEALS_FILE, 'r', encoding='utf-8') as f:
        meals = json.load(f)
    print(f"✓ Loaded {len(meals)} meals")
    
    # Group meals by Kakao place_id
    print("\nGrouping meals by place...")
    meals_by_place = defaultdict(list)
    for meal in meals:
        kakao_place_id = meal["place_id"]
        meals_by_place[kakao_place_id].append(meal)
    print(f"✓ Found {len(meals_by_place)} unique places with meals")
    
    # Statistics
    places_created = 0
    places_failed = 0
    meals_created = 0
    meals_failed = 0
    
    # Create async client
    async with httpx.AsyncClient() as client:
        # Authenticate
        token = await get_auth_token(client, AUTH_EMAIL, AUTH_PASSWORD)
        
        # Create rate limiter
        rate_limiter = RateLimiter(REQUESTS_PER_SECOND)
        
        # Process each place with its meals
        print("\n" + "=" * 70)
        print("Creating places and meals...")
        print(f"Rate limiting: {REQUESTS_PER_SECOND} requests/second, {MAX_CONCURRENT_MEALS} meals per batch")
        print("=" * 70)
        
        for idx, place in enumerate(places, 1):
            kakao_place_id = place["place_id"]
            place_meals = meals_by_place.get(kakao_place_id, [])
            
            print(f"\n[{idx}/{len(places)}] {place['name']}")
            print(f"  Location: ({place['latitude']:.6f}, {place['longitude']:.6f})")
            print(f"  Cuisine: {place.get('cuisine', 'TODO')}")
            print(f"  Meals: {len(place_meals)}")
            
            try:
                # Create place
                print(f"  Creating place...", end=" ", flush=True)
                place_uuid = await create_place(client, place, token, rate_limiter)
                places_created += 1
                print(f"✓ (UUID: {place_uuid})")
                
                # Create meals for this place (async batch)
                if place_meals:
                    print(f"  Creating {len(place_meals)} meals (async, max {MAX_CONCURRENT_MEALS} concurrent)...")
                    results = await create_meals_batch(client, place_meals, place_uuid, token, rate_limiter, MAX_CONCURRENT_MEALS)
                    
                    # Count successes and failures
                    for meal_name, success, error_msg in results:
                        if success:
                            meals_created += 1
                        else:
                            meals_failed += 1
                            error_display = f" ({error_msg})" if error_msg else ""
                            print(f"    ✗ Failed to create meal '{meal_name}'{error_display}")
                    
                    # Print progress
                    successful = sum(1 for _, success, _ in results if success)
                    print(f"    ✓ Created {successful}/{len(place_meals)} meals")
                else:
                    print(f"  ⚠ No meals found for this place")
                    
            except Exception as e:
                places_failed += 1
                print(f"  ✗ Failed to create place: {e}")
                continue
            
            # Progress update every 10 places
            if idx % 10 == 0:
                print(f"\n  Progress: {idx}/{len(places)} places processed")
                print(f"  Stats: {places_created} places, {meals_created} meals created")
    
    # Final summary
    print("\n" + "=" * 70)
    print("Summary")
    print("=" * 70)
    print(f"Places created: {places_created}")
    print(f"Places failed: {places_failed}")
    print(f"Meals created: {meals_created}")
    print(f"Meals failed: {meals_failed}")
    print(f"Total places processed: {places_created + places_failed}/{len(places)}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())

