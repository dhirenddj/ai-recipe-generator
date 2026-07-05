from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api.routes.analyze import router as analyze_router
from app.api.routes.recipe import router as recipe_router
from app.api.routes.video import router as video_router


def create_app() -> FastAPI:
    """
    Application factory to allow future customization (e.g., dependency injection,
    settings-based configuration, swapping vision models).
    """
    app = FastAPI(
        title="Ingredient Vision Kitchen",
        description="Detects ingredients from images and suggests dishes with recipes.",
        version="0.1.0",
    )

    # Allow local dev clients; tighten for production.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount static files
    static_dir = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Serve index.html at root
    @app.get("/")
    async def read_root():
        index_path = static_dir / "index.html"
        return FileResponse(str(index_path))

    app.include_router(analyze_router, prefix="/api")
    app.include_router(recipe_router, prefix="/api")
    app.include_router(video_router, prefix="/api")
    return app


app = create_app()


