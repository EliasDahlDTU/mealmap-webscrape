# Database Population Plan - Users & Reviews

## Overview

This document outlines the plan to populate the Railway database with:
1. **100 fake users** (from `fake_users.json`)
2. **1500 reviews** (from `generated_reviews.json`) linked to existing meals

**Important:** The 500 meals selected for reviews must all have prices (not null, not False, and > 0). This is already handled in `batch_review_generator.py` which filters meals before generating reviews.

## Prerequisites

### Files Required
- ✅ `webscrape_pipeline/reviews/fake_users.json` - 100 fake users with names, emails, personalities
- ✅ `webscrape_pipeline/reviews/generated_reviews.json` - 1500 reviews with meal names, ratings, text, tags, images
- ✅ `webscrape_pipeline/places_and_meals/meals_translated.json` - Reference for meal names (for matching)

### Environment Variables (.env)
```env
# Railway API
RAILWAY_API_URL=https://mealmap-production.up.railway.app
RAILWAY_EMAIL=elias@t.com
RAILWAY_PASSWORD=1234567

# Google Images (already set up)
GOOGLE_API_KEY=your_key
GOOGLE_CSE_ID=your_id

# OpenAI (for any fallback generation)
OPENAI_API_KEY=your_key
```

## API Endpoints We'll Use

### Authentication
- `POST /auth/register` - Register new users
  - Body: `email`, `password`, `first_name`, `last_name`
  - Returns: `{id: uuid}`

- `POST /auth/token` - Login to get auth token
  - Body: `username` (email), `password`
  - Returns: `{access_token: string, token_type: "bearer"}`

### Meals (Query Existing)
- `GET /meals` - List meals with filters
  - Query params: `name` (exact/partial match), `page`, `page_size` (max 50)
  - Returns: `{results: [{id, name, place_id, ...}], total_items, ...}`

### Reviews (Create)
- `POST /reviews` - Create review
  - Body (multipart/form-data):
    - `rating` (1-5) *
    - `meal_id` (uuid) OR `place_id` + `meal_name` *
    - `text` (optional, max 10000 chars)
    - `waiting_time_minutes` (optional)
    - `price` (optional)
    - `is_vegan`, `is_halal`, `is_vegetarian`, `is_spicy`, `is_gluten_free`, `is_dairy_free`, `is_nut_free` ("yes"/"no"/"unspecified")
    - `images` (array of files, max 5)
  - Returns: `{id: uuid}`

## Step-by-Step Plan

### Phase 1: User Registration

**Goal:** Register all 100 users from `fake_users.json`

**Process:**
1. Load `fake_users.json`
2. For each user:
   - Generate a password (or use a default like "password123")
   - Call `POST /auth/register` with:
     - `email`: from JSON
     - `password`: generated/default
     - `first_name`: from JSON
     - `last_name`: from JSON
   - Save mapping: `{original_user_id: backend_user_id}` for later use
3. Save user mapping to `user_id_mapping.json` (for review linking)

**Rate Limiting:** 
- 2-4 requests/second (to avoid overwhelming server)
- Use async/await with semaphore

**Error Handling:**
- If user already exists (409?), skip or log
- Retry on 5xx errors (max 3 retries)
- Save progress periodically

---

### Phase 2: Review Population

**Goal:** Create 1500 reviews linked to existing meals

**Process:**
1. Load `generated_reviews.json` (structure: `{meal_name: [reviews]}`)
2. Load `user_id_mapping.json` (from Phase 1)
3. Flatten reviews: Convert `{meal_name: [reviews]}` to flat list with meal_name attached
4. Assign users to reviews:
   - **Strategy:** Each of the 100 users writes exactly 15 reviews (100 users × 15 reviews = 1500 reviews)
   - Shuffle all reviews, then assign round-robin: user 0 gets reviews 0-14, user 1 gets reviews 15-29, etc.
   - Save assignment: `{review_index: user_id}` or attach `user_id` directly to each review object
5. For each review:
   - **Find meal in DB:**
     - Query `GET /meals?name={meal_name}&page_size=50`
     - Match by exact name (case-insensitive)
     - If multiple matches, pick first or most popular (highest review_count)
     - If no match, log warning and skip (or create meal? - discuss)
   - **Get user token:**
     - Login as the review's assigned user: `POST /auth/token`
     - Get `access_token` for authentication
   - **Download image (if exists):**
     - If `review.image_url` exists:
       - Download image from Google Images URL
       - Convert to JPEG if needed
       - Prepare as file for upload
   - **Create review:**
     - Call `POST /reviews` with:
       - `rating`: from review
       - `meal_id`: from DB query
       - `text`: from review
       - `waiting_time_minutes`: from review
       - `is_vegan`, `is_halal`, etc.: from review.tags
       - `images`: downloaded image file (if available)
     - Authenticate with user's token

**Rate Limiting:**
- 2-3 requests/second (reviews are heavier than user registration)
- Separate rate limiters for:
  - Meal queries
  - User logins
  - Review creation

**Error Handling:**
- Meal not found: Log and skip (or create meal?)
- Image download fails: Continue without image
- Review creation fails: Log error, retry once, then skip
- Save progress every 50 reviews

---

## Data Structures

### fake_users.json Structure
```json
[
  {
    "id": "uuid",
    "email": "fname+lname@gmail.com",
    "first_name": "John",
    "last_name": "Doe",
    "primary_personality": "genz_bro",
    "secondary_personality": "high_emotion",
    "personality_display": "Gen Z Bro + High-Emotion Person",
    "is_mixed": true,
    ...
  }
]
```

### generated_reviews.json Structure
```json
{
  "Meal Name 1": [
    {
      "review_text": "...",
      "star_rating": 4,
      "wait_time_minutes": 12,
      "personality": "genz_bro",
      "secondary_personality": "high_emotion",
      "personality_display": "Gen Z Bro + High-Emotion Person",
      "tags": {
        "is_spicy": "yes",
        "is_vegan": "no",
        ...
      },
      "image_url": "https://..."
    }
  ],
  "Meal Name 2": [...]
}
```

**Note:** Reviews are grouped by meal name. Each review needs:
- A user assigned (from fake_users.json)
- A meal_id (queried from DB)
- Image downloaded from image_url (if exists)

## Data Flow

```
fake_users.json
    ↓
[Register Users] → user_id_mapping.json
    ↓
generated_reviews.json + user_id_mapping.json
    ↓
[For each review:]
    1. Assign user (round-robin or random from fake_users)
    2. GET /meals?name={meal_name} → meal_id
    3. POST /auth/token (as assigned user) → access_token
    4. Download image from image_url (if exists)
    5. POST /reviews (with meal_id, token, image) → review_id
```

## Key Challenges & Solutions

### Challenge 1: Meal Name Matching
**Problem:** Meal names in `generated_reviews.json` might not exactly match DB meal names.

**Solution:**
- Use case-insensitive matching
- Try exact match first
- If no match, try partial match (contains)
- If still no match, log and skip (or create meal with place_id?)

**Note:** Since `generated_reviews.json` was created from meals with prices, all meals in the DB should have prices. But we'll verify during meal lookup.

### Challenge 2: User Authentication Per Review
**Problem:** Each review needs to be created by its assigned user (different token per review).

**Solution:**
- **Batch by user:** Group reviews by assigned user_id
- Login once per user, cache token
- Process all reviews for user 1, then user 2, etc.
- This minimizes login calls (100 logins total, not 1500)

### Challenge 3: Image Downloads
**Problem:** Need to download images from Google Images URLs and upload as files.

**Solution:**
- Use `requests` to download image
- Convert to JPEG if needed (PIL)
- Save to BytesIO for multipart upload
- Handle failures gracefully (continue without image)

### Challenge 4: Rate Limiting
**Problem:** Don't overwhelm Railway server.

**Solution:**
- Use `RateLimiter` class (similar to `populate_place_images.py`)
- Separate limiters for different operations
- Use async/await for concurrency control

## Script Structure

### `populate_users.py`
- Load `fake_users.json`
- Register users via `POST /auth/register`
- Save `user_id_mapping.json`
- Progress tracking and error handling

### `populate_reviews.py`
- Load `generated_reviews.json`
- Load `user_id_mapping.json`
- Query meals from DB
- Download images
- Create reviews via `POST /reviews`
- Progress tracking and error handling

## Progress Tracking

- Save progress to JSON files:
  - `users_progress.json` - Which users registered successfully
  - `reviews_progress.json` - Which reviews created successfully
- Resume capability: Check progress files and skip already-done items

## Validation

After population:
- Query `GET /reviews` to verify count
- Spot-check random reviews for correctness
- Verify user-review linking
- Check image uploads

## Estimated Time

- **User Registration:** ~25-50 seconds (100 users @ 2-4 req/sec)
- **Review Creation:** ~8-12 minutes (1500 reviews @ 2-3 req/sec, including meal queries and image downloads)

**Total:** ~10-15 minutes

## Implementation Details

### populate_users.py Structure

```python
# Pseudo-code structure
1. Load fake_users.json
2. Initialize httpx.AsyncClient
3. RateLimiter(requests_per_second=3)
4. For each user:
   - POST /auth/register with email, password, first_name, last_name
   - Save {original_id: backend_id} to mapping
   - Handle errors (409 = already exists, skip)
5. Save user_id_mapping.json
```

**Key Functions:**
- `register_user(user_data) -> Optional[str]` - Returns backend user_id or None
- `save_user_mapping(mapping)` - Save progress

### populate_reviews.py Structure

```python
# Pseudo-code structure
1. Load generated_reviews.json
2. Load user_id_mapping.json
3. Flatten reviews: Convert {meal_name: [reviews]} to list
4. Assign users: Shuffle, then round-robin assign (15 per user)
5. Group reviews by user_id for batch processing
6. For each user:
   a. Login: POST /auth/token → get access_token
   b. For each review assigned to this user:
      - Query: GET /meals?name={meal_name} → meal_id
      - Download image from image_url (if exists)
      - POST /reviews with meal_id, rating, text, tags, image
7. Save progress periodically
```

**Key Functions:**
- `find_meal_id(meal_name, client, token) -> Optional[str]` - Query DB for meal
- `download_image(image_url) -> Optional[bytes]` - Download and convert to JPEG
- `create_review(review_data, meal_id, user_token, image_bytes, client) -> bool`
- `assign_users_to_reviews(reviews, users) -> Dict[user_id, List[reviews]]`

**Rate Limiters:**
- Meal queries: 3 req/sec
- User logins: 2 req/sec  
- Review creation: 2 req/sec

## Next Steps

1. ✅ Review this plan
2. Create `populate_users.py`
3. Test with 5 users
4. Create `populate_reviews.py`
5. Test with 10 reviews (1 user, 10 reviews)
6. Test with 30 reviews (2 users, 15 each)
7. Run full population
8. Validate results

