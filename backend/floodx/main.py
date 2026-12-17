"""
FloodX v3 — Entry point.

Starts the FastAPI server with uvicorn.
Run with: python -m floodx.main
Or: uvicorn floodx.main:app --reload
"""

from floodx.api.app import create_app
from floodx.config import API_HOST, API_PORT

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "floodx.main:app",
        host=API_HOST,
        port=API_PORT,
        reload=True,
        log_level="info",
    )
