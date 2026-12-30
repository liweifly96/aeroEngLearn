"""Paths for bundled reference data and writable user records."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def bundled_data_file(filename: str) -> Path:
    """Return a reference file from the project or a frozen app bundle."""
    bundle_root = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
    return bundle_root / "data" / filename


def user_data_directory() -> Path:
    """Use a writable per-user directory for packaged app records."""
    if getattr(sys, "frozen", False):
        return Path.home() / "Library" / "Application Support" / "航空英语学习工具"
    return PROJECT_ROOT / "data"
