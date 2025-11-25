import json
import re
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Cuisine types enum
CUISINE_TYPES = [
    "italian", "french", "spanish", "greek", "british",
    "chinese", "japanese", "korean", "thai", "vietnamese", "indian", "filipino",
    "american", "mexican",
    "mediterranean", "african",
    "fusion", "cafe", "bakery", "barbecue", "seafood", "vegetarian_vegan", "other", "unspecified"
]

def classify_batch(places_batch, batch_size=50):
    """Classify a batch of places by cuisine type"""
    classifications = {}
    
    for i in range(0, len(places_batch), batch_size):
        batch = places_batch[i:i+batch_size]
        
        # Create prompt with clear instructions
        prompt = f"""Classify each restaurant/cafe/place by its cuisine type based on the name. Return ONLY a JSON array of cuisine types in the same order.

Available cuisine types:
- italian, french, spanish, greek, british (European)
- chinese, japanese, korean, thai, vietnamese, indian, filipino (Asian)
- american, mexican (American)
- mediterranean, african (Middle Eastern & African)
- fusion, cafe, bakery, barbecue, seafood, vegetarian_vegan, other, unspecified (Other)

Classification Guidelines (IMPORTANT - avoid "other" unless absolutely necessary):

**Cafes & Beverages:**
- "cafe" - Coffee shops, cafes, coffee houses (Starbucks, Coffee Bean, etc.)
- "bakery" - Bakeries, pastry shops, bread shops

**Asian Cuisines:**
- "korean" - Korean restaurants (bulgogi, bibimbap, kimchi, galbi, jjigae, etc.)
- "japanese" - Japanese restaurants (sushi, ramen, udon, tempura, tonkatsu, yakitori, etc.)
- "chinese" - Chinese restaurants (dim sum, jjajangmyeon, jjamppong, mapo tofu, etc.)
- "thai" - Thai restaurants
- "vietnamese" - Vietnamese restaurants (pho, banh mi, etc.)
- "indian" - Indian restaurants (curry, naan, etc.)
- "filipino" - Filipino restaurants

**European Cuisines:**
- "italian" - Italian restaurants, pizza places, pasta restaurants
- "french" - French restaurants, bistros
- "spanish" - Spanish restaurants, tapas
- "greek" - Greek restaurants
- "british" - British pubs, fish and chips

**American & Mexican:**
- "american" - American restaurants, burgers, diners, steakhouses
- "mexican" - Mexican restaurants, tacos, burritos

**Other Categories:**
- "barbecue" - BBQ restaurants, grilled meat places
- "seafood" - Seafood restaurants, raw fish houses, sashimi places
- "mediterranean" - Mediterranean cuisine
- "african" - African cuisine
- "fusion" - Fusion restaurants combining multiple cuisines
- "vegetarian_vegan" - Vegetarian or vegan restaurants

**Last Resort Only:**
- "other" - ONLY use if the place clearly doesn't fit any category above. Try to find the closest match first!
- "unspecified" - ONLY use if the name gives absolutely no indication of cuisine type

**Common Patterns:**
- Names with "Coffee", "Cafe", "Espresso" → "cafe"
- Names with "Bakery", "Bread", "Pastry" → "bakery"
- Names with "Sushi", "Ramen", "Udon", "Tonkatsu" → "japanese"
- Names with "Pizza", "Pasta", "Napoli" → "italian"
- Korean dish names (bulgogi, galbi, jjigae, etc.) → "korean"
- Chinese dish names (jjajang, jjamppong, dim sum) → "chinese"

Place names:
"""
        for idx, place in enumerate(batch, 1):
            prompt += f"{idx}. {place['name']}\n"
        
        try:
            print(f"  Calling API for batch {i//batch_size + 1}...")
            response = client.chat.completions.create(
                model="gpt-4o",  # Using more intelligent model
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert cuisine classifier. Analyze restaurant and cafe names carefully to determine their cuisine type. Be specific and avoid using 'other' unless absolutely necessary - try to find the closest matching cuisine type first. Consider dish names, restaurant types, and cultural indicators. Return only a JSON array of cuisine type strings, maintaining the exact order. Use only the provided cuisine types."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1  # Very low temperature for consistent, accurate classification
            )
            print(f"  ✓ API response received for batch {i//batch_size + 1}")
            
            # Extract the classification
            classified_text = response.choices[0].message.content.strip()
            
            # Try to parse as JSON array
            try:
                # Remove markdown code blocks if present
                if classified_text.startswith("```"):
                    classified_text = classified_text.split("```")[1]
                    if classified_text.startswith("json"):
                        classified_text = classified_text[4:]
                    classified_text = classified_text.strip()
                
                classified_list = json.loads(classified_text)
                
                # Check if we got the right number of classifications
                if len(classified_list) != len(batch):
                    print(f"  ⚠️  Warning: Expected {len(batch)} classifications, got {len(classified_list)}")
                    # Fill missing ones by inferring from names
                    while len(classified_list) < len(batch):
                        missing_idx = len(classified_list)
                        place = batch[missing_idx]
                        name_lower = place['name'].lower()
                        # Try to infer
                        if any(word in name_lower for word in ['coffee', 'cafe', 'espresso']):
                            inferred = "cafe"
                        elif any(word in name_lower for word in ['sushi', 'ramen', 'udon', 'japanese']):
                            inferred = "japanese"
                        elif any(word in name_lower for word in ['pizza', 'pasta', 'italian']):
                            inferred = "italian"
                        elif any(word in name_lower for word in ['bulgogi', 'galbi', 'korean']):
                            inferred = "korean"
                        else:
                            inferred = "other"
                        print(f"    Inferring '{inferred}' for '{place['name']}'")
                        classified_list.append(inferred)
                    # Truncate if too many
                    classified_list = classified_list[:len(batch)]
                
                # Map classifications to places
                for place, cuisine_type in zip(batch, classified_list):
                    # Validate cuisine type
                    if cuisine_type not in CUISINE_TYPES:
                        print(f"  Warning: Invalid cuisine type '{cuisine_type}' for '{place['name']}', using 'other'")
                        cuisine_type = "other"
                    classifications[place['name']] = cuisine_type
                    
            except json.JSONDecodeError:
                # If not JSON, try to extract lines
                print(f"  ⚠️  JSON decode error, trying line-by-line parsing...")
                lines = [line.strip() for line in classified_text.split('\n') if line.strip()]
                
                # Check if we got the right number of classifications
                if len(lines) != len(batch):
                    print(f"  ⚠️  Warning: Expected {len(batch)} classifications, got {len(lines)} lines")
                    # Fill missing ones by inferring from names
                    while len(lines) < len(batch):
                        missing_idx = len(lines)
                        place = batch[missing_idx]
                        name_lower = place['name'].lower()
                        # Try to infer
                        if any(word in name_lower for word in ['coffee', 'cafe', 'espresso']):
                            inferred = "cafe"
                        elif any(word in name_lower for word in ['sushi', 'ramen', 'udon', 'japanese']):
                            inferred = "japanese"
                        elif any(word in name_lower for word in ['pizza', 'pasta', 'italian']):
                            inferred = "italian"
                        elif any(word in name_lower for word in ['bulgogi', 'galbi', 'korean']):
                            inferred = "korean"
                        else:
                            inferred = "other"
                        print(f"    Inferring '{inferred}' for '{place['name']}'")
                        lines.append(inferred)
                    # Truncate if too many
                    lines = lines[:len(batch)]
                
                for place, cuisine_line in zip(batch, lines):
                    # Clean up the line (remove numbering, quotes, etc.)
                    cuisine_type = re.sub(r'^\d+\.\s*', '', cuisine_line)
                    cuisine_type = cuisine_type.strip('"\'')
                    
                    # Validate cuisine type
                    if cuisine_type not in CUISINE_TYPES:
                        print(f"  Warning: Invalid cuisine type '{cuisine_type}' for '{place['name']}', using 'other'")
                        cuisine_type = "other"
                    classifications[place['name']] = cuisine_type
                    
            # Final check: ensure all places in batch are classified
            for place in batch:
                if place['name'] not in classifications:
                    print(f"  ⚠️  Missing classification for '{place['name']}' - analyzing name to find best match...")
                    # Try to infer from name as last resort
                    name_lower = place['name'].lower()
                    if any(word in name_lower for word in ['coffee', 'cafe', 'espresso', 'barista']):
                        classifications[place['name']] = "cafe"
                    elif any(word in name_lower for word in ['bakery', 'bread', 'pastry']):
                        classifications[place['name']] = "bakery"
                    elif any(word in name_lower for word in ['sushi', 'ramen', 'udon', 'tonkatsu', 'japanese']):
                        classifications[place['name']] = "japanese"
                    elif any(word in name_lower for word in ['pizza', 'pasta', 'italian', 'napoli']):
                        classifications[place['name']] = "italian"
                    elif any(word in name_lower for word in ['bulgogi', 'galbi', 'jjigae', 'bibimbap', 'korean']):
                        classifications[place['name']] = "korean"
                    elif any(word in name_lower for word in ['jjajang', 'jjamppong', 'dim sum', 'chinese']):
                        classifications[place['name']] = "chinese"
                    else:
                        print(f"    Could not infer, using 'other' as last resort")
                        classifications[place['name']] = "other"
            
            print(f"Classified batch {i//batch_size + 1}/{(len(places_batch)-1)//batch_size + 1} ({len(classifications)}/{len(places_batch)} total)")
            
        except Exception as e:
            error_type = type(e).__name__
            error_msg = str(e)
            print(f"Error classifying batch {i//batch_size + 1}: {error_type}: {error_msg}")
            
            # Check for common API errors
            if "insufficient_quota" in error_msg.lower() or "billing" in error_msg.lower():
                print("\n⚠️  ERROR: Out of API credits or billing issue!")
                print("Please check your OpenAI account at https://platform.openai.com/account/billing")
                print("Saving progress so far...")
                break
            elif "rate_limit" in error_msg.lower():
                print("\n⚠️  WARNING: Rate limit hit. Waiting 60 seconds...")
                import time
                time.sleep(60)
                # Retry this batch
                i -= batch_size
                continue
            else:
                # Fallback: try to infer from names rather than defaulting to "other"
                print(f"  ⚠️  Error occurred, attempting to infer classifications from names...")
                for place in batch:
                    name_lower = place['name'].lower()
                    # Try to infer cuisine type from name
                    if any(word in name_lower for word in ['coffee', 'cafe', 'espresso', 'barista']):
                        classifications[place['name']] = "cafe"
                    elif any(word in name_lower for word in ['bakery', 'bread', 'pastry']):
                        classifications[place['name']] = "bakery"
                    elif any(word in name_lower for word in ['sushi', 'ramen', 'udon', 'tonkatsu', 'japanese']):
                        classifications[place['name']] = "japanese"
                    elif any(word in name_lower for word in ['pizza', 'pasta', 'italian', 'napoli']):
                        classifications[place['name']] = "italian"
                    elif any(word in name_lower for word in ['bulgogi', 'galbi', 'jjigae', 'bibimbap', 'korean']):
                        classifications[place['name']] = "korean"
                    elif any(word in name_lower for word in ['jjajang', 'jjamppong', 'dim sum', 'chinese']):
                        classifications[place['name']] = "chinese"
                    elif any(word in name_lower for word in ['bbq', 'barbecue', 'grill']):
                        classifications[place['name']] = "barbecue"
                    elif any(word in name_lower for word in ['seafood', 'sashimi', 'raw fish']):
                        classifications[place['name']] = "seafood"
                    else:
                        print(f"    Could not infer for '{place['name']}', using 'other'")
                        classifications[place['name']] = "other"
    
    return classifications

def main():
    # Load places_classified.json (or places_translated.json if it doesn't exist)
    import os
    if os.path.exists('places_classified.json'):
        print("Loading places_classified.json...")
        with open('places_classified.json', 'r', encoding='utf-8') as f:
            places = json.load(f)
    else:
        print("Loading places_translated.json...")
        with open('places_translated.json', 'r', encoding='utf-8') as f:
            places = json.load(f)
    
    print(f"Total places: {len(places)}")
    
    # Re-classify ALL places for better accuracy with improved model and prompts
    places_to_classify = places
    print(f"Re-classifying all {len(places_to_classify)} places with improved model and prompts...")
    
    if len(places_to_classify) == 0:
        print("No places to classify!")
        return
    
    # Classify in batches
    print("\nStarting cuisine classification...")
    classifications = classify_batch(places_to_classify, batch_size=50)
    
    # Update places with classifications
    print("\nUpdating places...")
    updated_count = 0
    for place in places:
        if place['name'] in classifications:
            place['cuisine'] = classifications[place['name']]
            updated_count += 1
    
    # Save to new file
    print(f"\nSaving {updated_count} classifications to places_classified.json...")
    with open('places_classified.json', 'w', encoding='utf-8') as f:
        json.dump(places, f, ensure_ascii=False, indent=2)
    
    remaining = len([p for p in places if p.get('cuisine') == 'TODO' or p.get('cuisine') == 'other'])
    print(f"\nDone! Re-classified {updated_count} places.")
    if remaining > 0:
        print(f"⚠️  {remaining} places still have 'TODO' or 'other' (may need manual review)")
    print("Updated file saved as places_classified.json")

if __name__ == "__main__":
    main()

