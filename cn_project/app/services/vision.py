import threading
from typing import List, Tuple

import torch
from PIL import Image
from torchvision.models.detection import (
    fasterrcnn_resnet50_fpn,
    FasterRCNN_ResNet50_FPN_Weights,
)

try:
    import clip
    CLIP_AVAILABLE = True
except ImportError:
    CLIP_AVAILABLE = False

from app.core.config import get_settings
from app.services.ingredient_processor import normalize_and_dedupe
from app.services.ocr_extractor import extract_ingredients_from_labels

_model = None
_clip_model = None
_clip_preprocess = None
_model_lock = threading.Lock()

# Containers to filter out - these are not ingredients
CONTAINER_OBJECTS = {
    "bowl", "bottle", "cup", "wine glass", "vase", "plate", "fork", "knife", 
    "spoon", "dining table", "chair", "couch", "potted plant", "bed", "toilet",
    "tv", "laptop", "mouse", "remote", "keyboard", "cell phone", "microwave",
    "oven", "toaster", "sink", "refrigerator", "book", "clock", "scissors"
}

# Food items that COCO can detect
COCO_FOOD_ITEMS = {
    "banana", "apple", "sandwich", "orange", "broccoli", "carrot", "hot dog",
    "pizza", "donut", "cake", "chair"  # Note: some food items might be misclassified
}

# Extended food ingredient list for CLIP classification
# Note: citrus fruits listed separately to help CLIP distinguish them
FOOD_INGREDIENTS = [
    "tomato", "onion", "garlic", "potato", "carrot", "bell pepper", "eggplant",
    "broccoli", "cauliflower", "cabbage", "lettuce", "spinach", "cucumber",
    "zucchini", "mushroom", "corn", "peas", "beans", "rice", "pasta", "noodles",
    "bread", "chicken", "beef", "pork", "fish", "salmon", "shrimp", "egg",
    "cheese", "milk", "butter", "yogurt", "apple", "banana", 
    "lemon", "lime", "orange",  # Citrus fruits - keep separate
    "strawberry", "grape", "avocado", "olive", "peach",
    "herbs", "ginger", "turmeric", "coriander", "basil", "oregano", "thyme", 
    "parsley", "cilantro",
    # Condiments / staples that show up in fridge shots
    "hummus", "pickles", "mustard", "mayonnaise", "ketchup", "olive oil", "tomato sauce", "pesto",
]


def load_model():
    """
    Lazy-load a pretrained detector. Using torchvision COCO detector so the project
    is runnable without custom weights. Ingredient coverage is limited but provides
    a foundation for swapping to a food-specific model later.
    """
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                weights = FasterRCNN_ResNet50_FPN_Weights.DEFAULT
                model = fasterrcnn_resnet50_fpn(weights=weights)
                model.eval()
                _model = model
    return _model


def load_clip_model():
    """
    Lazy-load CLIP model for zero-shot food classification.
    Falls back gracefully if CLIP is not installed.
    """
    global _clip_model, _clip_preprocess
    if not CLIP_AVAILABLE:
        return None, None
    
    if _clip_model is None:
        with _model_lock:
            if _clip_model is None:
                try:
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                    _clip_model, _clip_preprocess = clip.load("ViT-B/32", device=device)
                    _clip_model.eval()
                except Exception:
                    # If CLIP fails to load, continue without it
                    return None, None
    return _clip_model, _clip_preprocess


def classify_with_clip(image: Image.Image, ingredient_list: List[str]) -> List[Tuple[str, float]]:
    """
    Use CLIP to classify food items in the image.
    Returns list of (ingredient_name, confidence_score).
    """
    clip_model, clip_preprocess = load_clip_model()
    if clip_model is None or clip_preprocess is None:
        return []
    
    try:
        device = next(clip_model.parameters()).device
        image_tensor = clip_preprocess(image).unsqueeze(0).to(device)
        
        # Create text prompts for each ingredient
        text_inputs = torch.cat([clip.tokenize(f"a photo of {ingredient}") for ingredient in ingredient_list]).to(device)
        
        with torch.no_grad():
            # Get image and text features
            image_features = clip_model.encode_image(image_tensor)
            text_features = clip_model.encode_text(text_inputs)
            
            # Normalize features
            image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            
            # Compute similarity (cosine similarity)
            similarity = (100.0 * image_features @ text_features.T).softmax(dim=-1)
            
            # Get top matches
            results = []
            for idx, ingredient in enumerate(ingredient_list):
                score = float(similarity[0][idx])
                if score > 0.05:  # Threshold for CLIP matches
                    results.append((ingredient, score))
            
            # Sort by confidence
            results.sort(key=lambda x: x[1], reverse=True)
            return results
    except Exception as e:
        # If CLIP fails, return empty list
        print(f"CLIP classification error: {e}")
        return []


def detect_ingredients(image: Image.Image) -> List[Tuple[str, float]]:
    """
    Returns a list of (label, confidence).
    Uses both object detection and CLIP classification for better food detection.
    """
    settings = get_settings()
    all_detections = []
    
    # Step 1: Object detection with COCO model
    model = load_model()
    weights = FasterRCNN_ResNet50_FPN_Weights.DEFAULT
    preprocess = weights.transforms()
    tensor_image = preprocess(image)

    with torch.no_grad():
        outputs = model([tensor_image])[0]

    labels = outputs["labels"].tolist()
    scores = outputs["scores"].tolist()
    coco_names = weights.meta["categories"]

    # Filter out containers and non-food items
    food_detections = []
    for label, score in zip(labels, scores):
        if score < settings.score_threshold:
            continue
        name = coco_names[label].lower()
        
        # Skip container objects
        if name in CONTAINER_OBJECTS:
            continue
        
        # Be more strict with citrus fruits - require higher confidence
        # COCO often confuses orange/lemon/lime
        if name in ["orange", "lemon", "lime"]:
            if score < 0.5:  # Higher threshold for citrus
                continue
        
        # Keep food items and other potentially relevant objects
        # COCO has limited food items, so we keep most detections for CLIP to refine
        food_detections.append((name, float(score)))
    
    all_detections.extend(food_detections)
    
    # Step 2: Extract ingredients from labels/text on containers and packages FIRST
    # OCR is most reliable, so we do it before CLIP to establish ground truth
    ocr_results = extract_ingredients_from_labels(image)
    
    # Track OCR-detected ingredients to prefer them over vision detections
    ocr_ingredients = {ingredient for ingredient, _ in ocr_results}
    
    # OCR results are highly reliable when they match, so give them high confidence
    for ingredient, score in ocr_results:
        # OCR matches are very reliable, boost confidence significantly
        adjusted_score = min(1.0, score * 1.2)
        all_detections.append((ingredient, adjusted_score))
    
    # Step 3: Use CLIP for zero-shot food classification
    # This helps identify food items that COCO might miss
    clip_results = classify_with_clip(image, FOOD_INGREDIENTS)
    
    # Merge CLIP results with object detection results
    # But if OCR found an ingredient, prefer OCR over CLIP for similar items
    for ingredient, score in clip_results:
        # If OCR found a similar ingredient, reduce CLIP confidence for conflicting ones
        if ingredient in ["orange", "lemon", "lime"]:
            # Check if OCR found a different citrus fruit
            if ocr_ingredients and ingredient not in ocr_ingredients:
                # If OCR found lemon/lime but CLIP says orange, reduce confidence
                conflicting_citrus = ocr_ingredients & {"orange", "lemon", "lime"}
                if conflicting_citrus:
                    score = score * 0.3  # Heavily penalize conflicting citrus detection
        
        # Boost CLIP confidence slightly as it's more food-specific
        adjusted_score = min(1.0, score * 1.2)
        all_detections.append((ingredient, adjusted_score))
    
    # Normalize and dedupe (merging similar labels)
    cleaned = normalize_and_dedupe(all_detections)
    return cleaned[: settings.top_k]


