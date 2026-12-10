"""Local JSON storage for integration configurations (no external database needed)."""
from __future__ import annotations

import json
import uuid
from typing import Any

import pandas as pd

from utils.helpers import INTEGRATIONS_FILE, OUTPUT_DIR, now_iso, slugify

SCHEMA_VERSION = "nuucare-standard-v1"


def _read() -> list[dict]:
    if not INTEGRATIONS_FILE.exists():
        return []
    try:
        data = json.loads(INTEGRATIONS_FILE.read_text(encoding="utf-8"))
        return data.get("integrations", []) if isinstance(data, dict) else []
    except (json.JSONDecodeError, OSError):
        return []


def _write(items: list[dict]) -> None:
    tmp = INTEGRATIONS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"integrations": items}, indent=2), encoding="utf-8")
    tmp.replace(INTEGRATIONS_FILE)  # atomic swap so a crash never leaves a half-written file


def list_integrations() -> list[dict]:
    return sorted(_read(), key=lambda i: i.get("updated_at", ""), reverse=True)


def get_integration(integration_id: str) -> dict | None:
    return next((i for i in _read() if i["id"] == integration_id), None)


def find_by_name(name: str) -> dict | None:
    key = name.strip().lower()
    return next((i for i in _read() if i["name"].strip().lower() == key), None)


def save_integration(meta: dict, source_config: dict, mapping: dict, mapping_methods: dict,
                     metrics: dict | None, normalized: pd.DataFrame | None,
                     source_columns: list[str], status: str = "Active") -> tuple[dict, bool]:
    """Create or update (matched by name) an integration. Returns (record, created)."""
    items = _read()
    existing = next((i for i in items if i["name"].strip().lower() == meta["name"].strip().lower()), None)
    ts = now_iso()
    record: dict[str, Any] = existing or {"id": uuid.uuid4().hex[:8], "created_at": ts, "runs": []}
    record.update({
        "name": meta["name"].strip(),
        "broker": meta["broker"].strip(),
        "description": meta.get("description", "").strip(),
        "source_type": meta["source_type"],
        "source_config": source_config,
        "source_columns": source_columns,
        "mapping": mapping,
        "mapping_methods": mapping_methods,
        "target_schema": SCHEMA_VERSION,
        "status": status,
        "updated_at": ts,
    })
    if metrics is not None:
        output_file = None
        if normalized is not None:
            output_file = f"{slugify(record['name'])}_{record['id']}.csv"
            normalized.to_csv(OUTPUT_DIR / output_file, index=False)
        record["last_metrics"] = metrics
        record["last_output_file"] = output_file
        record.setdefault("runs", []).append({
            "at": ts,
            "source": source_config.get("file_name") or source_config.get("url", ""),
            "total": metrics["total"],
            "valid": metrics["valid"],
            "exceptions": metrics["exceptions"],
        })
    if existing is None:
        items.append(record)
    _write(items)
    return record, existing is None


def set_status(integration_id: str, status: str) -> None:
    items = _read()
    for item in items:
        if item["id"] == integration_id:
            item["status"] = status
            item["updated_at"] = now_iso()
    _write(items)


def delete_integration(integration_id: str) -> None:
    items = _read()
    for item in items:
        if item["id"] == integration_id and item.get("last_output_file"):
            (OUTPUT_DIR / item["last_output_file"]).unlink(missing_ok=True)
    _write([i for i in items if i["id"] != integration_id])


def delete_all() -> None:
    for item in _read():
        if item.get("last_output_file"):
            (OUTPUT_DIR / item["last_output_file"]).unlink(missing_ok=True)
    _write([])


def overview_stats() -> dict:
    items = _read()
    runs = [r for i in items for r in i.get("runs", [])]
    return {
        "total": len(items),
        "active": sum(1 for i in items if i.get("status") == "Active"),
        "files_processed": len(runs),
        "records_validated": sum(r.get("total", 0) for r in runs),
        "valid_records": sum(r.get("valid", 0) for r in runs),
    }


def export_config(record: dict) -> bytes:
    """Portable configuration (without run history) for download."""
    keep = {k: v for k, v in record.items() if k not in ("runs", "last_output_file")}
    return json.dumps(keep, indent=2).encode("utf-8")
