"""
User Personality Assigner - Assigns personality types to users
30% chance of mixed personalities (two types blended)
"""

import json
import random
import sys
from pathlib import Path
from typing import List, Dict, Optional

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent))
from review_populator import PERSONALITY_TYPES, sample_personality_mixed


def assign_personality_to_user(user_id: str, mixed_probability: float = 0.8) -> Dict:
    """
    Assign a personality (or mixed personality) to a user.
    Default 80% chance of getting a mixed personality.
    """
    primary = random.choice(list(PERSONALITY_TYPES.keys()))
    
    if random.random() < mixed_probability:
        secondary_options = [p for p in PERSONALITY_TYPES.keys() if p != primary]
        secondary = random.choice(secondary_options)
    else:
        secondary = None
    
    user_personality = {
        "user_id": user_id,
        "primary_personality": primary,
        "secondary_personality": secondary,
        "personality_display": (
            f"{PERSONALITY_TYPES[primary]['name']} + {PERSONALITY_TYPES[secondary]['name']}"
            if secondary
            else PERSONALITY_TYPES[primary]['name']
        ),
        "is_mixed": secondary is not None
    }
    
    return user_personality


def assign_personalities_to_users(user_ids: List[str], mixed_probability: float = 0.8) -> List[Dict]:
    """
    Assign personalities to a list of users.
    Default 80% chance of mixed personalities.
    """
    user_personalities = []
    
    for user_id in user_ids:
        personality = assign_personality_to_user(user_id, mixed_probability)
        user_personalities.append(personality)
    
    return user_personalities


def generate_user_personalities(num_users: int, start_id: int = 1, mixed_probability: float = 0.8) -> List[Dict]:
    """
    Generate personalities for a specified number of users.
    Creates user IDs automatically.
    Default 80% chance of mixed personalities.
    """
    user_ids = [f"user_{i:04d}" for i in range(start_id, start_id + num_users)]
    return assign_personalities_to_users(user_ids, mixed_probability)


def save_user_personalities(users: List[Dict], filename: str = "user_personalities.json"):
    """
    Save user personalities to JSON file.
    """
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2, ensure_ascii=False)
    print(f"✓ Saved {len(users)} user personalities to {filename}")


def load_user_personalities(filename: str = "user_personalities.json") -> List[Dict]:
    """
    Load user personalities from JSON file.
    """
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"⚠ {filename} not found. Creating new user personalities.")
        return []


def get_personality_stats(users: List[Dict]) -> Dict:
    """
    Get statistics about personality distribution.
    """
    stats = {
        "total_users": len(users),
        "mixed_personalities": sum(1 for u in users if u.get("is_mixed", False)),
        "single_personalities": sum(1 for u in users if not u.get("is_mixed", False)),
        "primary_personality_counts": {},
        "secondary_personality_counts": {},
        "mixed_combinations": {}
    }
    
    for user in users:
        primary = user["primary_personality"]
        stats["primary_personality_counts"][primary] = stats["primary_personality_counts"].get(primary, 0) + 1
        
        if user.get("is_mixed"):
            secondary = user["secondary_personality"]
            stats["secondary_personality_counts"][secondary] = stats["secondary_personality_counts"].get(secondary, 0) + 1
            
            combo = f"{primary}+{secondary}"
            stats["mixed_combinations"][combo] = stats["mixed_combinations"].get(combo, 0) + 1
    
    return stats


def print_personality_stats(stats: Dict):
    """
    Print personality statistics in a nice format.
    """
    print(f"\n{'='*60}")
    print("PERSONALITY DISTRIBUTION STATS")
    print(f"{'='*60}")
    print(f"Total users: {stats['total_users']}")
    print(f"Single personalities: {stats['single_personalities']} ({stats['single_personalities']/stats['total_users']*100:.1f}%)")
    print(f"Mixed personalities: {stats['mixed_personalities']} ({stats['mixed_personalities']/stats['total_users']*100:.1f}%)")
    print(f"\nTop 5 Primary Personalities:")
    sorted_primary = sorted(stats['primary_personality_counts'].items(), key=lambda x: x[1], reverse=True)[:5]
    for personality, count in sorted_primary:
        print(f"  {PERSONALITY_TYPES[personality]['name']}: {count}")
    print(f"\nTop 5 Mixed Combinations:")
    sorted_mixed = sorted(stats['mixed_combinations'].items(), key=lambda x: x[1], reverse=True)[:5]
    for combo, count in sorted_mixed:
        print(f"  {combo}: {count}")
    print(f"{'='*60}\n")


async def main():
    """
    Main function - generate or manage user personalities.
    """
    print(f"\n{'='*60}")
    print("USER PERSONALITY ASSIGNER")
    print(f"{'='*60}\n")
    
    print("Options:")
    print("1. Generate new user personalities")
    print("2. Load existing user personalities")
    print("3. Add personalities to existing users")
    
    choice = input("\nEnter choice (1, 2, or 3): ").strip()
    
    if choice == "1":
        num_users = int(input("How many users to generate? ").strip())
        mixed_prob = input("Mixed personality probability (default 0.8 for 80%): ").strip()
        mixed_prob = float(mixed_prob) if mixed_prob else 0.8
        users = generate_user_personalities(num_users, mixed_probability=mixed_prob)
        save_user_personalities(users)
        stats = get_personality_stats(users)
        print_personality_stats(stats)
        
    elif choice == "2":
        users = load_user_personalities()
        if users:
            print(f"✓ Loaded {len(users)} user personalities")
            stats = get_personality_stats(users)
            print_personality_stats(stats)
        else:
            print("No existing users found.")
    
    elif choice == "3":
        existing = load_user_personalities()
        num_new = int(input("How many new users to add? ").strip())
        start_id = len(existing) + 1 if existing else 1
        new_users = generate_user_personalities(num_new, start_id)
        all_users = existing + new_users
        save_user_personalities(all_users)
        stats = get_personality_stats(all_users)
        print_personality_stats(stats)
    
    else:
        print("Invalid choice. Exiting.")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

