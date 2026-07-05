# CN Project

This repository contains multiple projects:

1. **AI-Based Food Ingredient Detection & Recipe Suggestion System** (Main Project)
2. HTTP Packet Sniffer & Traffic Dashboard

---

# AI-Based Food Ingredient Detection & Recipe Suggestion System

An AI-powered application that detects ingredients from food images and suggests dishes with complete recipes. Built with FastAPI, PyTorch, and computer vision models.

## Features

- **Image Analysis**: Upload or drag & drop photos of food items/ingredients
- **Multi-Modal Detection**: 
  - **Object Detection**: Uses Faster R-CNN to detect visible food items
  - **CLIP Classification**: Identifies ingredients even when inside containers
  - **OCR Label Reading**: Reads text from product labels, ingredient lists, and packaging
- **Container Filtering**: Automatically filters out bowls, bottles, and other containers to focus on food
- **Label Recognition**: Extracts ingredient names from product labels, bottles, packages, and containers
- **Smart Dish Suggestions**: Matches detected ingredients to dishes with feasibility scoring
- **Recipe Generation**: Generates complete recipes with ingredient lists and step-by-step instructions
- **Adaptive Recipes**: Adjusts recipes based on available ingredients, marks missing items as optional
- **Web Interface**: Beautiful drag-and-drop web interface for easy image upload

## Requirements

- Python 3.9+
- PyTorch (CPU or GPU version)
- FastAPI
- PIL/Pillow for image processing

## Installation

1. **Create and activate virtual environment** (if not already done):
```bash
python -m venv .venv
.\.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux
```

2. **Install dependencies**:
```bash
pip install -r requirements.txt
```

3. **Install CLIP for better food detection** (highly recommended):
```bash
pip install git+https://github.com/openai/CLIP.git
```

4. **Install EasyOCR for reading labels** (highly recommended):
```bash
pip install easyocr
```

**Note**: 
- PyTorch installation may take a few minutes. For GPU support, visit [PyTorch's official site](https://pytorch.org/get-started/locally/) for platform-specific instructions.
- **CLIP** significantly improves ingredient detection by identifying food items inside containers (bowls, bottles, etc.). The app works without CLIP but with reduced accuracy.
- **EasyOCR** reads text from product labels, ingredient lists, and packaging to identify ingredients. This is especially useful for packaged foods, bottles, and containers with visible labels. The app works without EasyOCR but won't be able to read labels.

## Running the Application

1. **Start the FastAPI server**:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

2. **Access the API**:
   - API Documentation (Swagger UI): http://localhost:8000/docs
   - Alternative docs (ReDoc): http://localhost:8000/redoc
   - API Base URL: http://localhost:8000

## API Endpoints

### 1. Analyze Image
**POST** `/api/analyze-image`

Upload an image to detect ingredients and get dish suggestions.

**Request**: 
- Form data with `file` field containing an image (JPEG, PNG, etc.)

**Response**:
```json
{
  "detected_ingredients": [
    {"name": "tomato", "confidence": 0.85},
    {"name": "onion", "confidence": 0.78}
  ],
  "suggestions": [
    {
      "name": "Tomato Pasta",
      "feasibility_score": 0.875,
      "reasoning": "Matched required: tomato, onion; Missing required: pasta, garlic",
      "missing_ingredients": ["pasta", "garlic"]
    }
  ]
}
```

**Example using curl**:
```bash
curl -X POST "http://localhost:8000/api/analyze-image" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@path/to/your/image.jpg"
```

**Example using Python**:
```python
import requests

url = "http://localhost:8000/api/analyze-image"
with open("food_image.jpg", "rb") as f:
    response = requests.post(url, files={"file": f})
    print(response.json())
```

### 2. Get Recipe
**GET** `/api/recipe/{dish_name}`

Get a complete recipe for a specific dish.

**Parameters**:
- `dish_name`: Name of the dish (case-insensitive)

**Response**:
```json
{
  "dish": "Tomato Pasta",
  "ingredients": [
    "4-5 medium tomato",
    "400g pasta",
    "3-4 cloves garlic",
    "1 medium onion"
  ],
  "steps": [
    "Boil water in a large pot and cook pasta...",
    "Heat olive oil in a pan..."
  ],
  "notes": null
}
```

**Example**:
```bash
curl "http://localhost:8000/api/recipe/Tomato%20Pasta"
```

### 3. Generate Recipe Video (AI)
**GET** `/api/recipe-video/{dish_name}`

This starts a video generation job (provider-dependent). The response includes:
- `job_id`: the provider job id (if async)
- `status`: job status
- `video_url`: link to the generated video when ready (may be null initially)
- `prompt`: the text prompt sent to the video provider

**Example**:
```bash
curl "http://localhost:8000/api/recipe-video/Tomato%20Pasta"
```

**Check status**:
```bash
curl "http://localhost:8000/api/recipe-video/status/<job_id>"
```

## Project Structure

```
app/
├── main.py                 # FastAPI application entry point
├── api/
│   └── routes/
│       ├── analyze.py      # Image analysis endpoint
│       └── recipe.py       # Recipe generation endpoint
├── core/
│   └── config.py          # Application settings
├── models/
│   └── schemas.py         # Pydantic models for API
├── services/
│   ├── vision.py          # Vision model for ingredient detection
│   ├── ingredient_processor.py  # Ingredient normalization
│   ├── dish_suggester.py  # Dish matching logic
│   └── recipe_generator.py # Recipe generation
└── data/
    └── dishes.json        # Dish database
```

## Configuration

Environment variables (optional, prefixed with `APP_`):
- `APP_SCORE_THRESHOLD`: Confidence threshold for detections (default: 0.35)
- `APP_TOP_K`: Maximum ingredients to return (default: 12)
- `APP_DISHES_PATH`: Path to dishes.json file
- `APP_CUISINE`: Cuisine filter (default: "global")

Video generation (optional):
- `APP_VIDEO_PROVIDER`: `mock` (default) or `replicate`
- `APP_REPLICATE_API_TOKEN`: Replicate API token
- `APP_REPLICATE_MODEL_VERSION`: Replicate model version id
- `APP_VIDEO_POLL_SECONDS`: max seconds to wait in the initial request
- `APP_VIDEO_POLL_INTERVAL_SECONDS`: polling interval

Example:
```bash
export APP_SCORE_THRESHOLD=0.4
export APP_TOP_K=15
```

## How It Works

1. **Image Processing**: User uploads an image via the API or web interface
2. **Multi-Modal Detection**:
   - **Object Detection**: Faster R-CNN detects visible objects in the image
   - **Container Filtering**: Removes non-food containers (bowls, bottles, etc.)
   - **CLIP Classification**: Identifies food items using zero-shot learning, even inside containers
   - **OCR Label Reading**: Extracts text from product labels and matches to ingredient names
3. **Ingredient Normalization**: All detected items are normalized, deduplicated, and mapped to canonical names
4. **Dish Matching**: System matches detected ingredients against a dish database, scoring each dish by ingredient coverage
5. **Recipe Generation**: When a dish is selected, the system generates a complete recipe, adjusting for missing ingredients

## Current Limitations

- CLIP and EasyOCR improve detection significantly but require additional installation
- Dish database is manually curated (8 dishes included as examples)
- Recipe generation uses template-based approach for missing step data
- OCR works best with clear, readable labels and may miss handwritten or very small text
- Some ingredients may still be missed if they're heavily obscured or in unusual presentations

## Future Enhancements

- Integrate food-specific vision models (e.g., Food-101, custom trained models)
- Expand dish database with more cuisines and dishes
- Add LLM-based recipe generation for more creative recipes
- Support for multiple cuisines and dietary preferences
- User session management to remember detected ingredients

## Testing

Test the API using the interactive docs at http://localhost:8000/docs or use curl/Python requests as shown above.

---

# HTTP Packet Sniffer & Traffic Dashboard

Python-based packet sniffer that watches a network interface, extracts HTTP request/response details, and renders live traffic stats in a terminal dashboard.

## Features
- Capture raw packets from a chosen network interface.
- Detect HTTP `GET` and `POST` requests.
- Extract URL, host, method, status code (responses), and packet length.
- Live dashboard showing rolling traffic stats and recent HTTP events.

## Requirements
- Python 3.9+.
- Packet capture driver:
  - Windows: [Npcap](https://npcap.com/) (choose “WinPcap API-compatible” during install).
  - macOS: built-in `libpcap`.
  - Linux: `libpcap`/`tcpdump` package (e.g., `sudo apt install libpcap-dev`).
- Admin/root is typically required to sniff.

## Installation
```bash
python -m venv .venv
.\.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

## Usage
List interfaces:
```bash
python sniffer.py --list
```

Start capture on an interface (example: `Ethernet`):
```bash
python sniffer.py --iface "Ethernet"
```

Optional flags:
- `--bpf`: custom BPF filter (default `tcp port 80 or port 8080 or port 8000`).
- `--max-events`: number of recent HTTP events to show (default 50).
- `--no-dashboard`: disable live dashboard and just log to stdout.

Stop with `Ctrl+C`. A summary is printed on exit.

## How it works
- Uses `scapy` to sniff packets with a BPF filter.
- Parses TCP payloads for HTTP request/response lines.
- Maintains rolling statistics (counts, methods, status codes, bytes).
- Renders a Rich-based dashboard with live tables.

## Known limitations
- HTTPS payloads are encrypted; only IP/TCP metadata is visible.
- Requires elevated privileges to capture.
- Status codes parsed only from HTTP responses on port-matched traffic.

## Testing
With the sniffer running, in another shell run:
```bash
curl -v http://example.com/
curl -X POST http://example.com/ -d "hello=world"
```
You should see the requests and responses reflected in the dashboard.

