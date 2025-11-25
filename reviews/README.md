# Reviews Pipeline - Fake Review Generation & Database Population

This folder contains everything needed to generate fake reviews and populate the Railway database with users and reviews.

## 📁 Files Overview

### Core Scripts

1. **`generate_fake_users.py`** - Creates 100 fake users
   - Generates names using GPT-4o-mini (50/50 male/female split)
   - Assigns personalities (80% chance of mixed personalities)
   - Saves to `fake_users.json`
   - **Run this FIRST** before anything else

2. **`batch_review_generator.py`** - Generates 1500 reviews for 500 meals
   - Loads meals with prices from `meals_translated.json`
   - Randomly selects 500 meals
   - Generates reviews using `review_populator.py`
   - Fetches images from Google Images (with "tripadvisor" suffix)
   - Saves to `generated_reviews.json`
   - **Run this SECOND** (after users are generated)

3. **`populate_users.py`** - Registers users to Railway database
   - Loads `fake_users.json`
   - Registers each user via `POST /auth/register`
   - Updates profile with first_name and last_name
   - Saves `user_id_mapping.json` (original_id → backend_id)
   - Saves progress to `users_progress.json`
   - **Run this THIRD** (after users are generated)

4. **`update_user_profiles.py`** - Updates existing users' profiles
   - Updates first_name and last_name for already-registered users
   - Useful if users were registered before profile update was added
   - Uses `password123` to login (the original registration password)

5. **`populate_reviews.py`** - Uploads reviews to Railway database
   - Loads `generated_reviews.json` and `user_id_mapping.json`
   - Assigns users to reviews (round-robin, ~15 per user)
   - Queries database for meal IDs by name
   - Downloads images from Google Images URLs
   - Creates reviews via `POST /reviews`
   - Saves progress to `reviews_progress.json`
   - **Run this LAST** (after users are registered and reviews are generated)

### Supporting Scripts

6. **`review_populator.py`** - Core review generation logic
   - Defines 20 personality types
   - Generates individual reviews using OpenAI (GPT-4o-mini)
   - Handles mixed personalities (50/50 blend)
   - Samples star ratings and review counts
   - Fetches images from Google Images

7. **`fetch_google_image.py`** - Google Images API integration
   - Fetches images from Google Custom Search API
   - Automatically appends "tripadvisor" to queries
   - Supports fetching multiple images
   - Requires `GOOGLE_API_KEY` and `GOOGLE_CSE_ID` in `.env`

### Test/Debug Scripts

8. **`test_review_generation.py`** - Test single review generation
   - Picks random user from `fake_users.json`
   - Generates one review for testing
   - Shows personality, star rating, text, tags, and image URL

9. **`test_star_distribution.py`** - Test star rating distribution
   - Samples many star ratings to verify distribution
   - Shows expected vs actual probabilities

10. **`review_distribution_viz.py`** - Visualize review distribution
    - Simulates review count distribution across meals
    - Shows average, median, min, max

### Data Files

- **`fake_users.json`** - 100 generated users (names, emails, personalities)
- **`generated_reviews.json`** - 1500 reviews grouped by meal name
- **`user_id_mapping.json`** - Maps original user IDs to backend UUIDs
- **`users_progress.json`** - Progress tracking for user registration
- **`reviews_progress.json`** - Progress tracking for review creation

### Documentation

- **`POPULATE_DB_PLAN.md`** - Detailed plan for database population
- **`GOOGLE_API_SETUP.md`** - Setup guide for Google Images API

## 🚀 Complete Workflow

### Step 1: Generate Users
```bash
python generate_fake_users.py
```
Creates `fake_users.json` with 100 users.

### Step 2: Generate Reviews
```bash
python batch_review_generator.py
```
Creates `generated_reviews.json` with 1500 reviews for 500 meals.
- Uses OpenAI API (costs money, takes time)
- Fetches images from Google Images
- Each meal gets 1-6 reviews (weighted towards 1-3)

### Step 3: Register Users
```bash
python populate_users.py
```
Registers all users to Railway database.
- Creates `user_id_mapping.json`
- Password: `12345678`
- Updates first_name and last_name automatically

### Step 4: Upload Reviews
```bash
python populate_reviews.py
```
Uploads all reviews to Railway database.
- Assigns users to reviews (round-robin)
- Queries meals from database
- Downloads and uploads images
- Takes ~10-15 minutes for 1500 reviews

## 🔧 Configuration

### Environment Variables (.env)
```env
# Railway API
RAILWAY_API_URL=https://mealmap-production.up.railway.app

# Google Images API
GOOGLE_API_KEY=your_key
GOOGLE_CSE_ID=your_search_engine_id

# OpenAI
OPENAI_API_KEY=your_key
```

### Key Settings

**Review Distribution:**
- 500 meals selected (must have prices)
- 1500 total reviews
- Each user writes ~15 reviews
- Review count per meal: heavily weighted towards 1-3, rarely 4-6

**Star Rating Probabilities:**
- 1-star: 10%
- 2-star: 10%
- 3-star: 20%
- 4-star: 30%
- 5-star: 30%

**Personality Mixing:**
- 80% chance of mixed personalities (two types blended 50/50)
- 20% chance of single personality

## 📊 Data Structures

### fake_users.json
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
    "is_mixed": true
  }
]
```

### generated_reviews.json
```json
{
  "Meal Name": [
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
  ]
}
```

### user_id_mapping.json
```json
{
  "original_user_id": "backend_uuid",
  ...
}
```

## 🎭 Personality Types

20 unique personality types defined in `review_populator.py`:
1. Fine Lady
2. Gen Z Bro
3. High-Emotion Person
4. Low-Emotion Person
5. Bad Speller
6. Kawaii UwU
7. Profanity Spammer
8. Food Critic
9. Health Nut
10. Time Traveler
11. Emo/Angsty
12. Boomer Facebook
13. Pretentious Hipster
14. Poet/Romantic
15. Mystical/Spiritual
16. Enthusiastic Foodie
17. Minimalist
18. Storyteller
19. Technical/Precise
20. Sarcastic/Witty

## ⚠️ Important Notes

1. **Meal Matching**: Reviews are matched to database meals by name (case-insensitive). If a meal isn't found, the review is skipped.

2. **Image Downloads**: Images are fetched from Google Images with "tripadvisor" suffix. If download fails, review continues without image.

3. **Rate Limiting**: All scripts have rate limiting to avoid overwhelming the server:
   - User registration: 3 req/sec
   - Meal queries: 3 req/sec
   - User logins: 2 req/sec
   - Review creation: 2 req/sec

4. **Progress Tracking**: Both `populate_users.py` and `populate_reviews.py` save progress and can resume if interrupted.

5. **Password**: All users have password `12345678` (set during registration).

6. **Review Length**: Reviews are limited to 50-120 words (enforced in prompt and validation).

7. **Wait Times**: Realistic wait times (5-25 minutes) based on meal complexity, with Koreans being relatively fast.

## 🐛 Troubleshooting

**"generated_reviews.json not found"**
- Run `batch_review_generator.py` first

**"user_id_mapping.json not found"**
- Run `populate_users.py` first

**"Meal not found in DB"**
- Meal name might not match exactly
- Check that meals exist in database
- Review will be skipped

**"Login failed"**
- Users were registered with `password123` initially
- If using `update_user_profiles.py`, it tries both passwords
- New registrations use `12345678`

**"Google Images API error"**
- Check `GOOGLE_API_KEY` and `GOOGLE_CSE_ID` in `.env`
- Free tier: 100 searches/day
- See `GOOGLE_API_SETUP.md` for setup

**Review generation taking forever**
- OpenAI API calls are slow
- 1500 reviews = ~1500 API calls
- Be patient, it will finish

## 📝 API Endpoints Used

- `POST /auth/register` - Register users (JSON: email, password)
- `POST /auth/token` - Login (JSON: email, password)
- `POST /users/{user_id}` - Update user profile (JSON: first_name, last_name)
- `GET /meals` - Query meals by name
- `POST /reviews` - Create review (multipart/form-data with image)

## 🎯 Next Steps After Population

1. Verify review count: Query `GET /reviews` to check total
2. Spot-check random reviews for correctness
3. Verify user-review linking
4. Check image uploads

## 💡 Tips

- Test with small batches first (modify `TARGET_TOTAL_REVIEWS` in `batch_review_generator.py`)
- Monitor OpenAI API usage (1500 reviews = significant cost)
- Google Images API has daily limits (100 free searches)
- Progress files allow resuming if script crashes
- All scripts are async for better performance

---

**Last Updated**: After user registration and review generation pipeline completion
**Status**: ✅ Users registered, ✅ Reviews generated, ✅ Ready for database population

