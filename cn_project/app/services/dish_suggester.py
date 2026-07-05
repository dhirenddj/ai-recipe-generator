import json
from pathlib import Path
from typing import Dict, List, Tuple


def load_dish_db(path: Path) -> List[Dict]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def score_dish(
    detected: List[str],
    dish: Dict,
) -> Tuple[float, List[str], str]:
    """
    Returns (feasibility_score, missing_ingredients, reasoning)
    """
    required = set(dish.get("ingredients", []))
    optional = set(dish.get("optional", []))
    detected_set = set(detected)

    matched_required = required & detected_set
    matched_optional = optional & detected_set
    missing_required = required - detected_set

    if not required:
        return 0.0, [], "No ingredient data available"

    coverage = len(matched_required) / max(len(required), 1)
    optional_boost = 0.1 * len(matched_optional)
    score = min(1.0, coverage + optional_boost)

    reasoning_parts = [
        f"Matched required: {', '.join(sorted(matched_required)) or 'none'}",
        f"Matched optional: {', '.join(sorted(matched_optional)) or 'none'}",
    ]
    if missing_required:
        reasoning_parts.append(f"Missing required: {', '.join(sorted(missing_required))}")
    return score, sorted(missing_required), "; ".join(reasoning_parts)


def suggest_dishes(
    detected: List[str],
    dishes: List[Dict],
    limit: int = 8,
) -> List[Dict]:
    scored = []
    for dish in dishes:
        score, missing, reasoning = score_dish(detected, dish)
        if score <= 0.05:
            continue
        scored.append(
            {
                "name": dish["name"],
                "feasibility_score": round(score, 3),
                "reasoning": reasoning,
                "missing_ingredients": missing,
                "base": dish,
            }
        )
    scored.sort(key=lambda d: d["feasibility_score"], reverse=True)
    return scored[:limit]



