from io import BytesIO
from typing import List

from fastapi import APIRouter, File, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings
from app.models.schemas import AnalyzeImageResponse, DishSuggestion, Ingredient
from app.services.dish_suggester import load_dish_db, suggest_dishes
from app.services.ingredient_processor import normalize_and_dedupe
from app.services.vision import detect_ingredients

router = APIRouter(tags=["analysis"])


def _read_image(file: UploadFile) -> Image.Image:
    try:
        data = file.file.read()
        image = Image.open(BytesIO(data)).convert("RGB")
        return image
    except UnidentifiedImageError as e:
        raise HTTPException(status_code=400, detail="Unsupported image type") from e
    except Exception as e:  # pragma: no cover - defensive
        raise HTTPException(status_code=500, detail="Failed to read image") from e


@router.post(
    "/analyze-image",
    response_model=AnalyzeImageResponse,
    summary="Detect ingredients and suggest dishes",
)
def analyze_image(file: UploadFile = File(...)):
    settings = get_settings()
    image = _read_image(file)
    raw_detections = detect_ingredients(image)
    normalized = normalize_and_dedupe(raw_detections)

    ingredients: List[Ingredient] = [
        Ingredient(name=name, confidence=score) for name, score in normalized
    ]

    dish_db = load_dish_db(settings.dishes_path)
    suggestions_raw = suggest_dishes([i.name for i in ingredients], dish_db)
    suggestions: List[DishSuggestion] = [
        DishSuggestion(
            name=item["name"],
            feasibility_score=item["feasibility_score"],
            reasoning=item["reasoning"],
            missing_ingredients=item["missing_ingredients"],
        )
        for item in suggestions_raw
    ]

    return AnalyzeImageResponse(detected_ingredients=ingredients, suggestions=suggestions)



