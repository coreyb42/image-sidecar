"""Portable adjacent metadata for image files."""

from .core import (
    SCHEMA_NAME,
    SCHEMA_VERSION,
    base_document,
    coerce_document,
    load_sidecar,
    sidecar_path_for_image,
    upgrade_document,
    write_sidecar,
)

__all__ = [
    "SCHEMA_NAME",
    "SCHEMA_VERSION",
    "base_document",
    "coerce_document",
    "load_sidecar",
    "sidecar_path_for_image",
    "upgrade_document",
    "write_sidecar",
]
