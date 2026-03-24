from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from importlib.resources import files
from pathlib import Path
from typing import Any

from image_sidecar.core import coerce_document, load_sidecar, write_sidecar
from image_sidecar.ollama import classify_image, hash_file, load_prompt, prepare_image


ENTRY_NAME = "profiles.driftwall_photo"
ENTRY_VERSION = 1


@dataclass
class ScanResult:
    status: str
    entry: dict[str, Any]
    document: dict[str, Any]


def bundled_prompt_path() -> Path:
    return Path(str(files("image_sidecar.profiles").joinpath("driftwall_photo_prompt.txt")))


def load_entry(image_path: Path, *, file_hash: str) -> dict[str, Any] | None:
    document = load_sidecar(image_path)
    if document is None:
        return None

    image = document.get("image", {})
    if image.get("file_hash") != file_hash:
        return None

    entry = document.get("entries", {}).get(ENTRY_NAME)
    if not isinstance(entry, dict):
        return None
    if int(entry.get("entry_version", 0)) != ENTRY_VERSION:
        return None
    return entry


def upsert_entry(
    document: dict[str, Any] | None,
    *,
    image_path: Path,
    file_hash: str,
    file_size: int,
    raw: dict[str, Any],
    classified_at: str,
    prompt_text: str,
    model: str,
) -> dict[str, Any]:
    document = coerce_document(
        document,
        image_path=image_path,
        file_hash=file_hash,
        file_size=file_size,
    )
    document["entries"][ENTRY_NAME] = {
        "entry_version": ENTRY_VERSION,
        "classified_at": classified_at,
        "classifier": {
            "kind": "ollama",
            "model": model,
            "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
        },
        "raw": raw,
    }
    return document


def scan_image(
    image_path: Path,
    *,
    model: str,
    host: str = "http://localhost:11434",
    prompt_path: Path | None = None,
    max_image_pixels: int = 1344,
    num_predict: int = 48000,
    classified_at: str | None = None,
) -> ScanResult:
    file_hash = hash_file(image_path)
    file_size = image_path.stat().st_size
    existing = load_entry(image_path, file_hash=file_hash)
    if existing is not None:
        document = load_sidecar(image_path)
        assert document is not None
        return ScanResult(status="cached", entry=existing, document=document)

    now = classified_at or datetime.now(timezone.utc).isoformat()
    prompt_file = prompt_path or bundled_prompt_path()
    prompt_text = load_prompt(prompt_file)
    image_bytes = prepare_image(image_path, max_image_pixels)
    raw = classify_image(
        image_path,
        prompt_text,
        model=model,
        host=host,
        image_bytes=image_bytes,
        max_image_pixels=max_image_pixels,
        num_predict=num_predict,
    )
    document = upsert_entry(
        load_sidecar(image_path),
        image_path=image_path,
        file_hash=file_hash,
        file_size=file_size,
        raw=raw,
        classified_at=now,
        prompt_text=prompt_text,
        model=model,
    )
    write_sidecar(image_path, document)
    return ScanResult(status="classified", entry=document["entries"][ENTRY_NAME], document=document)
