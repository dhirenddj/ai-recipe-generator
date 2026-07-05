from fastapi import APIRouter, HTTPException, Path

from app.core.config import get_settings
from app.models.schemas import ErrorResponse, Recipe
from app.services.dish_suggester import load_dish_db
from app.services.recipe_generator import build_recipe

router = APIRouter(tags=["recipes"])


@router.get(
    "/recipe/{dish_name}",
    response_model=Recipe,
    responses={404: {"model": ErrorResponse}},
    summary="Generate recipe and directions for a dish",
)
def get_recipe(
    dish_name: str = Path(..., description="Dish name, case-insensitive"),
):
    settings = get_settings()
    dishes = load_dish_db(settings.dishes_path)

    target = None
    for dish in dishes:
        if dish["name"].lower() == dish_name.lower():
            target = dish
            break

    if target is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    # In a real system we'd persist detected ingredients per user/session.
    # For now assume the recipe is generated with full dish ingredient list.
    detected = target.get("ingredients", []) + target.get("optional", [])
    recipe_data = build_recipe(target, detected)
    return Recipe(**recipe_data)



