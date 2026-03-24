from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any


logger = logging.getLogger(__name__)


class ClassificationError(Exception):
    pass


class ClassificationParseError(ClassificationError):
    def __init__(self, message: str, raw_text: str) -> None:
        super().__init__(message)
        self.raw_text = raw_text


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_prompt(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def prepare_image(path: Path, max_pixels: int) -> bytes:
    try:
        from PIL import Image  # type: ignore[import]
        from PIL import ImageOps  # type: ignore[import]
    except ImportError as exc:
        raise ClassificationError("Pillow not installed") from exc

    import io

    with Image.open(path) as img:
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        width, height = img.size
        if max_pixels > 0 and max(width, height) > max_pixels:
            scale = max_pixels / max(width, height)
            img = img.resize((int(width * scale), int(height * scale)), Image.LANCZOS)

        if img.mode != "RGB":
            img = img.convert("RGB")

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90)
        return buf.getvalue()


def classify_image(
    path: Path,
    prompt_text: str,
    *,
    model: str,
    host: str = "http://localhost:11434",
    image_bytes: bytes | None = None,
    max_image_pixels: int = 1344,
    num_predict: int = 48000,
) -> dict[str, Any]:
    try:
        import ollama  # type: ignore[import]
    except ImportError as exc:
        raise ClassificationError("ollama package not installed") from exc

    if image_bytes is None:
        image_bytes = prepare_image(path, max_image_pixels)

    client = ollama.Client(host=host)
    try:
        response = client.chat(
            model=model,
            messages=[{"role": "user", "content": prompt_text, "images": [image_bytes]}],
            think=True,
            options={"num_predict": num_predict},
        )
    except Exception as exc:
        raise ClassificationError(f"Ollama request failed for {path}: {exc}") from exc

    if isinstance(response, dict):
        msg = response.get("message", {})
        content = msg.get("content", "") or ""
        thinking = msg.get("thinking", "") or ""
    else:
        content = response.message.content or ""
        thinking = getattr(response.message, "thinking", "") or ""

    if not content.strip() and thinking.strip():
        content = thinking

    if not content.strip():
        raise ClassificationError(f"Empty response from model for {path.name}.")

    try:
        return extract_json_from_response(content, path.name)
    except ClassificationError as exc:
        raise ClassificationParseError(str(exc), raw_text=content) from exc


def extract_json_from_response(text: str, label: str = "") -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"<think>.*", "", text, flags=re.DOTALL)
    text = text.strip()

    candidates: list[str] = []

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        candidates.append(fence_match.group(1))

    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        candidates.append(brace_match.group(0))

    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    try:
        from json_repair import repair_json  # type: ignore[import]

        for candidate in candidates:
            try:
                repaired = repair_json(candidate, return_objects=True)
                if isinstance(repaired, dict):
                    return repaired
            except Exception:
                pass

        repaired = repair_json(text, return_objects=True)
        if isinstance(repaired, dict):
            return repaired
    except ImportError:
        pass

    raise ClassificationError(
        f"No valid JSON found in response for {label!r}. Full response ({len(text)} chars)."
    )
