import os
from pathlib import Path
from dotenv import load_dotenv

# Project root and environment
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Generated output folders
GENERATED_DIR = BASE_DIR / "generated"
IMAGE_DIR = GENERATED_DIR / "images"
PRESENTATION_DIR = GENERATED_DIR / "presentations"
GRAPHIC_DIR = GENERATED_DIR / "graphics"
INFOGRAPHIC_DIR = GENERATED_DIR / "infographics"
DOCUMENT_DIR = GENERATED_DIR / "documents"

for folder in (IMAGE_DIR, PRESENTATION_DIR, GRAPHIC_DIR, INFOGRAPHIC_DIR, DOCUMENT_DIR):
    folder.mkdir(parents=True, exist_ok=True)

# Cloudflare Workers AI credentials. Keep these only in the root .env file.
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CLOUDFLARE_IMAGE_MODEL = os.getenv(
    "CLOUDFLARE_IMAGE_MODEL",
    "@cf/black-forest-labs/flux-1-schnell"
).strip()

# FLUX.1 schnell accepts prompts up to 2048 characters and supports steps up to 8.
MAX_PROMPT_LENGTH = 2000
IMAGE_STEPS = max(4, min(int(os.getenv("CLOUDFLARE_IMAGE_STEPS", "4")), 8))
MAX_IMAGE_GENERATIONS = 4
DEFAULT_IMAGE_FORMAT = "JPEG"
SUPPORTED_IMAGE_FORMATS = ["JPEG"]
CREATIVE_STUDIO_NAME = "ULTRON CREATIVE STUDIO"

CLOUDFLARE_API_URL = (
    "https://api.cloudflare.com/client/v4/accounts/"
    f"{CLOUDFLARE_ACCOUNT_ID}/ai/run/{CLOUDFLARE_IMAGE_MODEL}"
    if CLOUDFLARE_ACCOUNT_ID else ""
)

def cloudflare_is_configured() -> bool:
    return bool(CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN)
