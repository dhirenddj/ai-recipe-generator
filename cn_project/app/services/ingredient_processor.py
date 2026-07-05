from typing import Iterable, List, Tuple


# Extended normalization map with synonyms and common variations
CANONICAL_MAP = {
    # Vegetables
    "bell pepper": "bell pepper",
    "pepper": "bell pepper",
    "capsicum": "bell pepper",
    "green pepper": "bell pepper",
    "red pepper": "bell pepper",
    "yellow pepper": "bell pepper",
    "tomato": "tomato",
    "tomatoes": "tomato",
    "cherry tomato": "tomato",
    "onion": "onion",
    "red onion": "onion",
    "yellow onion": "onion",
    "white onion": "onion",
    "garlic": "garlic",
    "clove": "garlic",
    "garlic clove": "garlic",
    "egg": "egg",
    "eggs": "egg",
    "eggplant": "eggplant",
    "aubergine": "eggplant",
    "potato": "potato",
    "potatoes": "potato",
    "sweet potato": "potato",
    "carrot": "carrot",
    "carrots": "carrot",
    "lettuce": "lettuce",
    "cabbage": "cabbage",
    "broccoli": "broccoli",
    "cauliflower": "cauliflower",
    "cucumber": "cucumber",
    "zucchini": "zucchini",
    "mushroom": "mushroom",
    "mushrooms": "mushroom",
    "corn": "corn",
    "peas": "peas",
    "green beans": "beans",
    "beans": "beans",
    "spinach": "spinach",
    "avocado": "avocado",
    "olive": "olive",
    "olives": "olive",
    
    # Proteins
    "chicken": "chicken",
    "chicken breast": "chicken",
    "chicken thigh": "chicken",
    "beef": "beef",
    "ground beef": "beef",
    "pork": "pork",
    "fish": "fish",
    "salmon": "salmon",
    "tuna": "fish",
    "shrimp": "shrimp",
    "prawn": "shrimp",
    
    # Grains & Starches
    "rice": "rice",
    "white rice": "rice",
    "brown rice": "rice",
    "pasta": "pasta",
    "spaghetti": "pasta",
    "noodle": "pasta",
    "noodles": "pasta",
    "bread": "bread",
    "bun": "bread",
    "loaf": "bread",
    
    # Dairy
    "milk": "milk",
    "cheese": "cheese",
    "mozzarella": "cheese",
    "cheddar": "cheese",
    "butter": "butter",
    "yogurt": "yogurt",
    "yoghurt": "yogurt",
    "greek yogurt": "yogurt",
    "plain yogurt": "yogurt",
    
    # Fruits
    "apple": "apple",
    "apples": "apple",
    "banana": "banana",
    "bananas": "banana",
    "orange": "orange",
    "oranges": "orange",
    "lemon": "lemon",
    "lemons": "lemon",
    "lime": "lime",  # Fixed: lime should not map to lemon
    "limes": "lime",
    "strawberry": "strawberry",
    "strawberries": "strawberry",
    "grape": "grape",
    "grapes": "grape",
    "peach": "peach",
    "peaches": "peach",

    # Condiments / pantry / fridge staples (label-driven)
    "hummus": "hummus",
    "roasted red peppers": "bell pepper",
    "roasted peppers": "bell pepper",
    "red peppers": "bell pepper",
    "pitted green olives": "olive",
    "green olives": "olive",
    "kalamata olives": "olive",
    "pickles": "pickles",
    "pickle": "pickles",
    "mustard": "mustard",
    "mayonnaise": "mayonnaise",
    "ketchup": "ketchup",
    "hot sauce": "hot sauce",
    "chili sauce": "hot sauce",
    "jam": "jam",
    "jelly": "jam",
    "preserves": "jam",
    "salsa": "salsa",
    "pesto": "pesto",
    "tomato sauce": "tomato",
    "pasta sauce": "tomato",
    "soy sauce": "soy sauce",
    "vinegar": "vinegar",
    "olive oil": "olive oil",
    
    # Herbs & Spices
    "herbs": "herbs",
    "ginger": "ginger",
    "turmeric": "turmeric",
    "coriander": "coriander",
    "basil": "basil",
    "oregano": "oregano",
    "thyme": "thyme",
    "parsley": "parsley",
    "cilantro": "cilantro",
    
    # Common food items from COCO
    "banana": "banana",
    "apple": "apple",
    "sandwich": "bread",
    "orange": "orange",
    "broccoli": "broccoli",
    "carrot": "carrot",
    "hot dog": "beef",  # Approximation
    "pizza": "cheese",  # Contains multiple ingredients
    "donut": "bread",
    "cake": "bread",
}


def normalize_ingredient(name: str) -> str:
    canonical = name.strip().lower()
    return CANONICAL_MAP.get(canonical, canonical)


# Similar ingredients that might be confused - used for validation
SIMILAR_INGREDIENTS = {
    "orange": {"lemon", "lime"},  # Orange can be confused with lemon/lime
    "lemon": {"orange", "lime"},   # Lemon can be confused with orange/lime
    "lime": {"orange", "lemon"},   # Lime can be confused with orange/lemon
}


def validate_detections(detections: List[Tuple[str, float]]) -> List[Tuple[str, float]]:
    """
    Validate detections to reduce false positives.
    If similar ingredients are detected, prefer the one with higher confidence.
    """
    if not detections:
        return detections
    
    # Create a map of ingredient -> (confidence, index)
    ingredient_map = {}
    for idx, (ingredient, score) in enumerate(detections):
        if ingredient not in ingredient_map or score > ingredient_map[ingredient][0]:
            ingredient_map[ingredient] = (score, idx)
    
    # Check for conflicting similar ingredients
    validated = []
    for ingredient, score in detections:
        # Check if this ingredient has similar alternatives
        if ingredient in SIMILAR_INGREDIENTS:
            similar_set = SIMILAR_INGREDIENTS[ingredient]
            # Check if any similar ingredient was detected
            conflicting = []
            for similar in similar_set:
                if similar in ingredient_map:
                    conflicting.append((similar, ingredient_map[similar][0]))
            
            if conflicting:
                # If we have conflicts, only keep the highest confidence one
                all_options = [(ingredient, score)] + conflicting
                best = max(all_options, key=lambda x: x[1])
                
                # Only add if this is the best option
                if best[0] == ingredient:
                    validated.append((ingredient, score))
                # Skip if a similar ingredient has higher confidence
            else:
                validated.append((ingredient, score))
        else:
            validated.append((ingredient, score))
    
    return validated


def normalize_and_dedupe(items: Iterable[Tuple[str, float]]) -> List[Tuple[str, float]]:
    """
    Normalize names, merge duplicates by keeping the highest confidence.
    Also validates detections to reduce false positives.
    """
    merged = {}
    for name, score in items:
        norm = normalize_ingredient(name)
        if norm in merged:
            merged[norm] = max(merged[norm], score)
        else:
            merged[norm] = score
    
    # Convert to list and validate
    detections = list(merged.items())
    validated = validate_detections(detections)
    
    # Sort by confidence descending
    return sorted(validated, key=lambda x: x[1], reverse=True)



