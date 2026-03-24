from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from image_sidecar import (
    SCHEMA_NAME,
    SCHEMA_VERSION,
    base_document,
    coerce_document,
    load_sidecar,
    sidecar_path_for_image,
    upgrade_document,
    write_sidecar,
)


class CoreTests(unittest.TestCase):
    def test_base_document_is_versioned(self) -> None:
        document = base_document(Path("/tmp/photo.jpg"), file_hash="abc", file_size=12)
        self.assertEqual(document["schema_name"], SCHEMA_NAME)
        self.assertEqual(document["schema_version"], SCHEMA_VERSION)
        self.assertEqual(document["image"]["file_name"], "photo.jpg")

    def test_sidecar_path_is_adjacent_and_hidden(self) -> None:
        image_path = Path("/tmp/photo.jpg")
        self.assertEqual(sidecar_path_for_image(image_path), Path("/tmp/.photo.jpg.imgmeta.json"))

    def test_coerce_document_updates_image_fields(self) -> None:
        document = coerce_document(
            {"schema_name": SCHEMA_NAME, "schema_version": SCHEMA_VERSION, "image": {}, "entries": {"x": 1}},
            image_path=Path("/tmp/photo.jpg"),
            file_hash="hash-1",
            file_size=9,
        )
        self.assertEqual(document["image"]["file_hash"], "hash-1")
        self.assertEqual(document["entries"]["x"], 1)

    def test_upgrade_document_rejects_unknown_versions(self) -> None:
        with self.assertRaises(ValueError):
            upgrade_document({"schema_version": 99})

    def test_write_and_load_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            image_path = Path(tmpdir) / "photo.jpg"
            document = base_document(image_path, file_hash="abc", file_size=12)
            write_sidecar(image_path, document)
            loaded = load_sidecar(image_path)
            self.assertEqual(loaded, document)


if __name__ == "__main__":
    unittest.main()
