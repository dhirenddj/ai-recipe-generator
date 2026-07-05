from typing import Dict, List, Tuple


def split_available_missing(
    dish: Dict,
    detected: List[str],
) -> Tuple[List[str], List[str]]:
    required = dish.get("ingredients", [])
    optional = dish.get("optional", [])
    detected_set = set(detected)
    available = [i for i in required + optional if i in detected_set]
    missing = [i for i in required if i not in detected_set]
    return available, missing


def format_ingredient_list(
    dish: Dict,
    detected: List[str],
) -> List[str]:
    available, missing = split_available_missing(dish, detected)
    lines = []
    # Prefer quantities if provided, otherwise just the name.
    qty_map = {item["name"]: item["qty"] for item in dish.get("ingredient_details", [])}
    for name in available:
        qty = qty_map.get(name)
        lines.append(f"{qty} {name}" if qty else name)
    for name in missing:
        qty = qty_map.get(name)
        label = f"{qty} {name}" if qty else name
        lines.append(f"{label} (missing, optional substitute)")
    return lines


def generate_steps(dish: Dict, detected: List[str]) -> List[str]:
    steps = dish.get("steps")
    if steps:
        return steps

    # Fallback template if steps are not provided in DB.
    available, missing = split_available_missing(dish, detected)
    steps = [
        f"Prep available ingredients: {', '.join(available) or 'none'}.",
        "Heat pan or oven as appropriate for the dish.",
        "Cook ingredients in logical order (aromatics first, proteins, then starch/veg).",
        "Season and taste as you go.",
    ]
    if missing:
        steps.append(
            f"Note: missing {', '.join(missing)}. Consider substitutes or skip steps requiring them."
        )
    steps.append("Serve and adjust seasoning.")
    return steps


def build_recipe(dish: Dict, detected: List[str]) -> Dict:
    ingredients = format_ingredient_list(dish, detected)
    steps = generate_steps(dish, detected)
    notes = None
    missing_required = [i for i in dish.get("ingredients", []) if i not in detected]
    if missing_required:
        notes = (
            "Some required ingredients are missing: "
            + ", ".join(missing_required)
            + ". Steps and quantities adjusted accordingly."
        )

    return {
        "dish": dish["name"],
        "ingredients": ingredients,
        "steps": steps,
        "notes": notes,
    }



