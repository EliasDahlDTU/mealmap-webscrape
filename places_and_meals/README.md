# Webscrape Pipeline 🚀

yo what's good! this folder is where all the magic happens - we're scraping korean restaurants from kakao maps, translating everything to english, classifying cuisines, and populating a whole database. it's a whole vibe fr.

## The Pipeline Flow (in order, don't skip steps bro)

### 1. **`api_kakao_export.py`** - The OG Scraper
This is where it all starts. Hits the Kakao Maps API and exports:
- `places.json` - All the restaurants with their korean names, coords, addresses, and kakao place_ids
- `meals.json` - All the menu items linked to those places

**Run this first** to get the raw data. Make sure you have your `KAKAO_REST_API_KEY` set up.

### 2. **`places_translate.py`** - English Translation Time
Takes `places.json` and uses OpenAI GPT to translate all the korean restaurant names to english. 
- Output: `places_translated.json` (keeps the OG file safe, we're not monsters)

### 3. **`meals_translate.py`** - Menu Translation
Same vibe but for menu items. Translates all the meal names from `meals.json`.
- Output: `meals_translated.json`

### 4. **`places_cuisinify.py`** - Cuisine Classification
Uses GPT-4o to classify each restaurant by cuisine type (italian, korean, japanese, etc.). 
- Reads: `places_translated.json`
- Output: `places_classified.json` (adds the `cuisine` field to each place)
- Tries really hard not to use "other" as a last resort (we're better than that)

**Note:** If some places are still "TODO" after running, there's `places_cuisinify_remaining.py` to clean up the stragglers.

### 5. **`populate_database.py`** - Database Population
This is where we actually put everything in the database. 
- Reads: `places_classified.json` and `meals_translated.json`
- Creates places first (because meals need place UUIDs)
- Then creates all the meals linked to their places
- Uses async requests with rate limiting (4 req/sec) so we don't crash the server
- Matches places by exact coordinates (100m radius, closest within 50m)

**Requirements:** 
- Database must be running (Railway or local)
- Auth credentials in the script
- Patience (this takes a while for 500+ places)

### 6. **`populate_place_images.py`** - Image Time 🖼️
Fetches images from Kakao Maps and uploads them to the database.
- Matches database places to `places_translated.json` by coordinates
- Gets the kakao `place_id` from JSON
- Hits Kakao's photo API to get the first/main photo
- Downloads the image (handles PNG/JPEG, HTML redirects, curl-like headers)
- Converts everything to JPEG with quality 80 (good compression, minimal loss)
- Uploads to database using PUT `/places/{place_id}`

**Pro tip:** Uses curl-like headers because kakao serves different content based on user-agent (they're sneaky like that).

### 7. **`clear_place_images.py`** - The Cleanup Script
Need to wipe all images from the database? This is your guy.
- Fetches all places with images
- Removes them using the PUT endpoint
- Has a safety confirmation (type "YES" to proceed)

## Test Scripts (for debugging, you know the drill)

- **`test_kakao_photos.py`** - Tests the kakao photo API endpoint. Feed it place IDs and it'll download images locally so you can inspect them.
- **`api_kakao_test*.py`** - Various test scripts for the kakao API (probably outdated, but kept for reference)

## Data Files

- **`places.json`** - Raw korean data from kakao
- **`places_translated.json`** - English translations + original data
- **`places_classified.json`** - Everything + cuisine classifications
- **`meals.json`** - Raw korean menu items
- **`meals_translated.json`** - English menu items

## Dependencies

```bash
pip install requests httpx openai pillow
```

## Environment Setup

You'll need:
- `KAKAO_REST_API_KEY` - For the kakao maps API
- OpenAI API key (set in your environment or in the scripts)
- Database credentials (Railway or local)

## Common Issues & Fixes

**"Connection refused"** - Database not running. Start it with `make run` in the mealmap folder.

**"Too many requests"** - Slow down bro. The rate limiter is there for a reason. If it's still too fast, lower `REQUESTS_PER_SECOND`.

**"Failed to convert to JPEG"** - Usually means you got HTML instead of an image. The script tries curl-like headers, but some URLs are just broken. Skip and move on.

**"Place not found in database"** - Coordinate matching failed. Check if the place exists and if coords match exactly.

## The Flow (TL;DR)

```
Kakao API → places.json + meals.json
    ↓
Translate → places_translated.json + meals_translated.json
    ↓
Classify → places_classified.json
    ↓
Populate DB → Places + Meals in database
    ↓
Get Images → Images uploaded to places
```

That's it bro. Run them in order, don't skip steps, and you'll be golden. If something breaks, check the error messages - they're pretty descriptive. Good luck! 🎉 

