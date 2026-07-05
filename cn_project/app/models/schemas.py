from typing import List, Optional

from pydantic import BaseModel, Field


class Ingredient(BaseModel):
    name: str = Field(..., description="Normalized ingredient name")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detector confidence")


class DishSuggestion(BaseModel):
    name: str = Field(..., description="Dish name")
    feasibility_score: float = Field(..., ge=0.0, le=1.0, description="How well detected ingredients cover the dish")
    reasoning: str = Field(..., description="Why this dish was suggested")
    missing_ingredients: List[str] = Field(default_factory=list, description="Ingredients not detected but common")


class AnalyzeImageResponse(BaseModel):
    detected_ingredients: List[Ingredient]
    suggestions: List[DishSuggestion]


class Recipe(BaseModel):
    dish: str
    ingredients: List[str]
    steps: List[str]
    notes: Optional[str] = None


class ErrorResponse(BaseModel):
    detail: str



