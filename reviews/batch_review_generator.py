"""
Batch Review Generator - Generate reviews for multiple meals
Handpicks meals and generates a target number of total reviews
"""

import json
import asyncio
import random
import sys
from pathlib import Path
from typing import List, Dict

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent))
from review_populator import generate_reviews_for_meal, PERSONALITY_TYPES

# Configuration
TARGET_TOTAL_REVIEWS = 1500
TARGET_MEALS = 500
AVERAGE_REVIEWS_PER_MEAL = TARGET_TOTAL_REVIEWS / TARGET_MEALS  # ~3 reviews per meal


async def generate_batch_reviews(meal_list: List[str], target_total: int) -> Dict[str, List[Dict]]:
    """
    Generate reviews for a list of meals, targeting a total number of reviews.
    
    Uses a distribution strategy to ensure we hit the target:
    - Most meals get 1-3 reviews
    - Some get 4-5 reviews
    - A few get 6-10 reviews
    """
    all_reviews = {}
    total_generated = 0
    meals_processed = 0
    
    print(f"\n{'='*60}")
    print(f"BATCH REVIEW GENERATION")
    print(f"{'='*60}")
    print(f"Target: {target_total} total reviews across {len(meal_list)} meals")
    print(f"Average: ~{target_total / len(meal_list):.1f} reviews per meal")
    print(f"{'='*60}\n")
    
    # Shuffle meals for randomness
    random.shuffle(meal_list)
    
    for meal_name in meal_list:
        if total_generated >= target_total:
            print(f"\n✓ Reached target of {target_total} reviews!")
            break
        
        # Calculate remaining reviews needed
        remaining = target_total - total_generated
        remaining_meals = len(meal_list) - meals_processed
        
        # Adjust review count based on progress
        if remaining_meals > 0:
            # Try to distribute remaining reviews evenly
            ideal_per_meal = remaining / remaining_meals
            # Add some randomness but keep it reasonable
            from review_populator import sample_review_count
            base_count = sample_review_count()
            # If we're behind, slightly increase probability of more reviews
            if total_generated < target_total * 0.8:  # If we're less than 80% done
                # Bias towards more reviews, but cap at 6 (much lower than before)
                review_count = min(base_count + random.randint(0, 1), 6)
            else:
                # Bias towards fewer reviews to not overshoot
                review_count = max(1, base_count - random.randint(0, 1))
            
            # Don't exceed remaining reviews
            # Also cap at 6 reviews max per meal (much more conservative)
            review_count = min(review_count, remaining, 6)
        else:
            review_count = 0
        
        if review_count == 0:
            continue
        
        print(f"\n[{meals_processed + 1}/{len(meal_list)}] {meal_name}")
        print(f"  Target: {review_count} review(s) (Total so far: {total_generated}/{target_total})")
        
        reviews = await generate_reviews_for_meal(meal_name)
        
        if reviews:
            all_reviews[meal_name] = reviews
            total_generated += len(reviews)
            meals_processed += 1
            print(f"  ✓ Generated {len(reviews)} review(s) | Total: {total_generated}/{target_total}")
        else:
            print(f"  ⚠ No reviews generated")
        
        # Small delay between meals
        await asyncio.sleep(1)
    
    print(f"\n{'='*60}")
    print(f"BATCH GENERATION COMPLETE")
    print(f"{'='*60}")
    print(f"Total reviews generated: {total_generated}")
    print(f"Meals processed: {meals_processed}")
    print(f"Average reviews per meal: {total_generated / meals_processed if meals_processed > 0 else 0:.2f}")
    print(f"{'='*60}\n")
    
    return all_reviews


def save_reviews_to_json(reviews: Dict[str, List[Dict]], filename: str = "generated_reviews.json"):
    """
    Save generated reviews to a JSON file.
    """
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(reviews, f, indent=2, ensure_ascii=False)
    print(f"✓ Saved reviews to {filename}")


async def main():
    """
    Main function - load meal list and generate reviews.
    """
    # Load meals from meals_translated.json or provide a list
    try:
        with open('../places_and_meals/meals_translated.json', 'r', encoding='utf-8') as f:
            meals_data = json.load(f)
        
        # Filter meals with prices (not null and > 0)
        meals_with_prices = [
            meal for meal in meals_data 
            if meal.get('price') is not None 
            and meal.get('price') is not False
            and meal.get('price') != 0
        ]
        
        print(f"Loaded {len(meals_data)} total meals from meals_translated.json")
        print(f"Found {len(meals_with_prices)} meals with prices")
        
        if len(meals_with_prices) < TARGET_MEALS:
            print(f"⚠ Warning: Only {len(meals_with_prices)} meals have prices, but target is {TARGET_MEALS}")
            print(f"Will use all {len(meals_with_prices)} meals with prices")
            selected_meals = meals_with_prices
        else:
            # Randomly sample TARGET_MEALS meals with prices
            selected_meals = random.sample(meals_with_prices, TARGET_MEALS)
            print(f"✓ Randomly selected {TARGET_MEALS} meals with prices")
        
        # Extract meal names (keep meal data for price info)
        meal_list = [meal['meal_name'] for meal in selected_meals]
        
        # Show price range
        prices = [meal['price'] for meal in selected_meals if meal.get('price')]
        if prices:
            print(f"Price range: {min(prices):,} - {max(prices):,} KRW")
            print(f"Average price: {sum(prices)/len(prices):,.0f} KRW")
        
    except FileNotFoundError:
        print("meals_translated.json not found. Please provide meal names manually.")
        print("\nEnter meal names (one per line, empty line to finish):")
        meal_list = []
        while True:
            meal = input().strip()
            if not meal:
                break
            meal_list.append(meal)
        
        if not meal_list:
            print("No meals provided. Exiting.")
            return
    
    # Generate reviews
    reviews = await generate_batch_reviews(meal_list, TARGET_TOTAL_REVIEWS)
    
    # Save to file
    if reviews:
        save_reviews_to_json(reviews)
        print(f"\n✓ Generated {sum(len(r) for r in reviews.values())} reviews for {len(reviews)} meals")


if __name__ == "__main__":
    asyncio.run(main())

