"""Synthetic broker data (no real member information) for the demo.

Broker A and Broker B carry equivalent information with different column names and
date formats. Each file includes a few deliberately invalid records so validation and
exception handling can be demonstrated.
"""
from __future__ import annotations

import pandas as pd

from utils.helpers import SAMPLE_DIR

BROKER_A_COLUMNS = ["Emp_ID", "DOB", "ZIP", "Plan_Code"]
BROKER_A_ROWS = [
    ["E1001", "1995-05-12", "60601", "PPO"],
    ["E1002", "1990-08-20", "60602", "HMO"],
    ["E1003", "1988-11-15", "60603", "PPO"],
    ["E1004", "1979-02-28", "60604", "EPO"],
    ["E1005", "1985-07-04", "60605", "HMO"],
    ["E1006", "1992-12-01", "60606", "PPO"],
    ["E1007", "1990-13-45", "60607", "HMO"],   # invalid date
    ["E1008", "1983-06-18", "", "PPO"],        # missing postal code
    ["", "1991-09-09", "60609", "HMO"],        # missing employee id
    ["E1003", "1988-11-15", "60603", "PPO"],   # duplicate of E1003
    ["E1011", "1975-03-22", "60611", ""],      # missing benefit plan
    ["E1012", "1998-10-30", "6061", "PPO"],    # invalid ZIP format
    ["E1013", "1987-01-17", "60613", "EPO"],
    ["E1014", "1993-04-25", "60614", "HMO"],
    ["E1015", "1980-08-08", "60615", "PPO"],
]

BROKER_B_COLUMNS = ["EmployeeNumber", "BirthDate", "PostalCode", "BenefitPlan"]
BROKER_B_ROWS = [
    ["E2001", "03/15/1992", "60604", "PPO"],
    ["E2002", "07/22/1987", "60605", "HMO"],
    ["E2003", "09/10/1994", "60606", "PPO"],
    ["E2004", "01/30/1981", "60607", "EPO"],
    ["E2005", "11/11/1989", "60608", "HMO"],
    ["E2006", "05/05/1996", "60609", "PPO"],
    ["E2007", "02/30/1990", "60610", "PPO"],   # invalid date (Feb 30)
    ["E2008", "08/14/1986", "", "HMO"],        # missing postal code
    ["E2002", "07/22/1987", "60605", "HMO"],   # duplicate of E2002
    ["E2010", "12/12/2031", "60612", "PPO"],   # date of birth in the future
    ["E2011", "04/19/1993", "60613", "PPO"],
    ["E2012", "10/02/1984", "60614", "HMO"],
    ["E2013", "06/06/1991", "60615", "EPO"],
    ["E2014", "", "60616", "HMO"],             # missing date of birth
]

# Served by the bundled local mock REST endpoint (yet another naming convention).
BROKER_C_API_RECORDS = [
    {"memberId": "M3001", "dateOfBirth": "1989-04-12", "zipCode": "75201", "planType": "PPO"},
    {"memberId": "M3002", "dateOfBirth": "1993-10-03", "zipCode": "75202", "planType": "HMO"},
    {"memberId": "M3003", "dateOfBirth": "1978-06-21", "zipCode": "75203", "planType": "PPO"},
    {"memberId": "M3004", "dateOfBirth": "1996-01-09", "zipCode": "75204", "planType": "EPO"},
    {"memberId": "M3005", "dateOfBirth": "1984-12-30", "zipCode": "", "planType": "HMO"},
    {"memberId": "M3006", "dateOfBirth": "1991-07-15", "zipCode": "75206", "planType": "PPO"},
    {"memberId": "M3007", "dateOfBirth": "not-a-date", "zipCode": "75207", "planType": "PPO"},
    {"memberId": "M3008", "dateOfBirth": "1987-03-27", "zipCode": "75208", "planType": "HMO"},
]


def broker_a_df() -> pd.DataFrame:
    return pd.DataFrame(BROKER_A_ROWS, columns=BROKER_A_COLUMNS)


def broker_b_df() -> pd.DataFrame:
    return pd.DataFrame(BROKER_B_ROWS, columns=BROKER_B_COLUMNS)


SAMPLE_FILES = {
    "broker_a.csv": broker_a_df,
    "broker_a.xlsx": broker_a_df,
    "broker_b.csv": broker_b_df,
    "broker_b.xlsx": broker_b_df,
}


def ensure_sample_files(force: bool = False) -> list[str]:
    """Write the sample files to data/sample_files if missing. Returns names written."""
    written = []
    for name, builder in SAMPLE_FILES.items():
        path = SAMPLE_DIR / name
        if path.exists() and not force:
            continue
        df = builder()
        if name.endswith(".csv"):
            df.to_csv(path, index=False)
        else:
            df.to_excel(path, index=False, sheet_name="Census")
        written.append(name)
    return written
