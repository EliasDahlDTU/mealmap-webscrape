# Google Images API Setup Guide

## What You Need

You need **2 things** from Google:

1. **Google API Key** (from Google Cloud Console)
2. **Custom Search Engine ID (CSE ID)** (from Google Custom Search)

## Step 1: Get Google API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or select existing one)
3. Enable the **Custom Search API**:
   - Go to "APIs & Services" → "Library"
   - Search for "Custom Search API"
   - Click "Enable"
4. Create credentials:
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "API Key"
   - Copy the API key
   - (Optional) Restrict it to "Custom Search API" for security

## Step 2: Get Custom Search Engine ID (CSE ID)

1. Go to [Google Custom Search](https://programmablesearchengine.google.com/)
2. Click "Add" to create a new search engine
3. Configure:
   - **Sites to search**: Leave empty or add `*` (to search entire web)
   - **Name**: Give it any name (e.g., "Meal Images")
   - Click "Create"
4. After creation, go to "Setup" → "Basics"
5. Find your **Search Engine ID** (looks like: `017576662512468239146:omuauf_lfve`)
6. Copy this ID

## Step 3: Add to .env File

Add these to your `.env` file in the project root:

```env
GOOGLE_API_KEY=your_api_key_here
GOOGLE_CSE_ID=your_search_engine_id_here
```

## Step 4: Test It

Run the test script:
```bash
cd webscrape_pipeline/reviews
python fetch_google_image.py
```

Or test from Python:
```python
from fetch_google_image import fetch_first_google_image
url = fetch_first_google_image("Bulgogi Bibimbap")
print(url)
```

## Important Notes

- **Free Tier**: Google Custom Search API gives you 100 free searches per day
- **Image Search**: Make sure your CSE is set to search the entire web (not just specific sites)
- **Rate Limiting**: The script limits to 1 request/second to be safe

## Troubleshooting

- **"API key not valid"**: Check that Custom Search API is enabled in Google Cloud
- **"No results"**: Make sure your CSE is configured to search the entire web
- **"Quota exceeded"**: You've hit the 100/day free limit (wait 24h or upgrade)

