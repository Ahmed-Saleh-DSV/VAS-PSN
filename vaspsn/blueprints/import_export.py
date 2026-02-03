
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
import pandas as pd
from vaspsn import db
from vaspsn.models import Job
from vaspsn.services.calculators import calculate_totals
from datetime import datetime
import os
import re
from decimal import Decimal, InvalidOperation

import_export_bp = Blueprint('import_export', __name__)

ALLOWED_EXTENSIONS = {'xlsx', 'xls'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Sheet name patterns to prefer (in order)
SHEET_PREFER_PATTERNS = [
    r'job\s*tracker', r'payment\s*search', r'\bjobs?\b', r'\b2025\b'
]

def pick_sheet_name(xls: pd.ExcelFile) -> str:
    """Pick the best sheet automatically."""
    names = xls.sheet_names
    # 1) exact/regex preference
    for pat in SHEET_PREFER_PATTERNS:
        for n in names:
            if re.search(pat, n, flags=re.I):
                return n
    # 2) else first sheet
    return names[0]

def load_excel_any(file_storage):
    """Read Excel from upload regardless of sheet naming."""
    try:
        xls = pd.ExcelFile(file_storage)
        sheet = pick_sheet_name(xls)
        df = pd.read_excel(xls, sheet_name=sheet, engine="openpyxl")
        return df, sheet
    except Exception as e:
        raise RuntimeError(f"Failed to read Excel: {e}")

def norm(s: str) -> str:
    """Normalize string for header matching."""
    return re.sub(r'[^a-z0-9]+', '', (s or '').strip().lower())

# Canonical field → acceptable header variants (normalized)
HEADER_MAP = {
    'date': {'date','jobdate','workdate'},
    'job_code': {'job','jobcode','code','jobno','job#'},
    'client': {'client','customer'},
    'requester': {'requester','requestedby','req'},
    'tracking_no': {'trackingno','tracking','trackingnumber','awb','remark','remarks'},
    'manpower_qty': {'manpowerqty','manpower','fteqty','qtyfte'},
    'fte_unit_cost': {'fteunitcost','unitcostfte','costfteunit'},
    'fte_total_cost': {'ftetotalcost','totalcostfte','costtotalfte'},
    'fte_selling': {'fteselling','unitsellingfte','sellingfteunit'},
    'fte_total_selling': {'ftetotalselling','totalsellingfte','sellingtotalfte'},
    'truck_qty': {'truckqty','trucks','qtytruck'},
    'truck_type': {'trucktype','type','vehicletype'},
    'truck_unit_cost': {'truckunitcost','unitcosttruck'},
    'truck_total_cost': {'trucktotalcost','totalcosttruck'},
    'truck_unit_selling': {'truckunitselling','unitsellingtruck','truckselling'},
    'truck_total_selling': {'trucktotalselling','totalsellingtruck'},
    'pi_no': {'pi#','pino','pinumber','pi'},
    'pi_approval': {'piapproval','pistatus','postatus','approval'},
    'invoice_no': {'inv#','invoiceno','invoicenumber','invoice'},
    'job_status': {'jobstatus','status'},
    'approved_by': {'approvedby','approver'},
    'notes': {'notes','remarks','comment'},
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

def parse_decimal(val):
    """Parse decimal from various formats."""
    if val is None or (isinstance(val, float) and pd.isna(val)) or (isinstance(val, str) and val.strip()==""):
        return Decimal("0")
    if isinstance(val, (int, float)):
        return Decimal(str(val))
    s = str(val).strip()
    s = s.replace(",", "")
    s = re.sub(r"[^\d\.\-]", "", s)
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return Decimal("0")

@import_export_bp.route('/import', methods=['GET', 'POST'])
@login_required
def import_jobs():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file uploaded', 'error')
            return redirect(request.url)

        file = request.files['file']

        if file.filename == '' or not allowed_file(file.filename):
            flash('Invalid file', 'error')
            return redirect(request.url)

        try:
            # Load Excel with automatic sheet detection
            df, chosen_sheet = load_excel_any(file)

            print(f"\n{'='*60}")
            print(f"EXCEL IMPORT DEBUG")
            print(f"{'='*60}")
            print(f"Sheet: {chosen_sheet}")
            print(f"Total rows: {len(df)}")
            print(f"Columns: {df.columns.tolist()}")
            print(f"\nFirst row sample:")
            if len(df) > 0:
                for col in df.columns[:5]:  # Show first 5 columns
                    print(f"  {col}: {df.iloc[0][col]}")

            # Map headers to canonical fields
            colmap = header_lookup(df.columns)

            print(f"\nColumn mappings found:")
            for canonical, actual in colmap.items():
                if actual:
                    print(f"  {canonical} -> '{actual}'")

            def get(row, key):
                col = colmap.get(key)
                return row[col] if col and col in row and pd.notna(row[col]) else None

            imported = 0
            updated = 0
            skipped = 0

            for idx, row in df.iterrows():
                try:
                    # Debug: print first few rows
                    if idx < 3:
                        print(f"\nRow {idx}: {dict(row)}")

                    # Parse date
                    job_date = parse_date(get(row, 'date'))
                    if not job_date:
                        print(f"Row {idx}: Skipped - no valid date. Raw date value: {get(row, 'date')}")
                        skipped += 1
                        continue

                    # Get job code
                    job_code = (get(row, 'job_code') or '').strip()
                    if not job_code:
                        print(f"Row {idx}: Skipped - no job code. Raw value: {get(row, 'job_code')}")
                        skipped += 1
                        continue

                    # Build job data
                    job_data = {
                        'date': job_date,
                        'job_code': job_code,
                        'client': (get(row, 'client') or 'PSN').strip(),
                        'job_type': 'Delivery',
                        'requester': (get(row, 'requester') or None),
                        'tracking_no': (get(row, 'tracking_no') or None),
                        'approved_by': (get(row, 'approved_by') or None),

                        'manpower_qty': int(parse_decimal(get(row, 'manpower_qty'))),
                        'fte_unit_cost': parse_decimal(get(row, 'fte_unit_cost')),
                        'fte_total_cost': parse_decimal(get(row, 'fte_total_cost')),
                        'fte_selling': parse_decimal(get(row, 'fte_selling')),
                        'fte_total_selling': parse_decimal(get(row, 'fte_total_selling')),

                        'truck_qty': int(parse_decimal(get(row, 'truck_qty'))),
                        'truck_type': (get(row, 'truck_type') or None),
                        'truck_unit_cost': parse_decimal(get(row, 'truck_unit_cost')),
                        'truck_total_cost': parse_decimal(get(row, 'truck_total_cost')),
                        'truck_unit_selling': parse_decimal(get(row, 'truck_unit_selling')),
                        'truck_total_selling': parse_decimal(get(row, 'truck_total_selling')),

                        'pi_no': (str(get(row, 'pi_no')) if get(row, 'pi_no') is not None else None),
                        'pi_approval': (str(get(row, 'pi_approval')) or 'Pending'),
                        'invoice_no': (str(get(row, 'invoice_no')) if get(row, 'invoice_no') is not None else None),
                        'job_status': (str(get(row, 'job_status')) or 'Planned'),
                    }

                    # Calculate totals
                    totals = calculate_totals(job_data)
                    job_data.update(totals)

                    # Extract month bucket
                    job_data['month_bucket'] = job_date.strftime('%Y-%m')

                    # Check if job exists
                    existing_job = Job.query.filter_by(
                        job_code=job_code,
                        date=job_date
                    ).first()

                    if existing_job:
                        for key, value in job_data.items():
                            setattr(existing_job, key, value)
                        updated += 1
                    else:
                        job = Job(**job_data)
                        db.session.add(job)
                        imported += 1

                    if idx < 3:
                        print(f"Row {idx}: Successfully processed - {job_code} on {job_date}")

                except Exception as e:
                    print(f"Error on row {idx}: {e}")
                    import traceback
                    traceback.print_exc()
                    skipped += 1
                    continue

            db.session.commit()

            msg = f'Successfully imported {imported} jobs'
            if updated > 0:
                msg += f', updated {updated} existing jobs'
            if skipped > 0:
                msg += f', skipped {skipped} rows'
            msg += f' from sheet "{chosen_sheet}"'

            flash(msg, 'success')
            return redirect(url_for('jobs.list_jobs'))

        except Exception as e:
            db.session.rollback()
            sheet_info = chosen_sheet if 'chosen_sheet' in locals() else 'n/a'
            cols_info = list(df.columns) if 'df' in locals() else 'n/a'
            flash(f'Import failed: {e}. Sheet: {sheet_info}; Columns: {cols_info}', 'error')
            return redirect(request.url)
    else:
        return render_template('import_export/import.html')

@import_export_bp.route('/template')
@login_required
def download_template():
    """Download Excel template for import"""
    from flask import send_file
    from io import BytesIO

    # Create sample template
    template_data = {
        'Date': ['2024-01-15', '2024-01-16'],
        'Job Code': ['JOB-001', 'JOB-002'],
        'Client': ['PSN', 'PSN'],
        'Requester': ['John Doe', 'Jane Smith'],
        'Approved By': ['Admin', 'User'],
        'Tracking No': ['TRK-001', 'TRK-002'],
        'Manpower QTY': [5, 3],
        'FTE Unit Cost': [100.0, 100.0],
        'FTE Selling': [150.0, 150.0],
        'Truck QTY': [2, 1],
        'Truck Unit Cost': [200.0, 200.0],
        'Truck Unit Selling': [300.0, 300.0],
        'PI No': ['PI-001', 'PI-002'],
        'PI Approval': ['Approved', 'Pending'],
        'Invoice No': ['INV-001', ''],
        'Job Status': ['Completed', 'Planned']
    }

    df = pd.DataFrame(template_data)

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Job Tracker 2024', index=False)
    output.seek(0)

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name='job_import_template.xlsx'
    )

@import_export_bp.route('/preview', methods=['POST'])
@login_required
def preview_excel():
    """Preview Excel file structure before import"""
    from flask import jsonify

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']

    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file'}), 400

    try:
        # Read Excel file
        df, chosen_sheet = load_excel_any(file)

        # Get first 5 rows as preview
        preview_data = df.head(5).to_dict('records')
        columns = df.columns.tolist()
        total_rows = len(df)

        # Count rows with job codes
        job_code_columns = ['Job Code', 'job_code', 'JobCode']
        valid_rows = 0
        for col in job_code_columns:
            if col in df.columns:
                valid_rows = df[col].notna().sum()
                break

        return jsonify({
            'columns': columns,
            'preview': preview_data,
            'total_rows': total_rows,
            'valid_rows': valid_rows,
            'skipped_rows': total_rows - valid_rows,
            'sheet_name': chosen_sheet
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@import_export_bp.route('/export')
@login_required
def export_jobs():
    """Export jobs to Excel with filter support"""
    from flask import send_file
    from io import BytesIO

    # Get filter parameters
    search = request.args.get('search', '')
    year = request.args.get('year', '')
    month = request.args.get('month', '')
    approved_by = request.args.get('approved_by', '')

    # Apply filters
    query = Job.query

    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            db.or_(
                Job.job_code.ilike(search_filter),
                Job.reference_number.ilike(search_filter),
                Job.client.ilike(search_filter),
                Job.requester.ilike(search_filter),
                Job.approved_by.ilike(search_filter),
                Job.pi_no.ilike(search_filter),
                Job.invoice_no.ilike(search_filter),
                Job.truck_type.ilike(search_filter)
            )
        )

    if approved_by:
        query = query.filter(Job.approved_by.ilike(f"%{approved_by}%"))

    if year:
        query = query.filter(db.extract('year', Job.date) == int(year))

    if month:
        query = query.filter(db.extract('month', Job.date) == int(month))

    jobs = query.order_by(Job.date.desc()).all()

    export_data = []
    for job in jobs:
        export_data.append({
            'Date': job.date.strftime('%Y-%m-%d'),
            'Job Code': job.job_code,
            'Client': job.client or 'PSN',
            'Requester': job.requester or '',
            'Approved By': job.approved_by or '',
            'Tracking No': job.reference_number or '',
            'Job Type': job.job_type or 'Delivery',
            'Storage Description': job.storage_description or '',
            'Helper Qty': job.helper_qty or 0,
            'Helper Unit Cost': float(job.helper_unit_cost or 0),
            'Helper Unit Selling': float(job.helper_unit_selling or 0),
            'Helper Public Holiday': job.helper_is_public_holiday or False,
            'Technician Qty': job.technician_qty or 0,
            'Technician Unit Cost': float(job.technician_unit_cost or 0),
            'Technician Unit Selling': float(job.technician_unit_selling or 0),
            'Technician Public Holiday': job.technician_is_public_holiday or False,
            'Truck Qty': job.truck_qty or 0,
            'Truck Type': job.truck_type or '',
            'Truck Unit Cost': float(job.truck_unit_cost or 0),
            'Truck Unit Selling': float(job.truck_unit_selling or 0),
            'Packing Qty': job.packing_qty or 0,
            'Packing Unit Cost': float(job.packing_unit_cost or 0),
            'Packing Unit Selling': float(job.packing_unit_selling or 0),
            'Packing Total Cost': float(job.packing_total_cost or 0),
            'Packing Total Selling': float(job.packing_total_selling or 0),
            'Detention Hours': float(job.detention_hours or 0),
            'Detention Charges': float(job.detention_charges or 0),
            'Entry Qty': job.entry_qty or 0,
            'Entry Charges': float(job.entry_charges or 0),
            'Other Cost': float(job.other_cost or 0),
            'Other Revenue': float(job.other_revenue or 0),
            'Total Cost': float(job.cost_total or 0),
            'Total Selling': float(job.selling_total or 0),
            'Gross Margin': float(job.gross_margin or 0),
            'Margin %': float(job.margin_pct or 0),
            'PI No': job.pi_no or '',
            'PI Approval': job.pi_approval or 'Pending',
            'Invoice No': job.invoice_no or '' ,
            'Job Status': job.job_status or 'Planned'
        })

    df = pd.DataFrame(export_data)

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Jobs Export', index=False)
    output.seek(0)

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'jobs_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    )
