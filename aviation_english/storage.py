"""JSON-backed local storage for vocabulary and abbreviation records."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .paths import bundled_data_file, user_data_directory


DATA_DIR = user_data_directory()
RECORDS_FILE = DATA_DIR / "records.json"
BUNDLED_RECORDS_FILE = bundled_data_file("records.json")


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if getattr(sys, "frozen", False) and not RECORDS_FILE.exists() and BUNDLED_RECORDS_FILE.is_file():
        shutil.copy2(BUNDLED_RECORDS_FILE, RECORDS_FILE)


def load_records() -> list[dict[str, Any]]:
    _ensure_data_dir()
    if not RECORDS_FILE.exists():
        return []
    with RECORDS_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        raise ValueError("data/records.json 的内容格式无效。")
    return data


def save_records(records: list[dict[str, Any]]) -> None:
    _ensure_data_dir()
    handle, temp_name = tempfile.mkstemp(prefix="records-", suffix=".json", dir=DATA_DIR)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(records, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp_name, RECORDS_FILE)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def upsert_record(record: dict[str, Any]) -> list[dict[str, Any]]:
    records = load_records()
    for index, existing in enumerate(records):
        if existing.get("id") == record.get("id"):
            records[index] = record
            break
    else:
        records.insert(0, record)
    save_records(records)
    return records


def set_mastery(record_id: str, mastered: bool) -> list[dict[str, Any]]:
    records = load_records()
    for record in records:
        if record.get("id") == record_id:
            record["mastered"] = mastered
            record["updated_at"] = datetime.now().astimezone().isoformat(timespec="minutes")
            break
    save_records(records)
    return records
