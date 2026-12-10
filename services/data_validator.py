"""Validates normalized records and produces valid / exception / processed datasets."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from services.field_mapper import STANDARD_FIELDS, apply_mapping, mapping_completion, parse_date

ZIP_PATTERN = re.compile(r"^\d{5}(-\d{4})?$")
STANDARD_COLUMNS = list(STANDARD_FIELDS.keys())


@dataclass
class ValidationResult:
    metrics: dict
    valid: pd.DataFrame
    exceptions: pd.DataFrame
    processed: pd.DataFrame
    rule_summary: pd.DataFrame = field(default_factory=pd.DataFrame)


def validate(source: pd.DataFrame, mapping: dict[str, str | None]) -> ValidationResult:
    data = apply_mapping(source, mapping)
    issues: list[dict] = []

    def flag(row, fld, rule, detail):
        issues.append({
            "Record #": int(row.record_no),
            "Employee ID": row.employee_id or "(blank)",
            "Field": fld,
            "Source Column": mapping.get(fld) or "(not mapped)",
            "Rule": rule,
            "Detail": detail,
            "Source Value": getattr(row, fld) if fld in STANDARD_FIELDS else "",
        })

    normalized_dob = []
    today = pd.Timestamp(datetime.now().date())
    for row in data.itertuples(index=False):
        # Unmapped fields: every record lacks the value.
        for fld in STANDARD_COLUMNS:
            if not mapping.get(fld):
                flag(row, fld, "Field not mapped", f"No source column is mapped to {fld}.")

        if mapping.get("employee_id") and not row.employee_id:
            flag(row, "employee_id", "Missing value", "Employee ID must not be empty.")

        dob_out = ""
        if mapping.get("date_of_birth"):
            if not row.date_of_birth:
                flag(row, "date_of_birth", "Missing value", "Date of Birth must not be empty.")
            else:
                parsed = parse_date(row.date_of_birth)
                if parsed is None:
                    flag(row, "date_of_birth", "Invalid date",
                         f"'{row.date_of_birth}' is not a recognizable calendar date.")
                elif parsed > today or parsed.year < 1900:
                    flag(row, "date_of_birth", "Date out of range",
                         f"'{row.date_of_birth}' is in the future or before 1900.")
                else:
                    dob_out = parsed.strftime("%Y-%m-%d")
        normalized_dob.append(dob_out)

        if mapping.get("postal_code"):
            if not row.postal_code:
                flag(row, "postal_code", "Missing value", "Postal Code must not be empty.")
            elif not ZIP_PATTERN.match(row.postal_code):
                flag(row, "postal_code", "Invalid format",
                     f"'{row.postal_code}' is not a 5-digit or ZIP+4 US postal code.")

        if mapping.get("benefit_plan") and not row.benefit_plan:
            flag(row, "benefit_plan", "Missing value", "Benefit Plan must not be empty.")

    # Duplicate employee IDs: the first occurrence is kept, later ones are exceptions.
    ids = data["employee_id"]
    dup_mask = (ids != "") & ids.duplicated(keep="first")
    for row in data[dup_mask].itertuples(index=False):
        first = int(data[(ids == row.employee_id)]["record_no"].iloc[0])
        flag(row, "employee_id", "Duplicate record",
             f"Employee ID {row.employee_id} already appears in record #{first}.")

    exceptions = pd.DataFrame(issues, columns=["Record #", "Employee ID", "Field", "Source Column",
                                               "Rule", "Detail", "Source Value"])
    exceptions = exceptions.sort_values(["Record #", "Field"]).reset_index(drop=True)

    processed = data.copy()
    processed["date_of_birth"] = [d if d else raw for d, raw in zip(normalized_dob, data["date_of_birth"])]
    bad_records = set(exceptions["Record #"])
    reasons = exceptions.groupby("Record #")["Rule"].apply(lambda r: "; ".join(sorted(set(r)))).to_dict()
    processed["validation_status"] = ["Exception" if r in bad_records else "Valid" for r in processed["record_no"]]
    processed["exception_reason"] = [reasons.get(r, "") for r in processed["record_no"]]

    valid = processed[processed["validation_status"] == "Valid"][["record_no"] + STANDARD_COLUMNS]
    valid = valid.reset_index(drop=True)

    total = len(processed)
    metrics = {
        "total": total,
        "valid": len(valid),
        "exceptions": len(bad_records),
        "duplicates": int(dup_mask.sum()),
        "missing_values": int((exceptions["Rule"] == "Missing value").sum()),
        "invalid_values": int(exceptions["Rule"].isin(["Invalid date", "Invalid format", "Date out of range"]).sum()),
        "mapping_completion": mapping_completion(mapping),
        "valid_pct": round(100 * len(valid) / total, 1) if total else 0.0,
    }

    rule_summary = (exceptions.groupby(["Rule", "Field"]).size().reset_index(name="Occurrences")
                    .sort_values("Occurrences", ascending=False).reset_index(drop=True))

    return ValidationResult(metrics=metrics, valid=valid, exceptions=exceptions,
                            processed=processed, rule_summary=rule_summary)
