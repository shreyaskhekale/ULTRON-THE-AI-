
"""
ULTRON Remote Coding Model Connector

Purpose:
- Connect ULTRON to a remotely hosted GGUF coding model.
- Support OpenAI-compatible inference APIs such as llama.cpp.
- Stream generated text.
- Keep the existing local Ollama model untouched.
"""

import os
import asyncio
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI


# Load ULTRON's root .env file.
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")


# Remote model configuration.
REMOTE_ENABLED = (
    os.getenv("ULTRON_REMOTE_CODING_ENABLED", "false").lower()
    == "true"
)

REMOTE_BASE_URL = os.getenv(
    "ULTRON_REMOTE_CODING_BASE_URL", ""
).strip()

REMOTE_API_KEY = os.getenv(
    "ULTRON_REMOTE_CODING_API_KEY", ""
).strip()

REMOTE_MODEL = os.getenv(
    "ULTRON_REMOTE_CODING_MODEL", ""
).strip()

REMOTE_TIMEOUT = float(
    os.getenv("ULTRON_REMOTE_CODING_TIMEOUT", "180")
)

REMOTE_MAX_TOKENS = int(
    os.getenv("ULTRON_REMOTE_CODING_MAX_TOKENS", "512")
)


# Only one hosted coding request at a time.
# This protects the small 1 GB RAM server.
_remote_semaphore = asyncio.Semaphore(1)

_remote_client = None


def remote_coding_enabled():
    """Check whether the remote coding model is configured."""

    return bool(
        REMOTE_ENABLED
        and REMOTE_BASE_URL
        and REMOTE_MODEL
    )


def remote_coding_model_name():
    return REMOTE_MODEL or "remote-coding-model"


def get_remote_client():
    """Create the API client only when it is needed."""

    global _remote_client

    if not REMOTE_BASE_URL:
        raise RuntimeError(
            "Remote coding API URL has not been configured."
        )

    if not REMOTE_MODEL:
        raise RuntimeError(
            "Remote coding model name has not been configured."
        )

    if _remote_client is None:
        _remote_client = AsyncOpenAI(
            base_url=REMOTE_BASE_URL,
            api_key=REMOTE_API_KEY or "missing-api-key",
            timeout=REMOTE_TIMEOUT,
            max_retries=0
        )

    return _remote_client


async def remote_coding_stream(
    messages,
    temperature=0.25
):
    """
    Send a coding request to the remote model.

    Yields ordinary text chunks so ULTRON's existing
    streaming response cleaner can process them.
    """

    if not remote_coding_enabled():
        raise RuntimeError(
            "Remote coding model is disabled or not configured."
        )

    client = get_remote_client()

    async with _remote_semaphore:

        stream = await client.chat.completions.create(
            model=REMOTE_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=REMOTE_MAX_TOKENS,
            stream=True
        )

        async for event in stream:

            if not event.choices:
                continue

            delta = event.choices[0].delta
            content = getattr(delta, "content", None)

            if isinstance(content, str) and content:
                yield content
