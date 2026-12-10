# NuuCare – Self-Service Integration Onboarding (HCSC POC)

This is a Streamlit app, written entirely in Python. It shows how broker data sources (Excel, CSV and REST API) can be onboarded into one standard NuuCare data model through configuration instead of custom code.

## Install and run

You need Python 3.10 or newer.

```bash
cd nuucare_poc
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. It needs no database, no cloud service and no internet connection. When the app starts, it:
- writes the sample broker files to `data/sample_files/` if they are missing
- starts a small **local mock broker REST API** at `http://127.0.0.1:8765`, so the API screen can make real HTTP calls while offline

> On Windows, keep the project in a short path such as `C:\nuucare_poc`. If the virtual environment sits deep inside a long folder path, pyarrow (a Streamlit dependency) can fail to load its DLL.

## Workflow

| Step | What happens |
|---|---|
| **1. Select Data Source** | You choose File (Excel/CSV) or REST API, then enter the integration name, broker and description. Demo presets fill Broker A, Broker B or the Broker C API in one click. |
| **2. Upload & Map Fields** | You upload a file, use a sample, or fetch from the API. The app reads it with pandas and shows the record count, the detected columns and a 10-row preview. It then suggests a mapping to the NuuCare model, which you can change in a dropdown for each field. A mapping status, sample values (including the date normalization) and warnings for unmapped or duplicate fields are shown beside each one. |
| **3. Validate & Activate** | **Validate Data** builds the normalized dataset from *your* mapping and runs the rules. The KPI cards are calculated from the data. The three tabs (Valid / Exceptions / Processed) each offer CSV and Excel downloads. **Activate Integration** saves the metadata, mapping and configuration to `data/integrations.json` and writes the standardized output to `data/outputs/`. |

The **Dashboard**, **Integrations**, **API Configuration** and **Settings** pages are all driven by that local JSON store. A saved integration can be reused: **Process New File** opens the wizard with its saved mapping already applied.

### NuuCare standard model
`employee_id`, `date_of_birth` (ISO `YYYY-MM-DD`), `postal_code`, `benefit_plan`

### How auto-mapping works (`services/field_mapper.py`)
Column names are normalized first: lower-cased, with spaces, underscores and punctuation removed. Matching then tries three tiers in order:
1. **Synonym match** (100%), e.g. `Emp_ID`, `EmployeeNumber`, `MemberID` → `employee_id`
2. **Fuzzy match** (≥ 85% similar to a synonym, using difflib)
3. **Keyword rule** (70%), e.g. `planType` contains "plan" → `benefit_plan`

Each source column is used for at most one field. You can add custom synonyms on the **Settings** page; they are saved to `data/synonyms.json`.

### Validation rules (`services/data_validator.py`)
- Employee ID, Date of Birth, Postal Code and Benefit Plan must not be empty
- Date of Birth must be a real calendar date (several formats are accepted) and must fall between 1900 and today
- Postal Code must be a 5-digit ZIP or ZIP+4
- Duplicate employee IDs: the first occurrence is kept and later ones become exceptions
- Every exception records the original record number, the field, the source column, the rule and the reason

## Sample data (synthetic only, no real member data)
| File | Columns | Notes |
|---|---|---|
| `broker_a.csv / .xlsx` | `Emp_ID, DOB, ZIP, Plan_Code` | 15 rows. ISO dates. 6 deliberate errors |
| `broker_b.csv / .xlsx` | `EmployeeNumber, BirthDate, PostalCode, BenefitPlan` | 14 rows. MM/DD/YYYY dates. 5 deliberate errors |
| Mock API (Broker C) | `memberId, dateOfBirth, zipCode, planType` | 8 records. 2 deliberate errors |

## Five-minute demo script
1. **Dashboard** → **Add New Integration**.
2. Click the **Broker A** preset → **Continue** → **Broker A sample (.xlsx)**. All four fields auto-map.
3. **Start Another Integration** (or Add New Integration) → **Broker B** preset (CSV) → **Broker B sample (.csv)**. The differently named columns map to the same schema, and US dates are converted to ISO. *This is the main "wow" moment.*
4. **Continue to Validation** → **Validate Data**. Show the KPIs, the Exceptions tab and the downloads → **Activate Integration**. (Activate Broker A as well.)
5. **API Configuration** → **Load: GET secure members (Bearer)** → **Test API Connection**. Show the live response, the headers and the auto-mapping of the API fields. Optionally click **Continue onboarding with this API**.
6. Go back to the **Dashboard**. Both integrations appear, along with the *Unified NuuCare Schema* view.

## Implementation status
| Feature | Status |
|---|---|
| Excel / CSV upload, auto and manual mapping, validation, normalized output, config storage | Fully functional |
| REST API configuration UI (method, URL, auth, headers, params, body) | Functional |
| Live REST connectivity (Python `requests`) and response preview | Functional, tested against the bundled mock endpoint |
| Scheduling, pagination, OAuth, enterprise orchestration | Not in POC scope |

"Activation" only means saving and enabling the configuration in this local POC. It does not create any external enterprise integration. API secrets (keys, tokens, passwords) are never written to disk.

## Project structure
```
app.py                       page config, sidebar navigation, routing
components/
  ui.py                      CSS theme, header, KPI cards, badges, stepper, tables
  state.py                   session state (wizard, navigation, persistent inputs)
  dashboard.py               KPIs, quick actions, integrations table, unified schema
  integration_wizard.py      3-step wizard
  mapping_interface.py       field mapping UI
  api_configuration.py       REST API screen and reusable API form
  integrations_page.py       saved integrations: details, history, reuse, activate/deactivate, delete
  settings_page.py           synonym dictionary, sample data, storage reset
services/
  file_processor.py          CSV/Excel/JSON → DataFrame (text kept, so leading zeros survive)
  field_mapper.py            synonym, fuzzy and keyword matching; transformation
  data_validator.py          validation rules and metrics
  integration_manager.py     JSON configuration store
  api_client.py              REST calls with requests
  mock_api.py                local mock broker endpoint
  sample_data.py             synthetic broker data
data/                        integrations.json, sample_files/, outputs/
.streamlit/config.toml       theme (navy / teal)
```
