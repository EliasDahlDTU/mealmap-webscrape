"""
Fetch Google Images - Gets images from Google Images for meal reviews
Uses Google Custom Search API with "tripadvisor" suffix for casual/unprofessional images
"""

import requests
import os
import time
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()

# Google Custom Search API configuration
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CSE_ID = os.getenv("GOOGLE_CSE_ID")  # Custom Search Engine ID

GOOGLE_IMAGES_API_URL = "https://www.googleapis.com/customsearch/v1"

# Rate limiting (Google allows 100 requests per day for free tier)
REQUESTS_PER_SECOND = 1  # Be conservative with Google API


def fetch_google_images(query: str, num_images: int = 1) -> List[str]:
    """
    Fetch multiple image URLs from Google Images for a given query.
    
    Args:
        query: Search query (e.g., "Bulgogi Bibimbap")
        num_images: Number of images to fetch (max 10 per API call)
    
    Returns:
        List of image URLs (may be fewer than requested if not enough results)
    """
    if not GOOGLE_API_KEY or not GOOGLE_CSE_ID:
        print("⚠ Google API credentials not found. Set GOOGLE_API_KEY and GOOGLE_CSE_ID in .env")
        return []
    
    # Use the query as-is (no tripadvisor suffix)
    search_query = query
    
    all_image_urls = []
    start_index = 1
    max_per_request = 10  # Google API limit
    
    try:
        while len(all_image_urls) < num_images:
            # Calculate how many to request this time
            remaining = num_images - len(all_image_urls)
            num_to_request = min(remaining, max_per_request)
            
            params = {
                "key": GOOGLE_API_KEY,
                "cx": GOOGLE_CSE_ID,
                "q": search_query,
                "searchType": "image",
                "num": num_to_request,
                "start": start_index,
                "safe": "active",  # Safe search
                "imgSize": "large",  # Prefer larger images
                "imgType": "photo",  # Prefer photos over graphics
            }
            
            response = requests.get(GOOGLE_IMAGES_API_URL, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # Extract image URLs
            items = data.get("items", [])
            if not items:
                break  # No more results
            
            for item in items:
                image_url = item.get("link")
                if image_url:
                    all_image_urls.append(image_url)
                    if len(all_image_urls) >= num_images:
                        break
            
            # Check if there are more results
            if len(all_image_urls) >= num_images:
                break
            
            # Check if we've reached the end
            total_results = data.get("searchInformation", {}).get("totalResults", "0")
            try:
                total = int(total_results)
                if start_index + num_to_request > total:
                    break  # No more results available
            except (ValueError, TypeError):
                break
            
            start_index += num_to_request
            
            # Rate limiting
            time.sleep(1.0 / REQUESTS_PER_SECOND)
        
        return all_image_urls[:num_images]  # Return exactly the number requested
        
    except Exception as e:
        print(f"⚠ Error fetching Google images: {e}")
        return all_image_urls  # Return whatever we got so far


def fetch_first_google_image(query: str) -> Optional[str]:
    """
    Fetch the first image URL from Google Images for a given query.
    Convenience wrapper around fetch_google_images.
    
    Args:
        query: Search query (e.g., "Bulgogi Bibimbap")
    
    Returns:
        URL of the first image result, or None if not found
    """
    images = fetch_google_images(query, num_images=1)
    return images[0] if images else None


def test_google_image_search():
    """
    Test function to search for images.
    """
    print("=" * 60)
    print("GOOGLE IMAGES API TEST")
    print("=" * 60)
    
    # Check if credentials are set
    if not GOOGLE_API_KEY or not GOOGLE_CSE_ID:
        print("\n❌ Missing API credentials!")
        print("\nYou need to set these in your .env file:")
        print("  GOOGLE_API_KEY=your_api_key_here")
        print("  GOOGLE_CSE_ID=your_search_engine_id_here")
        print("\nSee GOOGLE_API_SETUP.md for detailed instructions.")
        print("\nQuick setup:")
        print("  1. Get API key from: https://console.cloud.google.com/")
        print("  2. Enable 'Custom Search API'")
        print("  3. Get CSE ID from: https://programmablesearchengine.google.com/")
        print("  4. Add both to .env file")
        return
    
    print(f"\n✓ API Key found: {GOOGLE_API_KEY[:10]}...")
    print(f"✓ CSE ID found: {GOOGLE_CSE_ID[:10]}...")
    
    query = input("\nEnter search query (or press Enter for example): ").strip()
    if not query:
        query = "Bulgogi Bibimbap"
        print(f"Using example query: {query}")
    
    num_images = input("How many images to fetch? (default 3): ").strip()
    num_images = int(num_images) if num_images else 3
    
    print(f"\n{'='*60}")
    print(f"Searching Google Images for: '{query}'")
    print(f"(Query will be: '{query} tripadvisor')")
    print(f"Fetching {num_images} image(s)...")
    print(f"{'='*60}\n")
    
    image_urls = fetch_google_images(query, num_images=num_images)
    
    if image_urls:
        print(f"\n✓ Found {len(image_urls)} image(s):")
        for i, url in enumerate(image_urls, 1):
            print(f"  {i}. {url}")
    else:
        print("\n❌ No images found")
        print("\nPossible issues:")
        print("  - API key invalid or Custom Search API not enabled")
        print("  - CSE ID incorrect")
        print("  - Daily quota exceeded (100 free searches/day)")
        print("  - Network error")


if __name__ == "__main__":
    test_google_image_search()

