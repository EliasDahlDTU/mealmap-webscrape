# MealMap Web Scraping Pipeline 🚀

A comprehensive web scraping and data pipeline for populating the MealMap database with Korean restaurants, meals, and reviews.

## 🌐 Project Links

- **Website**: [https://mealmap.christmas](https://mealmap.christmas)
- **Back-end Repository**: [https://github.com/Brikas/mealmap](https://github.com/Brikas/mealmap)
- **Front-end Repository**: [https://github.com/DiaRar/mmap-fr](https://github.com/DiaRar/mmap-fr)
- **Web Scraping Repository**: [https://github.com/EliasDahlDTU/mealmap-webscrape](https://github.com/EliasDahlDTU/mealmap-webscrape)

## 📋 Overview

This pipeline scrapes Korean restaurant data from Kakao Maps, translates content to English, classifies cuisines, generates realistic fake reviews with personality-based personas, and populates the MealMap database. The pipeline consists of two main components:

1. **Places & Meals Pipeline** - Scrapes restaurants and menu items from Kakao Maps
2. **Reviews Pipeline** - Generates fake reviews with diverse personality types

## 🏗️ Project Structure

```
webscrape_pipeline/
├── places_and_meals/     # Restaurant and meal data scraping
│   ├── api_kakao_export.py
│   ├── places_translate.py
│   ├── meals_translate.py
│   ├── places_cuisinify.py
│   ├── populate_database.py
│   ├── populate_place_images.py
│   └── README.md
├── reviews/              # Fake review generation
│   ├── generate_fake_users.py
│   ├── batch_review_generator.py
│   ├── populate_users.py
│   ├── populate_reviews.py
│   ├── review_populator.py
│   └── README.md
├── requirements.txt
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- API Keys:
  - Kakao REST API Key
  - OpenAI API Key
  - Google Custom Search API Key & CSE ID
- Database access (Railway or local)

### Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd webscrape_pipeline
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
Create a `.env` file in the project root:
```env
# Kakao Maps API
KAKAO_REST_API_KEY=your_kakao_key

# OpenAI
OPENAI_API_KEY=your_openai_key

# Google Images API
GOOGLE_API_KEY=your_google_key
GOOGLE_CSE_ID=your_cse_id

# Railway API
RAILWAY_API_URL=https://mealmap-production.up.railway.app
RAILWAY_EMAIL=your_email
RAILWAY_PASSWORD=your_password
```

## 📖 Usage

### Places & Meals Pipeline

See [places_and_meals/README.md](places_and_meals/README.md) for detailed instructions.

**Quick workflow:**
1. `api_kakao_export.py` - Scrape restaurants and meals from Kakao Maps
2. `places_translate.py` - Translate restaurant names to English
3. `meals_translate.py` - Translate meal names to English
4. `places_cuisinify.py` - Classify restaurants by cuisine type
5. `populate_database.py` - Upload places and meals to database
6. `populate_place_images.py` - Fetch and upload restaurant images

### Reviews Pipeline

See [reviews/README.md](reviews/README.md) for detailed instructions.

**Quick workflow:**
1. `generate_fake_users.py` - Generate 100 fake users with personalities
2. `batch_review_generator.py` - Generate 1500 reviews for 500 meals
3. `populate_users.py` - Register users to database
4. `populate_reviews.py` - Upload reviews to database

## 🎭 Features

### Data Scraping
- Scrapes ~900 restaurants and ~8000 meals from Kakao Maps
- Handles Korean-to-English translation using GPT
- Classifies restaurants by cuisine type
- Fetches restaurant images from Kakao Maps

### Review Generation
- 100 unique personas with 20 distinct personality types
- Personality mixing (80% chance of blended personalities)
- Realistic review generation using GPT-4o-mini
- Google Images integration for meal photos
- Realistic star rating distribution (weighted towards 4-5 stars)

### Personality Types
Includes 20 diverse personality types such as:
- Gen Z Bro
- Fine Lady
- Kawaii UwU
- Food Critic
- Health Nut
- Emo/Angsty
- And 14 more...

## 🛠️ Technologies

- **Python 3.8+** - Core language
- **httpx** - Async HTTP client
- **OpenAI API** - Translation and review generation
- **Kakao Maps API** - Restaurant data and images
- **Google Custom Search API** - Meal images
- **Pillow (PIL)** - Image processing
- **asyncio** - Async programming for performance

## 📊 Data Statistics

- **Restaurants**: ~900
- **Meals**: ~8000
- **Users**: 100
- **Reviews**: ~1500
- **Personality Types**: 20

## ⚙️ Configuration

### Rate Limiting
All scripts include rate limiting to prevent API throttling:
- Database requests: 2-4 req/sec
- OpenAI API: Built-in rate limiting
- Google Images: 1 req/sec
- Kakao Maps: Respects API limits

### Progress Tracking
Scripts save progress to JSON files, allowing resumption after crashes:
- `users_progress.json`
- `reviews_progress.json`

## 🐛 Troubleshooting

### Common Issues

**"Connection refused"**
- Database not running. Start it with `make run` in the mealmap folder.

**"Too many requests"**
- Lower the rate limiter settings in the scripts.

**"API key not valid"**
- Check that all API keys are correctly set in `.env`
- Verify API services are enabled in respective consoles

**"Meal not found in DB"**
- Ensure meals are populated before generating reviews
- Check meal name matching (case-insensitive)

## 📝 Notes

- All scripts are async for better performance
- Progress files allow resuming interrupted operations
- Image downloads handle various formats (PNG, JPEG, WebP)
- Reviews are limited to 50-120 words
- Wait times are realistic (5-25 minutes based on meal complexity)

## 🤝 Contributing

This is part of the MealMap project. For contributions, please coordinate with the team.

## 📄 License

[Add your license here]

---

**Last Updated**: 2024
**Status**: ✅ Production ready

