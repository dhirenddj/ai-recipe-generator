from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    model_name: str = Field("fasterrcnn_resnet50_fpn", description="Torchvision detection model to load")
    score_threshold: float = Field(0.35, description="Confidence cutoff for detections")
    top_k: int = Field(12, description="Max ingredients to return")
    dishes_path: Path = Field(Path(__file__).resolve().parent.parent / "data" / "dishes.json", description="Path to dish database")
    cuisine: str = Field("global", description="Placeholder for future cuisine-specific logic")

    # Video generation (optional)
    video_provider: str = Field("mock", description="Video provider: mock | replicate")
    replicate_api_token: str = Field("", description="Replicate API token")
    replicate_model_version: str = Field(
        "",
        description="Replicate model version ID (required for replicate provider)",
    )
    video_poll_seconds: int = Field(90, description="Max seconds to wait for video result")
    video_poll_interval_seconds: float = Field(2.5, description="Polling interval for async video jobs")

    class Config:
        env_prefix = "APP_"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()



