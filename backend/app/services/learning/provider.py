"""Explicitly configured, server-side local Ollama or opt-in Gemini calls."""

import base64
import json

import httpx
from fastapi import HTTPException

from backend.app.core.config import settings


def provider_name(cloud_consent: bool) -> str:
    if settings.AI_PROVIDER == "gemini":
        if not settings.ALLOW_CLOUD_PROCESSING or not cloud_consent:
            raise HTTPException(
                403, "Cloud AI requires server-wide and request-specific consent."
            )
        if not settings.GEMINI_API_KEY.get_secret_value() or not settings.GEMINI_MODEL:
            raise HTTPException(
                503, "Configure GEMINI_API_KEY and GEMINI_MODEL on the server."
            )
        return "gemini"
    return "ollama"


def generate(
    system: str,
    prompt: str,
    *,
    image: bytes | None = None,
    structured: bool = False,
    cloud_consent: bool = False,
) -> tuple[str, str, str]:
    provider = provider_name(cloud_consent)
    try:
        with httpx.Client(timeout=settings.AI_TIMEOUT_SECONDS) as client:
            if provider == "gemini":
                model = settings.GEMINI_MODEL
                parts = [{"text": prompt}]
                if image is not None:
                    parts.append(
                        {
                            "inlineData": {
                                "mimeType": "image/jpeg",
                                "data": base64.b64encode(image).decode("ascii"),
                            }
                        }
                    )
                payload = {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": parts}],
                    "generationConfig": {"temperature": 0.2, "maxOutputTokens": 3500},
                }
                if structured:
                    payload["generationConfig"]["responseMimeType"] = "application/json"
                response = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={
                        "x-goog-api-key": settings.GEMINI_API_KEY.get_secret_value()
                    },
                    json=payload,
                )
                response.raise_for_status()
                result = "".join(
                    part.get("text", "")
                    for part in response.json()["candidates"][0]["content"]["parts"]
                )
            else:
                model = (
                    settings.OLLAMA_VISION_MODEL
                    if image is not None
                    else settings.OLLAMA_TEXT_MODEL
                )
                if not model:
                    raise HTTPException(
                        503, "Configure OLLAMA_VISION_MODEL or use OCR mode."
                    )
                content = {"role": "user", "content": prompt}
                if image is not None:
                    content["images"] = [base64.b64encode(image).decode("ascii")]
                payload = {
                    "model": model,
                    "stream": False,
                    "messages": [{"role": "system", "content": system}, content],
                    "options": {
                        "temperature": 0.2,
                        "num_ctx": 8192,
                        "num_predict": 2500,
                    },
                }
                if structured:
                    payload["format"] = "json"
                response = client.post(
                    settings.OLLAMA_BASE_URL.rstrip("/") + "/api/chat", json=payload
                )
                response.raise_for_status()
                result = response.json()["message"]["content"]
        if not result.strip():
            raise ValueError("Empty model response")
        return result.strip(), provider, model
    except (
        httpx.RequestError,
        httpx.HTTPStatusError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
    ) as exc:
        raise HTTPException(
            503,
            "AI provider unavailable or returned an invalid response. Check the configured model and server.",
        ) from exc


def parse_json(value: str) -> dict:
    try:
        result = json.loads(
            value.strip().removeprefix("```json").removesuffix("```").strip()
        )
        if not isinstance(result, dict):
            raise ValueError("Expected object")
        return result
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            502, "AI returned malformed structured content. Please retry."
        ) from exc


def embeddings(texts: list[str]) -> list[list[float]] | None:
    """Optional 384-dimensional local embeddings. Lexical retrieval remains available."""
    if not settings.AI_EMBED_MODEL:
        return None
    try:
        with httpx.Client(timeout=settings.AI_TIMEOUT_SECONDS) as client:
            response = client.post(
                settings.OLLAMA_BASE_URL.rstrip("/") + "/api/embed",
                json={"model": settings.AI_EMBED_MODEL, "input": texts},
            )
            response.raise_for_status()
            data = response.json()["embeddings"]
        if len(data) != len(texts) or any(len(row) != 384 for row in data):
            return None
        return data
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return None
