from fastapi import APIRouter, HTTPException, Path

from app.core.config import get_settings
from app.models.schemas import ErrorResponse, Recipe
from app.services.dish_suggester import load_dish_db
from app.services.recipe_generator import build_recipe
from app.services.video_generator import generate_cooking_video, get_video_job

router = APIRouter(tags=["video"])


@router.get(
    "/recipe-video/{dish_name}",
    responses={404: {"model": ErrorResponse}},
    summary="Generate AI cooking video for a recipe",
)
def get_recipe_video(
    dish_name: str = Path(..., description="Dish name, case-insensitive"),
):
    """
    Build a video-friendly prompt from a dish's recipe and (optionally) trigger
    an external AI video generation service.

    The current implementation returns:
      - the constructed prompt
      - placeholder video_url and job_id fields
    so that the API is callable even before wiring a real video provider.
    """
    settings = get_settings()
    dishes = load_dish_db(settings.dishes_path)

    target = None
    for dish in dishes:
        if dish["name"].lower() == dish_name.lower():
            target = dish
            break

    if target is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    # For now we assume all ingredients for the dish are available when
    # building the base recipe used to drive the video.
    detected = target.get("ingredients", []) + target.get("optional", [])
    recipe_data = build_recipe(target, detected)
    recipe = Recipe(**recipe_data)

    video_info = generate_cooking_video(recipe)
    return {
        "dish": recipe.dish,
        "prompt": video_info["prompt"],
        "video_url": video_info["video_url"],
        "job_id": video_info["job_id"],
        "status": video_info.get("status"),
    }


@router.get(
    "/recipe-video/status/{job_id}",
    summary="Check AI video generation status",
)
def get_recipe_video_status(job_id: str = Path(..., description="Video job id")):
    """
    Poll the configured provider for job status.
    """
    settings = get_settings()
    if (settings.video_provider or "mock").lower() == "mock":
        # Keep endpoint callable even in mock mode.
        return {
            "job_id": job_id,
            "status": "mock",
            "video_url": "https://example.com/videos/mock_cooking_video.mp4",
        }

    info = get_video_job(job_id)
    return {
        "job_id": info.get("job_id") or job_id,
        "status": info.get("status"),
        "video_url": info.get("video_url"),
    }

