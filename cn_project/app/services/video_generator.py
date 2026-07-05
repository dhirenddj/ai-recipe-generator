import time
from typing import Any, Dict, Optional

import httpx

from app.core.config import get_settings
from app.models.schemas import Recipe


def build_video_prompt(recipe: Recipe) -> str:
    """
    Build a natural-language prompt describing how to cook the recipe.
    This prompt is intended for an external AI video generation service.
    """
    ingredients = "\n".join(f"- {item}" for item in recipe.ingredients)
    steps = "\n".join(f"{idx + 1}. {step}" for idx, step in enumerate(recipe.steps))

    return (
        f"Create a short, step-by-step cooking video for the dish '{recipe.dish}'.\n\n"
        f"Ingredients:\n{ingredients}\n\n"
        f"Steps:\n{steps}\n\n"
        "Style: overhead kitchen shot, clear close-ups of ingredients and actions, "
        "legible on-screen captions for each step, friendly pacing, natural lighting."
    )


def _mock_video(prompt: str) -> Dict[str, Any]:
    return {
        "status": "mock",
        "video_url": "https://example.com/videos/mock_cooking_video.mp4",
        "job_id": "mock-job-id-123",
        "raw": {"prompt": prompt},
    }


def _replicate_start_prediction(prompt: str) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.replicate_api_token or not settings.replicate_model_version:
        return {
            "status": "error",
            "video_url": None,
            "job_id": None,
            "raw": {
                "detail": "Replicate is not configured. Set APP_REPLICATE_API_TOKEN and APP_REPLICATE_MODEL_VERSION."
            },
        }

    headers = {
        "Authorization": f"Token {settings.replicate_api_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "version": settings.replicate_model_version,
        "input": {
            # Most text-to-video models accept "prompt". If your chosen model uses
            # different keys, adjust here.
            "prompt": prompt,
        },
    }

    with httpx.Client(timeout=60) as client:
        resp = client.post("https://api.replicate.com/v1/predictions", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    return {
        "status": data.get("status"),
        "job_id": data.get("id"),
        "video_url": _extract_replicate_output_url(data),
        "raw": data,
    }


def _replicate_get_prediction(job_id: str) -> Dict[str, Any]:
    settings = get_settings()
    headers = {"Authorization": f"Token {settings.replicate_api_token}"}

    with httpx.Client(timeout=60) as client:
        resp = client.get(f"https://api.replicate.com/v1/predictions/{job_id}", headers=headers)
        resp.raise_for_status()
        data = resp.json()

    return {
        "status": data.get("status"),
        "job_id": data.get("id"),
        "video_url": _extract_replicate_output_url(data),
        "raw": data,
    }


def _extract_replicate_output_url(prediction: Dict[str, Any]) -> Optional[str]:
    """
    Replicate models often return:
      - output: string URL
      - output: [url1, url2, ...]
      - output: { ... }
    We'll extract the first URL-like string we can find.
    """
    output = prediction.get("output")
    if isinstance(output, str):
        return output
    if isinstance(output, list) and output:
        for item in output:
            if isinstance(item, str) and item.startswith(("http://", "https://")):
                return item
    if isinstance(output, dict):
        for v in output.values():
            if isinstance(v, str) and v.startswith(("http://", "https://")):
                return v
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, str) and item.startswith(("http://", "https://")):
                        return item
    return None


def start_video_job(prompt: str) -> Dict[str, Any]:
    settings = get_settings()
    provider = (settings.video_provider or "mock").lower()
    if provider == "replicate":
        return _replicate_start_prediction(prompt)
    return _mock_video(prompt)


def get_video_job(job_id: str) -> Dict[str, Any]:
    settings = get_settings()
    provider = (settings.video_provider or "mock").lower()
    if provider == "replicate":
        return _replicate_get_prediction(job_id)
    return {"status": "mock", "job_id": job_id, "video_url": "https://example.com/videos/mock_cooking_video.mp4", "raw": {}}


def generate_cooking_video(recipe: Recipe) -> Dict[str, str]:
    """
    High-level helper used by the API to go from Recipe -> video metadata.
    """
    """
    Starts a video job and optionally polls briefly for completion.
    For long-running jobs, the caller can poll via the status endpoint.
    """
    settings = get_settings()
    prompt = build_video_prompt(recipe)
    started = start_video_job(prompt)

    job_id = started.get("job_id")
    status = started.get("status")
    video_url = started.get("video_url")

    # If we already got a URL, return immediately.
    if video_url:
        return {"prompt": prompt, "video_url": video_url, "job_id": job_id, "status": status}

    # Poll for a short time to improve UX.
    if job_id and (settings.video_provider or "").lower() == "replicate":
        deadline = time.time() + max(1, settings.video_poll_seconds)
        while time.time() < deadline:
            time.sleep(max(0.5, float(settings.video_poll_interval_seconds)))
            current = get_video_job(job_id)
            status = current.get("status")
            video_url = current.get("video_url")
            if status in {"succeeded", "failed", "canceled"} or video_url:
                break

    return {"prompt": prompt, "video_url": video_url, "job_id": job_id, "status": status}

