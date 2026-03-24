# image-sidecar

Portable adjacent JSON metadata for image files.

This package stores image analysis next to each image as a hidden JSON file:

`photo.jpg` -> `.photo.jpg.imgmeta.json`

It includes:

- A versioned core document format
- Generic sidecar read/write helpers
- A built-in Ollama-based profile derived from Driftwall's current image prompt

## Install

```bash
pip install "git+https://github.com/coreyb42/image-sidecar.git"
```

## Quick start

```python
from pathlib import Path

from image_sidecar.profiles.driftwall_photo import scan_image

result = scan_image(
    Path("/path/to/photo.jpg"),
    model="qwen3-vl:30b",
)

print(result.status)  # classified or cached
print(result.entry["raw"]["content"]["subjects"]["genre"])
```

## Status model

- `classified`: no matching sidecar entry existed, so the image was classified and written
- `cached`: a matching sidecar entry already existed for the current file hash

## Notes

This repository intentionally stores the raw profile payload in the sidecar document.
Applications are expected to interpret that payload in app-specific ways.
