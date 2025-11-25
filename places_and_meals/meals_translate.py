import json
import re
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def translate_batch(names_to_translate, batch_size=50):
    """Translate a batch of meal names to English"""
    translations = {}
    
    for i in range(0, len(names_to_translate), batch_size):
        batch = names_to_translate[i:i+batch_size]
        
        # Create a prompt with numbered list
        prompt = "Translate the following meal/drink names to English. If a name is already in English, leave it as is. Return ONLY a JSON array of translations in the same order, with no additional text:\n\n"
        for idx, name in enumerate(batch, 1):
            prompt += f"{idx}. {name}\n"
        
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",  # Using mini for cost efficiency
                messages=[
                    {"role": "system", "content": "You are a translator. Translate meal and drink names to English. If a name is already in English, return it unchanged. Return only the translations as a JSON array, maintaining the exact order."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            # Extract the translation
            translated_text = response.choices[0].message.content.strip()
            
            # Try to parse as JSON array
            try:
                # Remove markdown code blocks if present
                if translated_text.startswith("```"):
                    translated_text = translated_text.split("```")[1]
                    if translated_text.startswith("json"):
                        translated_text = translated_text[4:]
                    translated_text = translated_text.strip()
                
                translated_list = json.loads(translated_text)
                
                # Map translations to original names
                for original_name, english_name in zip(batch, translated_list):
                    translations[original_name] = english_name
                    
            except json.JSONDecodeError:
                # If not JSON, try to extract lines
                lines = [line.strip() for line in translated_text.split('\n') if line.strip()]
                for original_name, english_name in zip(batch, lines):
                    # Clean up the line (remove numbering, etc.)
                    english_name = re.sub(r'^\d+\.\s*', '', english_name)
                    english_name = english_name.strip('"\'')
                    translations[original_name] = english_name
                    
            print(f"Translated batch {i//batch_size + 1}/{(len(names_to_translate)-1)//batch_size + 1} ({len(translations)}/{len(names_to_translate)} total)")
            
        except Exception as e:
            print(f"Error translating batch: {e}")
            # Fallback: keep original names
            for name in batch:
                translations[name] = name
    
    return translations

def main():
    # Load meals.json
    print("Loading meals.json...")
    with open('meals.json', 'r', encoding='utf-8') as f:
        meals = json.load(f)
    
    print(f"Total meals: {len(meals)}")
    
    # Collect all unique meal names (let the model decide what needs translation)
    all_meal_names = {}
    for idx, meal in enumerate(meals):
        meal_name = meal.get('meal_name', '')
        if meal_name:
            all_meal_names[meal_name] = idx
    
    print(f"Unique meal names: {len(all_meal_names)}")
    
    if len(all_meal_names) == 0:
        print("No meal names found!")
        return
    
    # Get unique names to translate
    unique_names = list(all_meal_names.keys())
    
    # Translate in batches
    print("\nStarting translation...")
    translations = translate_batch(unique_names, batch_size=50)
    
    # Update meals with translations
    print("\nUpdating meals...")
    updated_count = 0
    for meal in meals:
        meal_name = meal.get('meal_name', '')
        if meal_name in translations:
            meal['meal_name'] = translations[meal_name]
            updated_count += 1
    
    # Save to new file
    print(f"\nSaving {updated_count} translations to meals_translated.json...")
    with open('meals_translated.json', 'w', encoding='utf-8') as f:
        json.dump(meals, f, ensure_ascii=False, indent=2)
    
    print(f"\nDone! Translated {updated_count} meal names.")
    print("Original meals.json is unchanged. Translated file saved as meals_translated.json")

if __name__ == "__main__":
    main()
