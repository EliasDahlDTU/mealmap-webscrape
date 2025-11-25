"""
Review Distribution Visualizer
Simulates the distribution of 1000 extra reviews across 500 meals
Each meal gets at least 1 review, then we distribute 1000 more
"""

import random
import statistics
from collections import Counter
from typing import List

# Configuration
TOTAL_MEALS = 500
GUARANTEED_REVIEWS = 500  # 1 per meal
EXTRA_REVIEWS = 1000
TOTAL_REVIEWS = GUARANTEED_REVIEWS + EXTRA_REVIEWS

# Distribution weights for extra reviews per meal (1-10 extra reviews)
# Most probability at 1 extra, less at 2, quickly dwindling
# Using exponential decay: weight = base^(10-n) where base makes it sum nicely
EXTRA_REVIEW_WEIGHTS = [
    100,  # 1 extra review (most common)
    50,   # 2 extra reviews
    25,   # 3 extra reviews
    12,   # 4 extra reviews
    6,    # 5 extra reviews
    3,    # 6 extra reviews
    2,    # 7 extra reviews
    1,    # 8 extra reviews
    1,    # 9 extra reviews
    1,    # 10 extra reviews
]

# Normalize to probabilities
EXTRA_REVIEW_PROBS = [w / sum(EXTRA_REVIEW_WEIGHTS) for w in EXTRA_REVIEW_WEIGHTS]


def sample_extra_reviews() -> int:
    """
    Sample number of extra reviews (1-10) using the distribution.
    """
    return random.choices(range(1, 11), weights=EXTRA_REVIEW_WEIGHTS)[0]


def distribute_reviews() -> List[int]:
    """
    Distribute reviews across meals.
    Each meal gets at least 1, then we distribute 1000 extra reviews.
    """
    # Start with 1 review per meal
    meal_reviews = [1] * TOTAL_MEALS
    
    # Distribute 1000 extra reviews
    extra_distributed = 0
    while extra_distributed < EXTRA_REVIEWS:
        # Pick a random meal
        meal_idx = random.randint(0, TOTAL_MEALS - 1)
        
        # Sample how many extra reviews to add (but don't exceed remaining)
        remaining = EXTRA_REVIEWS - extra_distributed
        max_extra = min(10, remaining)
        
        if max_extra > 0:
            # Sample from 1 to max_extra, weighted by our distribution
            weights = EXTRA_REVIEW_WEIGHTS[:max_extra]
            if weights:
                num_extra = random.choices(range(1, max_extra + 1), weights=weights)[0]
                num_extra = min(num_extra, remaining)  # Don't exceed remaining
                
                meal_reviews[meal_idx] += num_extra
                extra_distributed += num_extra
    
    return meal_reviews


def analyze_distribution(reviews: List[int]) -> dict:
    """
    Analyze the review distribution and return statistics.
    """
    return {
        "total_reviews": sum(reviews),
        "total_meals": len(reviews),
        "average": statistics.mean(reviews),
        "median": statistics.median(reviews),
        "min": min(reviews),
        "max": max(reviews),
        "std_dev": statistics.stdev(reviews) if len(reviews) > 1 else 0,
        "distribution": dict(Counter(reviews))
    }


def print_stats(stats: dict, iteration: int = None):
    """
    Print statistics in a nice format.
    """
    if iteration is not None:
        print(f"\n{'='*60}")
        print(f"ITERATION {iteration}")
        print(f"{'='*60}")
    else:
        print(f"\n{'='*60}")
        print("DISTRIBUTION STATISTICS")
        print(f"{'='*60}")
    
    print(f"Total Reviews: {stats['total_reviews']}")
    print(f"Total Meals: {stats['total_meals']}")
    print(f"Average Reviews per Meal: {stats['average']:.2f}")
    print(f"Median Reviews per Meal: {stats['median']:.1f}")
    print(f"Min Reviews on a Meal: {stats['min']}")
    print(f"Max Reviews on a Meal: {stats['max']}")
    print(f"Standard Deviation: {stats['std_dev']:.2f}")
    
    # Show distribution histogram
    print(f"\nDistribution:")
    sorted_dist = sorted(stats['distribution'].items())
    for num_reviews, count in sorted_dist:
        bar = "█" * (count // 5)  # Scale for visualization
        print(f"  {num_reviews:2d} reviews: {count:3d} meals {bar}")
    
    print(f"{'='*60}")


def run_simulation(num_iterations: int = 1):
    """
    Run the distribution simulation multiple times and show aggregate stats.
    """
    all_stats = []
    
    for i in range(num_iterations):
        reviews = distribute_reviews()
        stats = analyze_distribution(reviews)
        all_stats.append(stats)
        
        if num_iterations == 1:
            print_stats(stats)
        else:
            print_stats(stats, i + 1)
    
    if num_iterations > 1:
        # Aggregate statistics
        print(f"\n{'='*60}")
        print(f"AGGREGATE STATISTICS ({num_iterations} iterations)")
        print(f"{'='*60}")
        
        avg_means = statistics.mean([s['average'] for s in all_stats])
        avg_medians = statistics.mean([s['median'] for s in all_stats])
        avg_mins = statistics.mean([s['min'] for s in all_stats])
        avg_maxs = statistics.mean([s['max'] for s in all_stats])
        
        print(f"Average Reviews per Meal (across iterations): {avg_means:.2f}")
        print(f"Average Median (across iterations): {avg_medians:.2f}")
        print(f"Average Min (across iterations): {avg_mins:.1f}")
        print(f"Average Max (across iterations): {avg_maxs:.1f}")
        
        # Show range
        all_mins = [s['min'] for s in all_stats]
        all_maxs = [s['max'] for s in all_stats]
        print(f"Min Range: {min(all_mins)} - {max(all_mins)}")
        print(f"Max Range: {min(all_maxs)} - {max(all_maxs)}")
        print(f"{'='*60}\n")


def main():
    """
    Main function - interactive simulation.
    """
    print(f"\n{'='*60}")
    print("REVIEW DISTRIBUTION SIMULATOR")
    print(f"{'='*60}")
    print(f"Configuration:")
    print(f"  Total Meals: {TOTAL_MEALS}")
    print(f"  Guaranteed Reviews: {GUARANTEED_REVIEWS} (1 per meal)")
    print(f"  Extra Reviews to Distribute: {EXTRA_REVIEWS}")
    print(f"  Total Reviews: {TOTAL_REVIEWS}")
    print(f"  Target Average: {TOTAL_REVIEWS / TOTAL_MEALS:.2f} reviews per meal")
    print(f"\nExtra Review Distribution Weights:")
    for i, (weight, prob) in enumerate(zip(EXTRA_REVIEW_WEIGHTS, EXTRA_REVIEW_PROBS), 1):
        print(f"  {i} extra review(s): weight={weight:3d}, prob={prob*100:5.2f}%")
    
    while True:
        print(f"\nOptions:")
        print("1. Run single simulation")
        print("2. Run multiple simulations")
        print("3. Exit")
        
        choice = input("\nEnter choice (1, 2, or 3): ").strip()
        
        if choice == "1":
            run_simulation(1)
        elif choice == "2":
            num = input("How many iterations? ").strip()
            try:
                num_iterations = int(num)
                if num_iterations > 0:
                    run_simulation(num_iterations)
                else:
                    print("Please enter a positive number.")
            except ValueError:
                print("Invalid input. Please enter a number.")
        elif choice == "3":
            print("Exiting. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")


if __name__ == "__main__":
    main()

