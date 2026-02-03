
"""
Diagnostic script to identify which jobs were skipped during import
"""
import pandas as pd
from datetime import datetime
import re

def norm(s: str) -> str:
    """Normalize string for header matching."""
    return re.sub(r'[^a-z0-9]+', '', (s or '').strip().lower())

HEADER_MAP = {
    'date': {'date','jobdate','workdate'},
    'job_code': {'job','jobcode','code','jobno','job#','jobdescription'},
}

def header_lookup(df_columns):
    """Build a dict: canonical_field -> actual_df_column (or None if missing)."""
    norm_cols = {norm(c): c for c in df_columns}
    result = {}
    for canonical, variants in HEADER_MAP.items():
        hit = None
        for v in variants:
            if v in norm_cols:
                hit = norm_cols[v]
                break
        result[canonical] = hit
    return result

def parse_date(val):
    """Parse date from various formats."""
    if pd.isna(val) or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    try:
        return pd.to_datetime(val, dayfirst=True, errors='coerce').date()
    except Exception:
        return None

# Read the Excel file
file_path = 'attached_assets/jobs_export_20251118_100342_1764045860393.xlsx'
xls = pd.ExcelFile(file_path)
sheet_name = xls.sheet_names[0]
df = pd.read_excel(xls, sheet_name=sheet_name)

print(f"📊 Total rows in Excel: {len(df)}")
print(f"✅ Jobs imported: 367")
print(f"⚠️  Jobs skipped: {len(df) - 367}")
print(f"\n{'='*80}")
print("ANALYZING SKIPPED JOBS:")
print(f"{'='*80}\n")

# Map headers
colmap = header_lookup(df.columns)

def get(row, key):
    col = colmap.get(key)
    return row[col] if col and col in row and pd.notna(row[col]) else None

skipped_count = 0
for idx, row in df.iterrows():
    job_date = parse_date(get(row, 'date'))
    job_code = (get(row, 'job_code') or '').strip()
    
    if not job_date or not job_code:
        skipped_count += 1
        print(f"Row {idx + 2} (Excel row): SKIPPED")
        print(f"  Date: '{get(row, 'date')}' -> Parsed: {job_date}")
        print(f"  Job Code: '{get(row, 'job_code')}' -> Cleaned: '{job_code}'")
        print(f"  Reason: {'Missing date' if not job_date else 'Missing job code'}")
        print()

print(f"\n{'='*80}")
print(f"Total skipped: {skipped_count}")
print(f"{'='*80}")
