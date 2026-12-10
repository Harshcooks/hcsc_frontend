"""Shared helpers: paths, timestamps and file export utilities."""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_DIR = DATA_DIR / "sample_files"
OUTPUT_DIR = DATA_DIR / "outputs"
INTEGRATIONS_FILE = DATA_DIR / "integrations.json"
SYNONYMS_FILE = DATA_DIR / "synonyms.json"

for _d in (DATA_DIR, SAMPLE_DIR, OUTPUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def pretty_ts(value: str | None) -> str:
    """Render an ISO timestamp as 'Dec 11, 2026 · 14:05'."""
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(value).strftime("%b %d, %Y · %H:%M")
    except ValueError:
        return value


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def df_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "NuuCare") -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    return buffer.getvalue()


def slugify(text: str) -> str:
    keep = "".join(ch.lower() if ch.isalnum() else "_" for ch in text.strip())
    while "__" in keep:
        keep = keep.replace("__", "_")
    return keep.strip("_") or "integration"
