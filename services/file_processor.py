"""Reads broker files (CSV / Excel) and API payloads into clean string DataFrames."""
from __future__ import annotations

import io
from typing import Any

import pandas as pd

SUPPORTED_EXTENSIONS = {"csv": "CSV", "xlsx": "Excel", "xls": "Excel"}


class FileProcessingError(Exception):
    """Raised when an uploaded file cannot be turned into a usable table."""


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    # Every cell is kept as text so IDs and ZIP codes keep their leading zeros.
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.lower().startswith("unnamed:")]]
    df = df.fillna("").astype(str).apply(lambda col: col.str.strip())
    df = df.replace({"nan": "", "NaT": "", "None": ""})
    # Drop rows that are completely blank (common at the bottom of Excel sheets).
    df = df[(df != "").any(axis=1)].reset_index(drop=True)
    return df


def detect_format(file_name: str) -> str:
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise FileProcessingError(
            f"Unsupported file type '.{ext}'. Please upload a .csv, .xlsx or .xls file."
        )
    return SUPPORTED_EXTENSIONS[ext]


def read_file(file_name: str, content: bytes) -> pd.DataFrame:
    """Parse raw upload bytes into a DataFrame of strings."""
    fmt = detect_format(file_name)
    if not content:
        raise FileProcessingError("The uploaded file is empty.")
    try:
        if fmt == "CSV":
            df = None
            for encoding in ("utf-8-sig", "latin-1"):
                try:
                    df = pd.read_csv(io.BytesIO(content), dtype=str, encoding=encoding,
                                     keep_default_na=False, sep=None, engine="python")
                    break
                except UnicodeDecodeError:
                    continue
            if df is None:
                raise FileProcessingError("Could not decode the CSV file.")
        else:
            engine = "xlrd" if file_name.lower().endswith(".xls") else "openpyxl"
            df = pd.read_excel(io.BytesIO(content), dtype=str, engine=engine)
    except FileProcessingError:
        raise
    except ImportError as exc:
        raise FileProcessingError(
            "Legacy .xls files need the 'xlrd' package. Save the file as .xlsx or CSV, "
            "or run: pip install xlrd"
        ) from exc
    except Exception as exc:  # pandas raises many different parser errors
        raise FileProcessingError(f"Could not read the file: {exc}") from exc

    df = _clean(df)
    if df.empty or len(df.columns) == 0:
        raise FileProcessingError("No data rows were found in the file.")
    # Excel dates come back as '1995-05-12 00:00:00'; trim the midnight time part.
    for col in df.columns:
        df[col] = df[col].str.replace(r"^(\d{4}-\d{2}-\d{2}) 00:00:00$", r"\1", regex=True)
    return df


def records_from_payload(payload: Any) -> pd.DataFrame:
    """Turn a JSON API response into a table (list of objects, or an envelope holding one)."""
    records = None
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        for key in ("records", "data", "items", "results", "members", "employees"):
            if isinstance(payload.get(key), list):
                records = payload[key]
                break
        if records is None:
            records = next((v for v in payload.values()
                            if isinstance(v, list) and v and isinstance(v[0], dict)), None)
        if records is None:
            records = [payload]
    if not records or not all(isinstance(r, dict) for r in records):
        raise FileProcessingError("The API response does not contain a list of records.")
    return _clean(pd.json_normalize(records))
