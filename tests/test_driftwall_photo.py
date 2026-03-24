from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from image_sidecar import sidecar_path_for_image
from image_sidecar.ollama import hash_file
from image_sidecar.profiles.driftwall_photo import (
    ENTRY_NAME,
    ScanResult,
    load_entry,
    scan_image,
    upsert_entry,
)


def _sample_raw() -> dict:
    return {
        "derived": {
            "geometry": {"orientation": "landscape"},
            "time": {"season": "summer", "time_of_day": "day"},
        },
        "content": {
            "descriptions": {"one_paragraph": "A quiet landscape."},
            "subjects": {"genre": "landscape"},
            "scene": {"setting": "outdoor"},
            "entities": {},
            "aesthetics": {"composition": {}, "color": {}},
            "quality": {},
            "privacy": {},
        },
    }


class DriftwallPhotoProfileTests(unittest.TestCase):
    def test_scan_image_returns_cached_when_entry_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            image_path = Path(tmpdir) / "photo.jpg"
            image_path.write_bytes(b"image-bytes")
            file_hash = hash_file(image_path)
            document = upsert_entry(
                None,
                image_path=image_path,
                file_hash=file_hash,
                file_size=image_path.stat().st_size,
                raw=_sample_raw(),
                classified_at="2024-01-01T00:00:00+00:00",
                prompt_text="prompt",
                model="qwen-test",
            )
            from image_sidecar import write_sidecar

            write_sidecar(image_path, document)

            result = scan_image(image_path, model="qwen-test")

            self.assertIsInstance(result, ScanResult)
            self.assertEqual(result.status, "cached")
            self.assertEqual(result.entry["raw"]["content"]["subjects"]["genre"], "landscape")

    def test_scan_image_classifies_and_writes_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            image_path = Path(tmpdir) / "photo.jpg"
            image_path.write_bytes(b"image-bytes")

            with patch("image_sidecar.profiles.driftwall_photo.prepare_image", return_value=b"prepared"), patch(
                "image_sidecar.profiles.driftwall_photo.classify_image",
                return_value=_sample_raw(),
            ):
                result = scan_image(image_path, model="qwen-test")

            self.assertEqual(result.status, "classified")
            self.assertTrue(sidecar_path_for_image(image_path).exists())
            self.assertIn(ENTRY_NAME, result.document["entries"])

            file_hash = hash_file(image_path)
            entry = load_entry(image_path, file_hash=file_hash)
            self.assertIsNotNone(entry)


if __name__ == "__main__":
    unittest.main()
