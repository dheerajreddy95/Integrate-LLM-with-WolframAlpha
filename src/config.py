from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    openai_api_key: Optional[str]
    google_api_key: Optional[str]
    wolfram_app_id: Optional[str]
    openai_model: str = "gpt-4o-mini"
    gemini_model: str = "gemini-1.5-flash"
    temperature: float = 0.2


def load_settings() -> Settings:
    # Load .env from current working directory first
    load_dotenv()
    # Also attempt to load from the project root (parent of this file's directory)
    # This helps when running "python -m src.main" and CWD isn't the repo root.
    this_dir = os.path.dirname(__file__)
    project_root = os.path.abspath(os.path.join(this_dir, os.pardir))
    env_path = os.path.join(project_root, ".env")
    if os.path.exists(env_path):
        load_dotenv(dotenv_path=env_path, override=False)

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        google_api_key=os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"),
        wolfram_app_id=os.getenv("WOLFRAM_APP_ID"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"),
        temperature=float(os.getenv("OPENAI_TEMPERATURE", "0.2")),
    )


