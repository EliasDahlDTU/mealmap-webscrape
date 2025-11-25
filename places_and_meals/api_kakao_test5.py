import time
import requests
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ==== CONFIG ==== #
KAKAO_REST_API_KEY = os.getenv("KAKAO_REST_API_KEY")

GRID_CENTERS = [
    {"y": 36.369837, "x": 127.353992},
    {"y": 36.369837, "x": 127.362987},
    {"y": 36.369837, "x": 127.371981},
    {"y": 36.369837, "x": 127.380976},
    {"y": 36.365618, "x": 127.353992},
    {"y": 36.365618, "x": 127.362987},
    {"y": 36.365618, "x": 127.371981},
    {"y": 36.365618, "x": 127.380976},
    {"y": 36.361399, "x": 127.353992},
    {"y": 36.361399, "x": 127.362987},
    {"y": 36.361399, "x": 127.371981},
    {"y": 36.361399, "x": 127.380976},
    {"y": 36.357180, "x": 127.353992},
    {"y": 36.357180, "x": 127.362987},
    {"y": 36.357180, "x": 127.371981},
    {"y": 36.357180, "x": 127.380976},
]

RADIUS = 1200        # meters
QUERIES = [
    "맛집",      # good restaurant/food place
    "카페",      # café
]
MAX_PAGES = 3        # how many pages of places to pull (15 per page)
SLEEP_BETWEEN_REQUESTS = 0.3
# ================= #


def fetch_places_keyword(query: str, x: float, y: float, radius: int = 1200, max_pages: int = 3):
    """
    Fetch places from Kakao API using keyword search.
    """
    base_url = "https://dapi.kakao.com/v2/local/search/keyword.json"
    headers = {"Authorization": f"KakaoAK {KAKAO_REST_API_KEY}"}

    all_places = []
    seen_ids = set()

    for page in range(1, max_pages + 1):
        params = {
            "query": query,
            "x": x,
            "y": y,
            "radius": radius,
            "page": page,
            "size": 15,
        }
        resp = requests.get(base_url, headers=headers, params=params)
        resp.raise_for_status()
        data = resp.json()
        docs = data.get("documents", [])

        for d in docs:
            pid = d["id"]
            if pid not in seen_ids:
                seen_ids.add(pid)
                all_places.append(d)

        # stop if fewer than page size => no more pages
        if len(docs) < 15:
            break

        time.sleep(SLEEP_BETWEEN_REQUESTS)

    return all_places


def fetch_menu(place_id: str):
    """
    Fetch menu items from Kakao place API.
    """
    url = f"https://place-api.map.kakao.com/places/panel3/{place_id}"
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://place.map.kakao.com",
        "Referer": f"https://place.map.kakao.com/{place_id}",
        "pf": "web",
        "appversion": "6.6.0",
    }

    resp = requests.get(url, headers=headers)
    resp.raise_for_status()
    data = resp.json()

    try:
        items = data["menu"]["menus"]["items"]
    except KeyError:
        return []

    return [
        {
            "product_id": item.get("product_id"),
            "name": item.get("name"),
            "price": item.get("price"),
        }
        for item in items
    ]


def main():
    total_queries = len(GRID_CENTERS) * len(QUERIES)
    print(f"Fetching places from {len(GRID_CENTERS)} grid centers with {len(QUERIES)} search terms each...")
    print(f"Total queries: {total_queries}\n")
    
    all_places = []
    seen_place_ids = set()
    query_count = 0
    
    # Query each grid center with each search term
    for i, center in enumerate(GRID_CENTERS, 1):
        print(f"  Grid {i}/{len(GRID_CENTERS)}: ({center['y']}, {center['x']})")
        
        for query in QUERIES:
            query_count += 1
            places = fetch_places_keyword(query, center["x"], center["y"], RADIUS, MAX_PAGES)
            
            # Add places, removing duplicates by ID
            for p in places:
                pid = p["id"]
                if pid not in seen_place_ids:
                    seen_place_ids.add(pid)
                    all_places.append(p)
            
            print(f"    [{query_count}/{total_queries}] '{query}': Found {len(places)} places (total unique: {len(all_places)})")
            time.sleep(SLEEP_BETWEEN_REQUESTS)
    
    print(f"\nTotal unique places found: {len(all_places)}\n")
    print("Fetching menus...\n")
    
    restaurants_with_menu = 0
    
    for p in all_places:
        place_id = p["id"]
        name = p["place_name"]

        menu_items = fetch_menu(place_id)
        time.sleep(SLEEP_BETWEEN_REQUESTS)

        # Filter: only process restaurants that have menu items
        if not menu_items:
            continue

        restaurants_with_menu += 1
        print(f"{name}:")
        for item in menu_items:
            price = item["price"]
            if price is None or price < 0:
                line = f"- {item['name']}"
            else:
                line = f"- {item['name']} ({price}원)"
            print("  " + line)
        print()  # blank line between restaurants

    print(f"Found {len(all_places)} restaurants, {restaurants_with_menu} of which had items listed on their menus")


if __name__ == "__main__":
    if not KAKAO_REST_API_KEY or KAKAO_REST_API_KEY.startswith("YOUR_"):
        raise SystemExit("Edit the script and set KAKAO_REST_API_KEY to your real REST key.")
    main()

