"""
OCR-based text extraction from images to identify ingredients from labels.
Uses EasyOCR for text recognition, which works well on product labels and packaging.
"""
import re
from typing import List, Tuple

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

from PIL import Image

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

from app.services.ingredient_processor import CANONICAL_MAP, normalize_ingredient

# Common words/phrases to filter out from OCR results
OCR_NOISE_WORDS = {
    "ingredients", "contains", "may contain", "allergen", "nutrition", "facts",
    "serving", "size", "calories", "protein", "fat", "carbohydrate", "sodium",
    "vitamin", "mineral", "organic", "natural", "fresh", "pure", "premium",
    "net", "wt", "oz", "lb", "g", "kg", "ml", "l", "fl", "oz", "per", "serving",
    "product", "of", "the", "and", "or", "with", "from", "made", "packed",
    "distributed", "by", "company", "inc", "llc", "ltd", "copyright", "tm", "r",
    "best", "before", "exp", "expires", "use", "by", "date", "manufactured",
    "packaged", "store", "refrigerate", "keep", "frozen", "chilled"
}

# Common brand names and non-ingredient words
BRAND_NOISE = {
    "kellogg", "nestle", "kraft", "heinz", "campbell", "unilever", "pepsico",
    "coca", "cola", "pepsi", "dannon", "yoplait", "general", "mills", "quaker"
}


def extract_text_from_image(image: Image.Image) -> List[str]:
    """
    Extract all text from image using OCR.
    Returns list of extracted text strings.
    """
    if not EASYOCR_AVAILABLE or not NUMPY_AVAILABLE:
        return []
    
    try:
        # Initialize EasyOCR reader (English)
        reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        
        # Convert PIL Image to numpy array
        img_array = np.array(image)
        
        # Extract text
        results = reader.readtext(img_array)
        
        # Extract text strings
        extracted_texts = []
        for (bbox, text, confidence) in results:
            if confidence > 0.3:  # Filter low confidence detections
                # Clean text
                cleaned = text.strip().lower()
                if cleaned and len(cleaned) > 1:
                    extracted_texts.append(cleaned)
        
        return extracted_texts
    except Exception as e:
        print(f"OCR extraction error: {e}")
        return []


def match_text_to_ingredients(extracted_texts: List[str]) -> List[Tuple[str, float]]:
    """
    Match extracted OCR text to ingredient names.
    Returns list of (ingredient_name, confidence_score).
    """
    if not extracted_texts:
        return []
    
    # Combine all text into one string for pattern matching
    full_text = " ".join(extracted_texts).lower()
    
    # Get all known ingredient names (from canonical map and extended list)
    all_ingredients = set(CANONICAL_MAP.keys()) | set(CANONICAL_MAP.values())
    
    # Also check for common ingredient patterns
    ingredient_matches = []
    
    # Direct word matching
    words_in_text = re.findall(r'\b\w+\b', full_text)
    
    for word in words_in_text:
        # Skip noise words
        if word in OCR_NOISE_WORDS or word in BRAND_NOISE:
            continue
        
        # Skip very short words
        if len(word) < 3:
            continue
        
        # Special handling for citrus fruits - be more strict
        # Only match if it's clearly an ingredient, not part of a brand name
        if word in ["orange", "lemon", "lime"]:
            # Check if it's part of a brand name (e.g., "ORANGE JUICE" brand)
            # Look for context clues
            word_idx = full_text.find(word)
            if word_idx > 0:
                # Check if preceded by brand indicators
                context_before = full_text[max(0, word_idx-20):word_idx].lower()
                if any(brand in context_before for brand in ["brand", "tm", "r", "inc", "llc"]):
                    continue  # Skip if it's part of a brand name
        
        # Check if word matches an ingredient
        normalized = normalize_ingredient(word)
        if normalized in all_ingredients:
            # Higher confidence for exact matches
            ingredient_matches.append((normalized, 0.85))
        elif word in all_ingredients:
            ingredient_matches.append((word, 0.80))
    
    # Phrase matching for multi-word ingredients / common label phrases
    # These are high-signal strings often found on jars/tubs/packaging.
    ingredient_phrases = [
        "bell pepper",
        "red pepper",
        "roasted red peppers",
        "roasted peppers",
        "red onion",
        "sweet potato",
        "green beans",
        "cherry tomato",
        "garlic clove",
        "olive oil",
        "green olives",
        "pitted green olives",
        "kalamata olives",
        "coconut milk",
        "tomato sauce",
        "pasta sauce",
        "hot sauce",
        "soy sauce",
        "mayonnaise",
        "mustard",
        "hummus",
        "greek yogurt",
        "plain yogurt",
        "pickles",
    ]
    
    for phrase in ingredient_phrases:
        if phrase in full_text:
            normalized = normalize_ingredient(phrase)
            ingredient_matches.append((normalized, 0.90))
    
    # Fuzzy matching for common variations
    # Check for partial matches (e.g., "tomatoes" contains "tomato")
    for ingredient in all_ingredients:
        if len(ingredient) > 4:  # Only for longer ingredient names
            # Check if ingredient name appears in text
            if ingredient in full_text:
                # Check if it's not part of a noise word
                pattern = r'\b' + re.escape(ingredient) + r'\b'
                if re.search(pattern, full_text):
                    ingredient_matches.append((ingredient, 0.75))
    
    # Deduplicate and return
    seen = set()
    unique_matches = []
    for ingredient, score in ingredient_matches:
        if ingredient not in seen:
            seen.add(ingredient)
            unique_matches.append((ingredient, score))
    
    return unique_matches


def extract_ingredients_from_labels(image: Image.Image) -> List[Tuple[str, float]]:
    """
    Main function to extract ingredients from labels in image.
    Returns list of (ingredient_name, confidence_score).
    """
    if not EASYOCR_AVAILABLE:
        return []
    
    try:
        # Extract text from image
        extracted_texts = extract_text_from_image(image)
        
        if not extracted_texts:
            return []
        
        # Match text to ingredients
        ingredient_matches = match_text_to_ingredients(extracted_texts)
        
        return ingredient_matches
    except Exception as e:
        print(f"Label extraction error: {e}")
        return []
