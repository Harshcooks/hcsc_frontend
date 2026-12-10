"""Maps broker source columns onto the standard NuuCare data model.

Matching runs in three tiers, strongest first:
  1. Synonym match  – normalized column name is in the synonym dictionary (100%).
  2. Fuzzy match    – close spelling of a synonym, via difflib (score >= 85%).
  3. Keyword match  – column contains the field's key tokens, e.g. "planType" -> plan (70%).
Each source column is assigned to at most one NuuCare field (best score wins).
"""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher

import pandas as pd

from utils.helpers import SYNONYMS_FILE

STANDARD_FIELDS: dict[str, dict] = {
    "employee_id": {"label": "Employee ID", "description": "Unique employee / member identifier", "required": True},
    "date_of_birth": {"label": "Date of Birth", "description": "Normalized to ISO format YYYY-MM-DD", "required": True},
    "postal_code": {"label": "Postal Code", "description": "US ZIP code (5-digit or ZIP+4)", "required": True},
    "benefit_plan": {"label": "Benefit Plan", "description": "Plan code, e.g. PPO, HMO, EPO", "required": True},
}

DEFAULT_SYNONYMS: dict[str, list[str]] = {
    "employee_id": ["Emp_ID", "EmployeeNumber", "Employee_ID", "EmployeeID", "MemberID",
                    "Employee Number", "Emp_No", "EmpNumber", "Member_Number", "SubscriberID"],
    "date_of_birth": ["DOB", "BirthDate", "DateOfBirth", "Birth_Date", "Date_of_Birth", "BirthDt"],
    "postal_code": ["ZIP", "PostalCode", "ZipCode", "ZIP_Code", "Postal_Code", "Zip5", "PostCode"],
    "benefit_plan": ["Plan_Code", "BenefitPlan", "PlanCode", "InsurancePlan", "Plan", "Benefit_Plan",
                     "PlanName"],
}

# Token groups for the keyword tier: every group needs at least one token present.
KEYWORD_RULES: dict[str, list[list[str]]] = {
    "employee_id": [["emp", "member", "subscriber", "associate"], ["id", "no", "num", "number"]],
    "date_of_birth": [["dob", "birth"]],
    "postal_code": [["zip", "postal", "postcode"]],
    "benefit_plan": [["plan"]],
}

FUZZY_THRESHOLD = 0.85
KEYWORD_SCORE = 0.70

METHOD_LABELS = {
    "synonym": "Synonym match",
    "fuzzy": "Fuzzy match",
    "keyword": "Keyword match",
    "saved": "Saved configuration",
}


def normalize(name: str) -> str:
    """Case-insensitive, ignores spaces, underscores, hyphens and punctuation."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def load_synonyms() -> dict[str, list[str]]:
    """Default dictionary merged with any custom synonyms saved from the Settings page."""
    merged = {k: list(v) for k, v in DEFAULT_SYNONYMS.items()}
    if SYNONYMS_FILE.exists():
        try:
            custom = json.loads(SYNONYMS_FILE.read_text(encoding="utf-8"))
            for field, names in custom.items():
                if field in merged:
                    merged[field].extend(n for n in names if n not in merged[field])
        except (json.JSONDecodeError, OSError):
            pass
    return merged


def load_custom_synonyms() -> dict[str, list[str]]:
    if SYNONYMS_FILE.exists():
        try:
            return json.loads(SYNONYMS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_custom_synonyms(custom: dict[str, list[str]]) -> None:
    SYNONYMS_FILE.write_text(json.dumps(custom, indent=2), encoding="utf-8")


def _score(column: str, field: str, synonyms: dict[str, list[str]]) -> tuple[float, str | None]:
    col = normalize(column)
    if not col:
        return 0.0, None
    syn_norm = {normalize(s) for s in synonyms[field]} | {normalize(field)}
    if col in syn_norm:
        return 1.0, "synonym"
    best = max(SequenceMatcher(None, col, s).ratio() for s in syn_norm)
    if best >= FUZZY_THRESHOLD:
        return round(best, 2), "fuzzy"
    if all(any(tok in col for tok in group) for group in KEYWORD_RULES[field]):
        return KEYWORD_SCORE, "keyword"
    return 0.0, None


def suggest_mappings(columns: list[str]) -> dict[str, dict]:
    """Return {field: {"column", "method", "confidence"}} with one column per field."""
    synonyms = load_synonyms()
    candidates = []
    for field in STANDARD_FIELDS:
        for column in columns:
            score, method = _score(column, field, synonyms)
            if method:
                candidates.append((score, field, column, method))
    candidates.sort(key=lambda c: c[0], reverse=True)

    result = {f: {"column": None, "method": None, "confidence": 0.0} for f in STANDARD_FIELDS}
    used_columns: set[str] = set()
    for score, field, column, method in candidates:
        if result[field]["column"] is None and column not in used_columns:
            result[field] = {"column": column, "method": method, "confidence": score}
            used_columns.add(column)
    return result


def mapping_completion(mapping: dict[str, str | None]) -> float:
    mapped = sum(1 for f in STANDARD_FIELDS if mapping.get(f))
    return round(100 * mapped / len(STANDARD_FIELDS), 1)


def duplicate_sources(mapping: dict[str, str | None]) -> list[str]:
    seen, dups = set(), set()
    for col in mapping.values():
        if col:
            (dups if col in seen else seen).add(col)
    return sorted(dups)


# --------------------------------------------------------------------------- #
# Transformation
# --------------------------------------------------------------------------- #
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%Y/%m/%d", "%d-%b-%Y", "%b %d %Y",
                "%B %d, %Y", "%Y%m%d", "%Y-%m-%d %H:%M:%S", "%m/%d/%y")


def parse_date(value: str):
    """Parse a date using an explicit list of formats (avoids day/month guessing)."""
    value = str(value).strip()
    if not value:
        return None
    for fmt in DATE_FORMATS:
        try:
            return pd.to_datetime(value, format=fmt)
        except (ValueError, TypeError):
            continue
    return None


def apply_mapping(source: pd.DataFrame, mapping: dict[str, str | None]) -> pd.DataFrame:
    """Build the NuuCare-standard table from the source using the user's mapping.

    The returned frame keeps raw text values; `record_no` is the 1-based row number
    in the source file so exceptions can point back to the original record.
    """
    out = pd.DataFrame({"record_no": range(1, len(source) + 1)})
    for field in STANDARD_FIELDS:
        col = mapping.get(field)
        if col and col in source.columns:
            out[field] = source[col].astype(str).str.strip().values
        else:
            out[field] = ""
    out["employee_id"] = out["employee_id"].str.upper()
    out["benefit_plan"] = out["benefit_plan"].str.upper()
    # Numeric cells from some spreadsheets arrive as '60601.0'
    out["postal_code"] = out["postal_code"].str.replace(r"\.0$", "", regex=True)
    return out
