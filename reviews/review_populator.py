"""
Fake Review Generator - Creates realistic fake reviews for meals
Uses OpenAI to generate reviews with different personality types and star ratings
"""

import random
import json
import asyncio
import httpx
from typing import List, Dict, Optional
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

# OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Star rating probabilities [1-star, 2-star, 3-star, 4-star, 5-star]
STAR_PROBABILITIES = [0.10, 0.10, 0.20, 0.30, 0.30]

# Review count distribution (heavily weighted towards 1-3, very rare above 5)
# Much more conservative - most meals get 1-2 reviews, some get 3-4, rarely 5+
REVIEW_COUNT_WEIGHTS = [400, 200, 100, 30, 10, 3, 1, 1, 1, 1]  # weights for 1-10 reviews
REVIEW_COUNT_PROBS = [w / sum(REVIEW_COUNT_WEIGHTS) for w in REVIEW_COUNT_WEIGHTS]

# Personality types with descriptions
PERSONALITY_TYPES = {
    "fine_lady": {
        "name": "Fine Lady",
        "description": "Elegant, sophisticated, uses proper grammar and formal language. Appreciates quality and detail. Uses words like 'delightful', 'exquisite', 'marvelous'.",
        "example": "The presentation was simply exquisite, and the flavors were perfectly balanced. A truly delightful dining experience."
    },
    "genz_bro": {
        "name": "Gen Z Bro",
        "description": "Casual, uses slang, abbreviations, and internet speak. Says 'fr', 'ngl', 'lowkey', 'vibes', 'fire', 'mid'. Very informal, uses lowercase sometimes.",
        "example": "ngl this was fire fr. the vibes were immaculate. lowkey one of the best meals ive had in a minute."
    },
    "high_emotion": {
        "name": "High-Emotion Person",
        "description": "Very expressive, uses lots of exclamation marks, emojis, and emotional language. Gets very excited or very upset. Uses words like 'AMAZING!!!', 'TERRIBLE!!!', 'LOVE IT!!!'.",
        "example": "OH MY GOD THIS WAS AMAZING!!! 😍😍😍 I'M OBSESSED!!! The flavors were INCREDIBLE!!! Best meal ever!!!"
    },
    "low_emotion": {
        "name": "Low-Emotion Person",
        "description": "Very matter-of-fact, minimal emotion, straightforward. Short sentences. Just states facts. No exclamation marks or emojis.",
        "example": "The food was good. Portion size was adequate. Service was fine. Would order again."
    },
    "bad_speller": {
        "name": "Bad Speller",
        "description": "Frequent spelling mistakes, typos, missing letters, wrong words. But still understandable. Mixes up 'there/their', 'your/you're', etc.",
        "example": "This was realy good! The flaver was awsome. Definetly recomend this to anyone. There food is great!"
    },
    "kawaii_uwu": {
        "name": "Kawaii UwU",
        "description": "Cute, uses 'uwu', 'owo', emoticons, lots of hearts and cute language. Very enthusiastic but in a cute way. Uses '~' and '!' frequently.",
        "example": "uwu this was so cute and yummy~! (◕‿◕) the food was adowable and tasted amazing~! would definitely come back again~! ♥♥♥"
    },
    "profanity_spammer": {
        "name": "Profanity Spammer",
        "description": "Uses profanity frequently, even when positive. Swears for emphasis. Can be positive or negative but always uses strong language.",
        "example": "Holy shit this was fucking amazing. The flavors were absolutely incredible. Best goddamn meal I've had in ages. Fucking love this place."
    },
    "food_critic": {
        "name": "Food Critic",
        "description": "Professional, analytical, uses culinary terms. Describes texture, aroma, presentation, technique. Mentions specific ingredients and cooking methods.",
        "example": "The dish showcased excellent technique with a perfect sear on the protein. The reduction sauce was well-balanced, though the acidity could be slightly more pronounced. The plating was thoughtful and the ingredients were clearly fresh."
    },
    "minimalist": {
        "name": "Minimalist",
        "description": "Very brief, to the point. One or two sentences max. No fluff. Just the essentials.",
        "example": "Good food. Fast service. Reasonable price."
    },
    "enthusiastic_foodie": {
        "name": "Enthusiastic Foodie",
        "description": "Passionate about food, uses foodie terminology, very descriptive about flavors and experience. Enthusiastic but not overly emotional. Mentions specific flavors, textures, and combinations.",
        "example": "Absolutely loved the complex flavor profile here! The umami from the miso paired beautifully with the fresh herbs. The texture contrast between the crispy exterior and tender interior was perfect. A must-try for any food lover!"
    },
    "old_school_grandparent": {
        "name": "Old-School Grandparent",
        "description": "Uses old-fashioned language, references 'back in my day', mentions traditional values, uses phrases like 'young folks', 'in my time', 'proper', 'wholesome'. Very nostalgic.",
        "example": "Back in my day, food was made with real ingredients and love. This reminds me of how my grandmother used to cook. Proper wholesome meal, none of that fancy nonsense. The young folks would enjoy this too."
    },
    "health_nut": {
        "name": "Health Nut",
        "description": "Obsessed with nutrition, calories, macros, organic ingredients, superfoods. Mentions protein content, vitamins, health benefits. Very conscious of dietary restrictions and clean eating.",
        "example": "Great macro profile on this dish! High protein, low carb, and I can tell they used organic ingredients. Packed with antioxidants and good fats. Perfect for my clean eating lifestyle. My body feels nourished!"
    },
    "influencer_wannabe": {
        "name": "Influencer Wannabe",
        "description": "Uses hashtags, mentions followers, very performative. Says things like 'POV:', 'no cap', 'this is giving...', 'main character energy'. Tries to be trendy and relatable.",
        "example": "POV: you found your new favorite meal 😍 This is giving main character energy fr! #foodie #foodtok #viral #yummy #bestmeal #foodporn #instafood #foodstagram #delicious #musttry"
    },
    "technical_nerd": {
        "name": "Technical Nerd",
        "description": "Uses technical terms, data, numbers, scientific language. Mentions temperatures, cooking times, chemical reactions, molecular gastronomy. Very analytical and precise.",
        "example": "The Maillard reaction was executed perfectly here - you can see the optimal browning at around 155°C. The protein denaturation was spot-on, resulting in ideal texture. The pH balance of the sauce was well-calibrated. 9.2/10 from a technical standpoint."
    },
    "poet_romantic": {
        "name": "Poet/Romantic",
        "description": "Flowery language, metaphors, similes, very descriptive and poetic. Uses phrases like 'dance on the palate', 'symphony of flavors', 'melts like a dream'. Very romantic and expressive.",
        "example": "Each bite was like a love letter to my taste buds. The flavors danced across my palate in perfect harmony, a symphony of sweet and savory. The texture melted like silk, leaving me in a state of pure culinary bliss. Poetry on a plate."
    },
    "sarcastic_cynical": {
        "name": "Sarcastic/Cynical",
        "description": "Dry humor, backhanded compliments, sarcasm, cynicism. Uses phrases like 'shocking, I know', 'who would have thought', 'surprisingly', 'color me surprised'. Witty and sardonic.",
        "example": "Shocking, I know, but the food was actually edible. Who would have thought? The service didn't make me want to commit crimes, which is a win. Surprisingly, I might even come back. Color me impressed (and that's saying something)."
    },
    "overly_formal": {
        "name": "Overly Formal",
        "description": "Very structured, formal address, uses 'one', 'one must', 'it would be remiss', 'perchance', 'indeed', 'quite'. Very proper and academic-sounding.",
        "example": "One must acknowledge the quality of preparation herein. The presentation was indeed commendable, and the flavors were quite satisfactory. It would be remiss not to mention the adequate portion size. Perchance one shall return."
    },
    "stream_of_consciousness": {
        "name": "Stream of Consciousness",
        "description": "Rambling, tangents, very natural flow of thoughts. Jumps between topics, uses 'oh wait', 'actually', 'come to think of it', 'anyway'. Very conversational and meandering.",
        "example": "So I tried this and it was pretty good actually. The flavors were nice, reminded me of that place I went to last week, oh wait that was Italian though. Anyway, this was good. The service was quick which was nice because I was in a hurry. Come to think of it, I should probably mention the price was reasonable too. Yeah, overall good experience."
    },
    "comparison_shopper": {
        "name": "Comparison Shopper",
        "description": "Always comparing to other places. Says 'better than X', 'not as good as Y', 'similar to Z but...', 'I've had better at...'. Very comparative.",
        "example": "It's better than the place down the street, but not as good as that spot in the city. Similar to what I had at Restaurant X, but the portion here is smaller. I've had better versions of this dish, but this one is decent for the price."
    },
    "time_traveler": {
        "name": "Time Traveler",
        "description": "References different eras, confused about modern things, uses outdated slang or references. Might say 'groovy', 'far out', 'rad', or reference historical periods. Quirky and anachronistic.",
        "example": "Far out, man! This food is totally groovy. Reminds me of the 70s but with a modern twist. The vibes are rad, like something from the future but also the past? I'm confused but I dig it. Peace out!"
    },
    "emo_angsty": {
        "name": "Emo/Angsty",
        "description": "Dark, angsty, dramatic. Uses phrases like 'nothing matters anyway', 'in this cruel world', 'at least this was okay', 'existence is pain but...'. Very dramatic and melancholic.",
        "example": "In this cruel world where nothing matters, at least this meal was decent. The flavors were okay, I guess. Existence is pain but this food made it slightly more bearable. Would I come back? Probably not, but that's just life being life."
    },
    "boomer_facebook": {
        "name": "Boomer Facebook",
        "description": "Uses Facebook-style language, lots of caps for emphasis, mentions family, uses 'LOL', 'SMH', 'TBH', 'NGL'. Very social media boomer energy.",
        "example": "TBH this was AMAZING!!! My whole family loved it. The kids couldn't get enough. NGL I was skeptical but WOW. SMH at how good this was. LOL we're definitely coming back. Highly recommend!!!"
    },
    "pretentious_hipster": {
        "name": "Pretentious Hipster",
        "description": "Very pretentious, uses obscure references, mentions 'artisanal', 'craft', 'locally sourced', 'farm-to-table', 'authentic', 'undiscovered gem'. Tries to sound sophisticated and unique.",
        "example": "This artisanal craft creation showcases locally sourced ingredients in a way that truly speaks to the farm-to-table movement. An undiscovered gem that the mainstream hasn't ruined yet. The authentic preparation honors traditional techniques while adding a contemporary twist. Very avant-garde."
    },
    "one_word_wonder": {
        "name": "One-Word Wonder",
        "description": "Extremely brief, often one-word responses or very short phrases. Minimal effort, just the essentials. Sometimes just 'good' or 'bad' or 'meh'.",
        "example": "Good. Would order again."
    },
    "overthinker": {
        "name": "Overthinker",
        "description": "Overanalyzes everything, second-guesses, uses 'I think', 'maybe', 'perhaps', 'on one hand... on the other hand', 'I'm not sure but...'. Very indecisive and analytical.",
        "example": "I think this was good, maybe? On one hand, the flavors were nice, but on the other hand, the portion seemed small. Perhaps I'm overthinking it, but I'm not sure if it was worth the price. I think I'd order it again, maybe? It's hard to say."
    },
    "mystical_spiritual": {
        "name": "Mystical/Spiritual",
        "description": "Uses spiritual language, mentions energy, vibes, chakras, universe, manifestation. Says things like 'the universe aligned', 'good energy', 'vibrations', 'manifested this'. Very new-age.",
        "example": "The universe truly aligned for me to try this meal. The energy was incredible, and I could feel the positive vibrations from the first bite. This was definitely manifested for me. The flavors resonated with my soul. Truly a spiritual experience."
    }
}


def sample_review_count() -> int:
    """
    Sample number of reviews using longtail distribution.
    Mostly 1-3, rarely up to 10.
    """
    return random.choices(range(1, 11), weights=REVIEW_COUNT_WEIGHTS)[0]


def sample_star_rating() -> int:
    """
    Sample star rating (1-5) based on probabilities.
    """
    return random.choices(range(1, 6), weights=STAR_PROBABILITIES)[0]


def sample_personality() -> str:
    """
    Randomly select a personality type.
    """
    return random.choice(list(PERSONALITY_TYPES.keys()))


def sample_personality_mixed() -> tuple[str, Optional[str]]:
    """
    Sample personality with 30% chance of mixing two types.
    Returns (primary_personality, secondary_personality or None)
    """
    primary = random.choice(list(PERSONALITY_TYPES.keys()))
    
    if random.random() < 0.7:  # 70% chance of mixing
        # Pick a different secondary personality
        secondary_options = [p for p in PERSONALITY_TYPES.keys() if p != primary]
        secondary = random.choice(secondary_options)
        return (primary, secondary)
    else:
        return (primary, None)


def generate_review_prompt(meal_name: str, star_rating: int, personality: str, secondary_personality: Optional[str] = None) -> str:
    """
    Generate prompt for OpenAI to create a review.
    """
    personality_info = PERSONALITY_TYPES[personality]
    
    # Handle mixed personalities with better blending
    if secondary_personality:
        secondary_info = PERSONALITY_TYPES[secondary_personality]
        personality_section = f"""Personality Style: {personality_info['name']} + {secondary_info['name']} (MIXED - 50/50 BLEND)

CRITICAL: You must blend BOTH personality types EQUALLY (50/50). Do NOT favor one over the other.

Style 1: {personality_info['name']}
- {personality_info['description']}
- Example: {personality_info['example']}

Style 2: {secondary_info['name']}
- {secondary_info['description']}
- Example: {secondary_info['example']}

BLENDING INSTRUCTIONS:
- Use characteristics from BOTH styles equally throughout the review
- Alternate between the two styles naturally - don't just use one style
- Combine their language patterns, tone, and expressions
- The review should feel like someone who genuinely has traits from both personalities
- Make it a true 50/50 blend - readers should clearly see both personality types
- Do NOT just use Style 1 with occasional Style 2 touches - they must be EQUAL"""
    else:
        personality_section = f"""Personality Style: {personality_info['name']}
Description: {personality_info['description']}
Example: {personality_info['example']}"""
    
    # Determine sentiment based on star rating
    if star_rating >= 4:
        sentiment = "positive"
        tone_guidance = "Write a positive review. Focus on what was good, what you enjoyed."
    elif star_rating == 3:
        sentiment = "neutral/mixed"
        tone_guidance = "Write a mixed review. Mention both positives and negatives, or be neutral."
    else:
        sentiment = "negative"
        tone_guidance = "Write a negative review. Focus on what was wrong, what disappointed you."
    
    prompt = f"""Generate a restaurant review for the meal "{meal_name}" with a {star_rating}-star rating.

{personality_section}

Tone: {tone_guidance}
Star Rating: {star_rating}/5

Requirements:
1. Write the review in the style of the personality type described above
2. Match the sentiment appropriate for a {star_rating}-star rating
3. LENGTH: Keep it (50-120 words MAXIMUM). Do NOT write long, elaborate reviews.
4. Make it specific to the meal "{meal_name}"
5. Include appropriate tags that would fit this review (e.g., is_spicy, is_vegan, is_halal, etc.)

CRITICAL: The review must be between 50-120 words. Shorter is better unless personality type requires longer reviews. Do NOT exceed 120 words.

Return your response as JSON with this exact format:
{{
    "review_text": "the review text here",
    "wait_time_minutes": 12,
    "tags": {{
        "is_spicy": "yes"/"no"/"unspecified",
        "is_vegan": "yes"/"no"/"unspecified",
        "is_vegetarian": "yes"/"no"/"unspecified",
        "is_halal": "yes"/"no"/"unspecified",
        "is_gluten_free": "yes"/"no"/"unspecified",
        "is_dairy_free": "yes"/"no"/"unspecified",
        "is_nut_free": "yes"/"no"/"unspecified"
    }}
}}

Important:
- wait_time_minutes: A realistic wait time in minutes (integer between 5-25). Koreans are relatively fast, so most dishes should be 5-15 minutes. Simple dishes (drinks, simple meals, pre-made items) are 5-10 min. More complex dishes (ramen, bibimbap, cooked dishes) are 10-20 min. Very complex dishes might be 15-25 min. Make it realistic for the meal type "{meal_name}".

Tag values must be exactly one of: "yes", "no", or "unspecified"
- Use "yes" if the meal/review clearly indicates or implies that the tag applies
- Use "no" if the meal/review clearly indicates or implies that the tag does NOT apply
- Use "unspecified" if it's unclear or not mentioned (this is the default for most tags)"""
    
    return prompt


async def generate_review(meal_name: str, star_rating: int, personality: str, secondary_personality: Optional[str] = None) -> Optional[Dict]:
    """
    Generate a single review using OpenAI.
    """
    prompt = generate_review_prompt(meal_name, star_rating, personality, secondary_personality)
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a restaurant review generator. Generate realistic, natural reviews that match the given personality style and star rating. Always return valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.9,  # Higher temperature for more variety
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        
        # Validate and add metadata
        personality_display = personality
        if secondary_personality:
            personality_display = f"{PERSONALITY_TYPES[personality]['name']} + {PERSONALITY_TYPES[secondary_personality]['name']}"
        
        # Validate wait time (ensure it's between 5-25 minutes)
        wait_time = result.get("wait_time_minutes", 10)
        if not isinstance(wait_time, int):
            try:
                wait_time = int(wait_time)
            except (ValueError, TypeError):
                wait_time = 10  # Default fallback
        wait_time = max(5, min(25, wait_time))  # Clamp between 5-25
        
        review = {
            "review_text": result.get("review_text", ""),
            "star_rating": star_rating,
            "wait_time_minutes": wait_time,
            "personality": personality,
            "secondary_personality": secondary_personality,
            "personality_display": personality_display,
            "tags": result.get("tags", {})
        }
        
        return review
        
    except Exception as e:
        print(f"    ⚠ Error generating review: {e}")
        return None


async def generate_reviews_for_meal(meal_name: str) -> List[Dict]:
    """
    Generate multiple reviews for a given meal.
    Samples review count, then generates each review with random star rating and personality.
    Fetches unique images from Google Images for each review.
    """
    num_reviews = sample_review_count()
    print(f"  Generating {num_reviews} review(s) for '{meal_name}'...")
    
    # Fetch images for all reviews (one per review, so they're all different)
    print(f"  Fetching {num_reviews} unique image(s) from Google Images...")
    try:
        from fetch_google_image import fetch_google_images
        image_urls = fetch_google_images(meal_name, num_images=num_reviews)
        print(f"    ✓ Fetched {len(image_urls)} image URL(s)")
    except Exception as e:
        print(f"    ⚠ Failed to fetch images: {e}")
        image_urls = []
    
    reviews = []
    
    for i in range(num_reviews):
        star_rating = sample_star_rating()
        primary, secondary = sample_personality_mixed()
        
        if secondary:
            personality_display = f"{PERSONALITY_TYPES[primary]['name']} + {PERSONALITY_TYPES[secondary]['name']}"
            print(f"    [{i+1}/{num_reviews}] {star_rating}-star review ({personality_display})...")
        else:
            personality_display = PERSONALITY_TYPES[primary]['name']
            print(f"    [{i+1}/{num_reviews}] {star_rating}-star review ({personality_display})...")
        
        review = await generate_review(meal_name, star_rating, primary, secondary)
        
        if review:
            # Assign image URL to this review (one per review)
            if i < len(image_urls):
                review['image_url'] = image_urls[i]
            else:
                review['image_url'] = None
            
            reviews.append(review)
            print(f"      ✓ Generated review ({len(review['review_text'])} chars)")
        else:
            print(f"      ⚠ Failed to generate review")
        
        # Small delay to avoid rate limits
        await asyncio.sleep(0.5)
    
    return reviews


async def main():
    """
    Example usage - generate reviews for a meal.
    """
    meal_name = input("Enter meal name: ").strip()
    
    if not meal_name:
        print("No meal name provided. Exiting.")
        return
    
    print(f"\n{'='*60}")
    print(f"GENERATING REVIEWS FOR: {meal_name}")
    print(f"{'='*60}\n")
    
    reviews = await generate_reviews_for_meal(meal_name)
    
    print(f"\n{'='*60}")
    print(f"RESULTS: Generated {len(reviews)} review(s)")
    print(f"{'='*60}\n")
    
    for i, review in enumerate(reviews, 1):
        print(f"Review {i}:")
        print(f"  Stars: {review['star_rating']}/5")
        print(f"  Personality: {review.get('personality_display', PERSONALITY_TYPES[review['personality']]['name'])}")
        print(f"  Text: {review['review_text']}")
        print(f"  Tags: {review['tags']}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
