import json
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

CUISINE_TYPES = [
    "italian", "french", "spanish", "greek", "british",
    "chinese", "japanese", "korean", "thai", "vietnamese", "indian", "filipino",
    "american", "mexican",
    "mediterranean", "african",
    "fusion", "cafe", "bakery", "barbecue", "seafood", "vegetarian_vegan", "other", "unspecified"
]

def main():
    # Load places_classified.json
    print("Loading places_classified.json...")
    with open('places_classified.json', 'r', encoding='utf-8') as f:
        places = json.load(f)
    
    # Get remaining TODO places
    todo_places = [p for p in places if p.get('cuisine') == 'TODO']
    print(f"Found {len(todo_places)} places still needing classification\n")
    
    if len(todo_places) == 0:
        print("No places need classification!")
        return
    
    # Create prompt
    prompt = f"""Classify each restaurant/cafe/place by its cuisine type based on the name. Return ONLY a JSON array of cuisine types in the same order.

Available cuisine types: {', '.join(CUISINE_TYPES)}

Guidelines:
- Use "cafe" for coffee shops, cafes
- Use "bakery" for bakeries
- Use "barbecue" for BBQ places
- Use "seafood" for seafood restaurants
- Use "korean" for Korean restaurants
- Use "japanese" for Japanese restaurants (sushi, ramen, udon)
- Use "chinese" for Chinese restaurants
- Use "italian" for Italian/pizza places
- Use "other" if none fit

Place names:
"""
    for idx, place in enumerate(todo_places, 1):
        prompt += f"{idx}. {place['name']}\n"
    
    print("Calling OpenAI API...")
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a cuisine classifier. Return only a JSON array of cuisine type strings, maintaining the exact order."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )
        
        classified_text = response.choices[0].message.content.strip()
        
        # Clean up JSON
        if classified_text.startswith("```"):
            classified_text = classified_text.split("```")[1]
            if classified_text.startswith("json"):
                classified_text = classified_text[4:]
            classified_text = classified_text.strip()
        
        classified_list = json.loads(classified_text)
        
        # Validate length
        if len(classified_list) != len(todo_places):
            print(f"⚠️  Warning: Expected {len(todo_places)} classifications, got {len(classified_list)}")
            while len(classified_list) < len(todo_places):
                classified_list.append("other")
            classified_list = classified_list[:len(todo_places)]
        
        # Update places
        updated = 0
        for place, cuisine_type in zip(todo_places, classified_list):
            if cuisine_type not in CUISINE_TYPES:
                print(f"Warning: Invalid '{cuisine_type}' for '{place['name']}', using 'other'")
                cuisine_type = "other"
            place['cuisine'] = cuisine_type
            updated += 1
        
        # Save
        print(f"\nUpdating {updated} places...")
        with open('places_classified.json', 'w', encoding='utf-8') as f:
            json.dump(places, f, ensure_ascii=False, indent=2)
        
        print(f"✓ Done! Classified {updated} remaining places.")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

