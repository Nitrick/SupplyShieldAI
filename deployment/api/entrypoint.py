from __future__ import annotations

import os
from pathlib import Path

from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.main import app


allowed_origins = [
    origin.strip().rstrip("/")
    for origin in os.environ.get("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

if not allowed_origins:
    raise RuntimeError(
        "CORS_ORIGINS must contain the exact hosted UI origin."
    )
if "*" in allowed_origins:
    raise RuntimeError("Wildcard CORS origins are not allowed.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

frontend_directory = Path("/app/frontend")
if not (frontend_directory / "index.html").is_file():
    raise RuntimeError("The deployment Angular bundle is missing.")

app.mount(
    "/frontend",
    StaticFiles(directory=frontend_directory, html=True),
    name="frontend",
)
